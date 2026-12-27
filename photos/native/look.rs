//! From the picture in the file to the one on the screen. The preview and what is saved go through here.
use super::{
    picture::{byte, rows, Map, Picture},
    state::{Color, Kind, Lamp, Light, Rect, State, Stroke},
};
use tiny_skia::{FillRule, LineCap, LineJoin, Paint, PathBuilder, Pixmap, Transform};

// ------------------------------------------------------------------ where each pixel comes from

/// `x' = a x + c y + e`, `y' = b x + d y + f`
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Matrix(pub [f64; 6]);

impl Matrix {
    pub fn apply(&self, x: f64, y: f64) -> (f64, f64) {
        let [a, b, c, d, e, f] = self.0;
        (a * x + c * y + e, b * x + d * y + f)
    }
    pub fn inverse(&self) -> Self {
        let [a, b, c, d, e, f] = self.0;
        let k = 1. / (a * d - b * c);
        let (a, b, c, d) = (d * k, -b * k, -c * k, a * k);
        Self([a, b, c, d, -(a * e + c * f), -(b * e + d * f)])
    }
    /// Pixels of the picture for each one of the result.
    pub fn scale(&self) -> f64 {
        let [a, b, c, d, ..] = self.0;
        (a * d - b * c).abs().sqrt()
    }
}

/// The size of the picture once it is turned.
pub fn frame(w: usize, h: usize, state: &State) -> (f64, f64) {
    if state.turn.rem_euclid(2) == 1 {
        (h as f64, w as f64)
    } else {
        (w as f64, h as f64)
    }
}

pub fn crop(w: usize, h: usize, state: &State) -> Rect {
    let (fw, fh) = frame(w, h, state);
    let c = state.crop.unwrap_or(Rect {
        x: 0.,
        y: 0.,
        w: 1.,
        h: 1.,
    });
    let x = (c.x.clamp(0., 1.) * fw).round().min(fw - 1.);
    let y = (c.y.clamp(0., 1.) * fh).round().min(fh - 1.);
    Rect {
        x,
        y,
        w: (c.w * fw).round().clamp(1., fw - x),
        h: (c.h * fh).round().clamp(1., fh - y),
    }
}

/// From a pixel of the result, which shows `view` of the turned picture, to one of the file.
/// A straightened picture grows until it fills its frame, so there are never empty corners.
pub fn matrix(w: usize, h: usize, state: &State, view: Rect, out: (usize, usize)) -> Matrix {
    let (fw, fh) = frame(w, h, state);
    let (sin, cos) = (state.angle.clamp(-45., 45.) as f64)
        .to_radians()
        .sin_cos();
    let grow = cos + sin.abs() * (fh / fw).max(fw / fh);
    let to = |x: f64, y: f64| {
        let x = view.x + x * view.w / out.0 as f64 - fw / 2.;
        let y = view.y + y * view.h / out.1 as f64 - fh / 2.;
        let (x, y) = ((x * cos + y * sin) / grow, (y * cos - x * sin) / grow);
        let (x, y) = match state.turn.rem_euclid(4) {
            0 => (x, y),
            1 => (y, -x),
            2 => (-x, -y),
            _ => (-y, x),
        };
        let x = if state.flip { -x } else { x };
        (x + w as f64 / 2., y + h as f64 / 2.)
    };
    let (o, x, y) = (to(0., 0.), to(1., 0.), to(0., 1.));
    Matrix([x.0 - o.0, x.1 - o.1, y.0 - o.0, y.1 - o.1, o.0, o.1])
}

// -------------------------------------------------------------------------------------- colour

type Rgb = [f32; 3];

/// The same few operations make the sliders, the filters and the automatic correction.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Grade {
    low: Rgb,
    gain: Rgb,
    exposure: f32,
    brightness: f32,
    contrast: f32,
    highlights: f32,
    shadows: f32,
    saturation: f32,
    warmth: f32,
    tint: f32,
    fade: f32,
    dark: Rgb,
    bright: Rgb,
}

const NONE: Grade = Grade {
    low: [0.; 3],
    gain: [1.; 3],
    exposure: 1.,
    brightness: 0.,
    contrast: 0.,
    highlights: 0.,
    shadows: 0.,
    saturation: 0.,
    warmth: 0.,
    tint: 0.,
    fade: 0.,
    dark: [0.; 3],
    bright: [0.; 3],
};

fn luma(c: Rgb) -> f32 {
    0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
}
fn smooth(x: f32) -> f32 {
    let x = x.clamp(0., 1.);
    x * x * (3. - 2. * x)
}
fn mix(a: Rgb, b: Rgb, t: f32) -> Rgb {
    std::array::from_fn(|k| a[k] + (b[k] - a[k]) * t)
}
/// What is too bright bends before it burns.
fn shoulder(v: f32) -> f32 {
    if v > 0.8 {
        1. - 0.2 * (-(v - 0.8) / 0.2).exp()
    } else {
        v
    }
}

impl Grade {
    fn sliders(light: &Light, color: &Color) -> Self {
        let n = |v: f32| (v / 100.).clamp(-1., 1.);
        Self {
            // The numbers of a file are about the square root of the light.
            exposure: 2f32.powf(n(light.exposure) * 0.9),
            brightness: n(light.brightness),
            contrast: n(light.contrast),
            highlights: n(light.highlights),
            shadows: n(light.shadows),
            saturation: n(color.saturation),
            warmth: n(color.warmth),
            tint: n(color.tint),
            ..NONE
        }
    }
    fn apply(&self, c: Rgb) -> Rgb {
        let mut c: Rgb = std::array::from_fn(|k| ((c[k] - self.low[k]) * self.gain[k]).max(0.));
        if self.exposure > 1. {
            c = c.map(|v| shoulder(v * self.exposure));
        } else {
            c = c.map(|v| v * self.exposure);
        }
        if self.warmth != 0. || self.tint != 0. {
            let before = luma(c);
            c[0] *= 1. + 0.2 * self.warmth + 0.08 * self.tint;
            c[1] *= 1. - 0.12 * self.tint;
            c[2] *= 1. - 0.26 * self.warmth + 0.08 * self.tint;
            let after = luma(c);
            if after > 0.001 {
                c = c.map(|v| v * before / after);
            }
        }
        c = c.map(|v| v.min(1.));
        if self.brightness != 0. {
            c = c.map(|v| v + self.brightness * 0.9 * v * (1. - v));
        }
        if self.contrast > 0. {
            c = c.map(|v| v + (smooth(smooth(v)) - v) * self.contrast);
        } else if self.contrast < 0. {
            c = c.map(|v| 0.5 + (v - 0.5) * (1. + 0.6 * self.contrast));
        }
        if self.shadows != 0. || self.highlights != 0. {
            let l = luma(c);
            let part = |v: f32| if v > 0. { v * 1.4 } else { v * 0.9 };
            let k = 1.
                + part(self.shadows) * (1. - l).powi(3)
                + part(self.highlights) * l * l * (1. - l);
            c = c.map(|v| v * k);
        }
        let l = luma(c);
        if self.saturation != 0. {
            c = c.map(|v| l + (v - l) * (1. + self.saturation));
        }
        let (dark, bright) = ((1. - l) * (1. - l), l * l);
        std::array::from_fn(|k| {
            let v = c[k] * (1. - self.fade) + self.fade * 0.25;
            (v + self.dark[k] * dark + self.bright[k] * bright).clamp(0., 1.)
        })
    }
    /// The ends of each colour where the picture has them, partly: a sunset stays warm.
    pub fn auto(picture: &Picture) -> Self {
        let mut counts = [[0u32; 256]; 3];
        let mut total = 0u32;
        for p in picture.px.iter().filter(|p| p[3] > 127) {
            (0..3).for_each(|k| counts[k][p[k] as usize] += 1);
            total += 1;
        }
        if total == 0 {
            return NONE;
        }
        let find = |counts: &[u32; 256], part: f32| {
            let (mut sum, wanted) = (0, (total as f32 * part) as u32);
            let at = counts.iter().position(|n| {
                sum += n;
                sum > wanted
            });
            at.unwrap_or(255) as f32 / 255.
        };
        let low = counts.map(|c| find(&c, 0.004));
        let high = counts.map(|c| find(&c, 0.996));
        let middle = luma(counts.map(|c| find(&c, 0.5)));
        let darkest = low.iter().copied().fold(1., f32::min);
        let brightest = high.iter().copied().fold(0., f32::max);
        let low = low.map(|v| ((v + darkest) / 2.).min(0.35) * 0.85);
        let high = high.map(|v| ((v + 2. * brightest) / 3.).max(0.45));
        Self {
            low,
            gain: std::array::from_fn(|k| 1. / (high[k] - low[k])),
            shadows: ((0.45 - middle) * 0.9).clamp(0., 0.35),
            brightness: ((0.46 - middle) * 0.5).clamp(-0.12, 0.2),
            contrast: 0.08,
            saturation: 0.12,
            ..NONE
        }
    }
}

/// In the order of the page.
#[rustfmt::skip]
pub const FILTERS: [(&str, Grade); 15] = [
    ("Punch", Grade { contrast: 0.45, saturation: 0.32, ..NONE }),
    ("Golden", Grade { warmth: 0.6, saturation: 0.08, bright: [0.05, 0.025, -0.05], ..NONE }),
    ("Radiate", Grade { exposure: 1.12, shadows: 0.35, saturation: 0.15, bright: [0.03, 0.02, 0.], ..NONE }),
    ("Warm Contrast", Grade { warmth: 0.4, contrast: 0.55, saturation: 0.1, dark: [0.02, 0., -0.02], ..NONE }),
    ("Calm", Grade { saturation: -0.45, contrast: -0.12, shadows: 0.15, fade: 0.06, ..NONE }),
    ("Cool Light", Grade { warmth: -0.35, brightness: 0.18, saturation: -0.1, ..NONE }),
    ("Vivid Cool", Grade { warmth: -0.5, contrast: 0.35, saturation: 0.35, dark: [-0.03, 0., 0.05], ..NONE }),
    ("Dramatic Cool", Grade { warmth: -0.45, contrast: 0.7, saturation: -0.25, dark: [-0.02, 0.01, 0.04], ..NONE }),
    ("Rose", Grade { tint: 0.35, brightness: 0.1, saturation: -0.08, bright: [0.04, 0., 0.02], ..NONE }),
    ("Film", Grade { fade: 0.14, contrast: 0.3, saturation: -0.12, dark: [-0.02, 0.03, 0.05], bright: [0.05, 0.03, -0.04], ..NONE }),
    ("Faded", Grade { fade: 0.3, saturation: -0.3, warmth: 0.12, ..NONE }),
    ("Sepia", Grade { saturation: -1., contrast: 0.1, dark: [0.06, 0.02, -0.03], bright: [0.06, 0.01, -0.12], ..NONE }),
    ("Mono", Grade { saturation: -1., ..NONE }),
    ("Silver", Grade { saturation: -1., brightness: 0.12, contrast: 0.2, fade: 0.08, ..NONE }),
    ("Noir", Grade { saturation: -1., contrast: 0.9, brightness: -0.08, ..NONE }),
];

// --------------------------------------------------------------------------------- what is seen

/// What the picture needs to be drawn. Each one is made once and kept.
pub struct Scene<'a> {
    /// The picture, and then each time half as big.
    pub sizes: &'a [Picture],
    pub auto: &'a Grade,
    /// 1 on what is in front.
    pub mask: Option<&'a Map<1>>,
    /// Where each surface looks, and how near it is.
    pub relief: Option<&'a Map<4>>,
    pub blurred: Option<&'a Map<3>>,
}

struct Bulb {
    at: [f32; 3],
    color: Rgb,
    reach: f32,
}

fn bulb(lamp: &Lamp, aspect: f32) -> Bulb {
    let soft = lamp.softness.clamp(0., 100.) / 100.;
    let power = lamp.intensity.clamp(0., 100.) / 100. * 3.2;
    Bulb {
        at: [lamp.x * aspect, lamp.y, 0.6 + 0.5 * soft],
        color: lamp.color.map(|c| (c as f32 / 255.).powi(2) * power),
        reach: 1. / (0.12 + 0.5 * soft).powi(2),
    }
}

fn relight(c: Rgb, surface: [f32; 4], (x, y): (f32, f32), dim: f32, bulbs: &[Bulb]) -> Rgb {
    let [nx, ny, nz, near] = surface;
    let mut sum = [dim; 3];
    for bulb in bulbs {
        let l = [bulb.at[0] - x, bulb.at[1] - y, bulb.at[2] - near * 0.5];
        let far = l[0] * l[0] + l[1] * l[1];
        let size = (far + l[2] * l[2]).sqrt();
        let facing = ((nx * l[0] + ny * l[1] + nz * l[2]) / size).max(0.);
        // What is behind gets less: that is what tells it from a spot painted on top.
        let k = facing * (0.35 + 0.65 * near) / (1. + far * bulb.reach);
        (0..3).for_each(|i| sum[i] += bulb.color[i] * k);
    }
    // Light adds up on squares, because of how files write it.
    std::array::from_fn(|k| {
        let v = c[k] * sum[k].sqrt();
        if sum[k] > 1. {
            shoulder(v)
        } else {
            v
        }
    })
}

pub fn draw(
    scene: &Scene,
    state: &State,
    view: Rect,
    out: (usize, usize),
    fine: bool,
) -> Picture {
    let base = &scene.sizes[0];
    let matrix = matrix(base.w, base.h, state, view, out);
    let level = (matrix.scale().max(1.).log2() as usize).min(scene.sizes.len() - 1);
    let source = &scene.sizes[level];
    let (kx, ky) = (
        source.w as f64 / base.w as f64,
        source.h as f64 / base.h as f64,
    );
    let fine = fine && level == 0;
    let (w, h) = (base.w as f32, base.h as f32);

    let sliders = Grade::sliders(&state.light, &state.color);
    let filter = FILTERS.iter().find(|f| f.0 == state.filter.name);
    let amount = (state.filter.amount / 100.).clamp(0., 1.);
    let auto = (state.auto / 100.).clamp(0., 1.);
    let bulbs: Vec<_> = state.lamps.iter().take(3).map(|l| bulb(l, w / h)).collect();
    let dim = 1. - 0.85 * (state.dim / 100.).clamp(0., 1.);
    let vignette = (state.light.vignette / 100.).clamp(-1., 1.);
    let edge = crop(base.w, base.h, state);
    let kind = if scene.mask.is_some() {
        state.background.kind
    } else {
        Kind::Keep
    };
    let paint = state.background.color.map(|c| c as f32 / 255.);

    let mut picture = Picture::new(out.0, out.1);
    rows(&mut picture.px, out.0, |j, line| {
        for (i, pixel) in line.iter_mut().enumerate() {
            let (x, y) = matrix.apply(i as f64 + 0.5, j as f64 + 0.5);
            let [r, g, b, mut a] = source.sample((x * kx) as f32, (y * ky) as f32, fine);
            let mut c = [r, g, b];
            let (u, v) = (x as f32 / w, y as f32 / h);
            let front = match (kind, scene.mask) {
                (Kind::Keep, _) | (_, None) => 1.,
                (_, Some(mask)) => mask.sample(u, v)[0],
            };
            if let (Kind::Blur, Some(blurred)) = (kind, scene.blurred) {
                c = mix(blurred.sample(u, v), c, front);
            }
            if let (Some(relief), false) = (scene.relief, bulbs.is_empty()) {
                c = relight(c, relief.sample(u, v), (u * w / h, v), dim, &bulbs);
            }
            if auto > 0. {
                c = mix(c, scene.auto.apply(c), auto);
            }
            if sliders != NONE {
                c = sliders.apply(c);
            }
            if let Some((_, filter)) = filter {
                c = mix(c, filter.apply(c), amount);
            }
            if vignette != 0. {
                let at = |n: usize, start: f64, size: f64, all: usize, from: f64, whole: f64| {
                    (start + (n as f64 + 0.5) * size / all as f64 - from) / whole * 2. - 1.
                };
                let x = at(i, view.x, view.w, out.0, edge.x, edge.w);
                let y = at(j, view.y, view.h, out.1, edge.y, edge.h);
                let far = smooth((((x * x + y * y) / 2.).sqrt() as f32 - 0.3) / 0.75);
                c = if vignette > 0. {
                    c.map(|v| v * (1. - 0.85 * vignette * far))
                } else {
                    c.map(|v| v - (1. - v) * 0.75 * vignette * far)
                };
            }
            match kind {
                Kind::Remove => a *= front,
                Kind::Color => {
                    c = mix(paint, c, front * a);
                    a = 1.;
                }
                _ => {}
            }
            *pixel = byte([c[0], c[1], c[2], a]);
        }
    });
    strokes(&mut picture, &state.strokes, matrix.inverse());
    picture
}

fn strokes(picture: &mut Picture, strokes: &[Stroke], to: Matrix) {
    if strokes.is_empty() {
        return;
    }
    let Some(mut ink) = Pixmap::new(picture.w as u32, picture.h as u32) else {
        return;
    };
    let m = to.0.map(|v| v as f32);
    let to = Transform::from_row(m[0], m[1], m[2], m[3], m[4], m[5]);
    for stroke in strokes {
        trace(&mut ink, stroke, to);
    }
    let width = picture.w;
    let ink = ink.pixels();
    rows(&mut picture.px, width, |y, line| {
        for (p, ink) in line.iter_mut().zip(&ink[y * width..]) {
            if ink.alpha() == 0 {
                continue;
            }
            // Ink over the picture, which may be clear there.
            let (top, under) = (ink.alpha() as f32 / 255., p[3] as f32 / 255.);
            let a = top + under * (1. - top);
            let over =
                |i: u8, p: u8| ((i as f32 + p as f32 * under * (1. - top)) / a + 0.5) as u8;
            *p = [
                over(ink.red(), p[0]),
                over(ink.green(), p[1]),
                over(ink.blue(), p[2]),
                (a * 255. + 0.5) as u8,
            ];
        }
    });
}

/// The page draws in the same way the stroke that is being made.
pub fn trace(on: &mut Pixmap, stroke: &Stroke, to: Transform) {
    let mut paint = Paint {
        anti_alias: true,
        ..Default::default()
    };
    let [r, g, b] = stroke.color;
    paint.set_color_rgba8(r, g, b, if stroke.marker { 102 } else { 255 });
    let Some((first, rest)) = stroke.points.split_first() else {
        return;
    };
    let mut path = PathBuilder::new();
    let Some(last) = rest.last() else {
        path.push_circle(first[0], first[1], stroke.width / 2.);
        if let Some(path) = path.finish() {
            on.fill_path(&path, &paint, FillRule::Winding, to, None);
        }
        return;
    };
    path.move_to(first[0], first[1]);
    for pair in rest.windows(2) {
        let ([x, y], [u, v]) = (pair[0], pair[1]);
        path.quad_to(x, y, (x + u) / 2., (y + v) / 2.);
    }
    path.line_to(last[0], last[1]);
    if let Some(path) = path.finish() {
        let style = tiny_skia::Stroke {
            width: stroke.width,
            line_cap: LineCap::Round,
            line_join: LineJoin::Round,
            ..Default::default()
        };
        on.stroke_path(&path, &paint, &style, to, None);
    }
}

/// The background without what is in front, which would leave a halo around it.
pub fn blur(small: &Picture, mask: &Map<1>, amount: f32) -> Map<3> {
    let (w, h) = (small.w, small.h);
    let radius = (w.max(h) as f32 * 0.03 * (amount / 100.).clamp(0., 1.)).round() as usize;
    let mut map = Map {
        w,
        h,
        v: vec![[0.; 4]; w * h],
    };
    rows(&mut map.v, w, |y, line| {
        for (x, v) in line.iter_mut().enumerate() {
            let [r, g, b, _] = small.px[y * w + x].map(|c| c as f32 / 255.);
            let at = ((x as f32 + 0.5) / w as f32, (y as f32 + 0.5) / h as f32);
            let k = (1. - mask.sample(at.0, at.1)[0]).powi(2).max(0.0001);
            *v = [r * k, g * k, b * k, k];
        }
    });
    map.blur(radius);
    Map {
        w,
        h,
        v: map
            .v
            .iter()
            .map(|&[r, g, b, k]| [r / k, g / k, b / k])
            .collect(),
    }
}

/// Where each surface looks, from how near each point is.
pub fn relief(mut depth: Map<1>) -> Map<4> {
    let (w, h) = (depth.w, depth.h);
    let sharp = depth.clone();
    depth.blur((w.max(h) / 170).max(1));
    let mut map = Map {
        w,
        h,
        v: vec![[0.; 4]; w * h],
    };
    let steep = h as f32 * 0.35;
    rows(&mut map.v, w, |y, line| {
        let at = |x: usize, y: usize| depth.v[y.min(h - 1) * w + x.min(w - 1)][0];
        for (x, v) in line.iter_mut().enumerate() {
            let dx = (at(x + 1, y) - at(x.saturating_sub(1), y)) * steep;
            let dy = (at(x, y + 1) - at(x, y.saturating_sub(1))) * steep;
            let size = (dx * dx + dy * dy + 1.).sqrt();
            *v = [-dx / size, -dy / size, 1. / size, sharp.v[y * w + x][0]];
        }
    });
    map
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::state::{Background, Filter};

    fn picture(w: usize, h: usize) -> Picture {
        let mut p = Picture::new(w, h);
        for (n, px) in p.px.iter_mut().enumerate() {
            *px = [(n % w * 255 / w) as u8, (n / w * 255 / h) as u8, 80, 255];
        }
        p
    }
    fn plain(w: usize, h: usize, c: [u8; 4]) -> Picture {
        Picture {
            w,
            h,
            px: vec![c; w * h],
        }
    }
    fn show(
        p: &Picture,
        state: &State,
        mask: Option<&Map<1>>,
        relief: Option<&Map<4>>,
    ) -> Picture {
        let sizes = [p.clone()];
        let auto = Grade::auto(p);
        let blurred = mask.map(|m| blur(p, m, state.background.blur));
        let scene = Scene {
            sizes: &sizes,
            auto: &auto,
            mask,
            relief,
            blurred: blurred.as_ref(),
        };
        let view = crop(p.w, p.h, state);
        draw(&scene, state, view, (view.w as usize, view.h as usize), true)
    }
    fn edit(p: &Picture, state: State) -> Picture {
        show(p, &state, None, None)
    }

    #[test]
    fn no_edit_changes_nothing() {
        let p = picture(41, 29);
        assert!(edit(&p, State::default()) == p);
    }

    #[test]
    fn turns_and_flips_move_every_pixel_whole() {
        let p = picture(41, 29);
        let at = |p: &Picture, x: usize, y: usize| p.px[y * p.w + x];
        let turn = |turn| State {
            turn,
            ..Default::default()
        };
        let right = edit(&p, turn(1));
        assert_eq!((right.w, right.h), (29, 41));
        assert_eq!(at(&right, 28, 0), at(&p, 0, 0), "clockwise");
        assert_eq!(at(&right, 0, 0), at(&p, 0, 28));
        assert_eq!(at(&edit(&p, turn(-1)), 0, 40), at(&p, 0, 0));
        let flip = |turn| State {
            flip: true,
            turn,
            ..Default::default()
        };
        let mirror = edit(&p, flip(0));
        assert_eq!(at(&mirror, 40, 3), at(&p, 0, 3));
        assert!(edit(&mirror, flip(4)) == p);
    }

    #[test]
    fn a_crop_is_a_piece_and_a_straightened_picture_has_no_corners() {
        let p = picture(100, 50);
        let piece = Rect {
            x: 0.1,
            y: 0.2,
            w: 0.5,
            h: 0.4,
        };
        let c = edit(
            &p,
            State {
                crop: Some(piece),
                ..Default::default()
            },
        );
        assert_eq!((c.w, c.h, c.px[0]), (50, 20, p.px[10 * 100 + 10]));
        let at = |angle| {
            let state = State {
                angle,
                ..Default::default()
            };
            matrix(100, 50, &state, crop(100, 50, &state), (100, 50))
        };
        for angle in [-45., -7.5, 12., 45.] {
            let m = at(angle);
            for (x, y) in [(0., 0.), (100., 0.), (0., 50.), (100., 50.)] {
                let (u, v) = m.apply(x, y);
                assert!(
                    (-0.001..100.001).contains(&u) && (-0.001..50.001).contains(&v),
                    "{angle}: {u} {v}"
                );
                let back = m.inverse().apply(u, v);
                assert!((back.0 - x).abs() < 1e-6 && (back.1 - y).abs() < 1e-6);
            }
        }
        // Clockwise: what was on the left goes up.
        assert!(at(10.).inverse().apply(10., 25.).1 < 25.);
    }

    #[test]
    fn each_slider_does_what_it_says() {
        let grey = plain(8, 8, [110, 100, 90, 255]);
        let one = |light: Light, color: Color| {
            edit(
                &grey,
                State {
                    light,
                    color,
                    ..Default::default()
                },
            )
        };
        let sum = |p: [u8; 4]| p[0] as i32 + p[1] as i32 + p[2] as i32;
        let (l, c) = (Light::default(), Color::default());
        #[rustfmt::skip]
        let up = [Light { brightness: 50., ..l }, Light { exposure: 50., ..l }, Light { shadows: 50., ..l }, Light { highlights: 50., ..l }];
        for light in up {
            assert!(sum(one(light, c).px[27]) > 300, "{light:?}");
        }
        #[rustfmt::skip]
        let down = [Light { brightness: -50., ..l }, Light { exposure: -50., ..l }, Light { shadows: -50., ..l }, Light { contrast: 60., ..l }];
        for light in down {
            assert!(sum(one(light, c).px[27]) < 300, "{light:?}");
        }
        let warm = one(l, Color { warmth: 80., ..c }).px[0];
        assert!(warm[0] > 110 && warm[2] < 90);
        assert!(one(l, Color { tint: -80., ..c }).px[0][1] > 100);
        #[rustfmt::skip]
        let mono = one(l, Color { saturation: -100., ..c }).px[0];
        assert!(mono[0].abs_diff(mono[2]) <= 1);
        #[rustfmt::skip]
        let dark = one(Light { vignette: 100., ..l }, c);
        assert!(sum(dark.px[0]) < sum(dark.px[27]));
    }

    #[test]
    fn no_slider_turns_back() {
        let l = Light::default();
        for v in [-100., -50., 50., 100.] {
            #[rustfmt::skip]
            let all = [Light { brightness: v, ..l }, Light { exposure: v, ..l }, Light { contrast: v, ..l }, Light { shadows: v, ..l }, Light { highlights: v, ..l }];
            for light in all {
                let grade = Grade::sliders(&light, &Color::default());
                let mut last = -1.;
                for n in 0..=255 {
                    let c = grade.apply([n as f32 / 255.; 3])[0];
                    assert!(c >= last - 0.004, "{light:?} at {n}: {c} after {last}");
                    last = c;
                }
            }
        }
    }

    #[test]
    fn every_filter_is_different_and_can_be_softer() {
        let p = picture(32, 32);
        let with = |name: &str, amount: f32| {
            let filter = Filter {
                name: name.into(),
                amount,
            };
            edit(
                &p,
                State {
                    filter,
                    ..Default::default()
                },
            )
        };
        let all: Vec<_> = FILTERS.iter().map(|f| with(f.0, 100.)).collect();
        for (n, one) in all.iter().enumerate() {
            assert!(one != &p && !all[..n].contains(one), "{}", FILTERS[n].0);
        }
        assert!(with("Noir", 0.) == p && with("Original", 100.) == p);
    }

    #[test]
    fn a_grey_picture_gets_its_ends() {
        let mut p = picture(64, 64);
        p.px.iter_mut().for_each(|c| {
            let v = 90 + c[0] / 5;
            *c = [v, v, v, 255];
        });
        let auto = edit(
            &p,
            State {
                auto: 100.,
                ..Default::default()
            },
        );
        let range = |p: &Picture| {
            let greens = p.px.iter().map(|c| c[1]);
            greens.clone().max().unwrap() - greens.min().unwrap()
        };
        assert!(
            range(&auto) > range(&p) + 40,
            "{} {}",
            range(&auto),
            range(&p)
        );
    }

    #[test]
    fn the_background_changes_and_the_front_does_not() {
        let p = picture(64, 64);
        let mask = Map {
            w: 64,
            h: 64,
            v: (0..4096)
                .map(|n| [if n % 64 < 32 { 1. } else { 0. }])
                .collect(),
        };
        let with = |kind, color| {
            let background = Background {
                kind,
                blur: 100.,
                color,
            };
            let state = State {
                background,
                ..Default::default()
            };
            show(&p, &state, Some(&mask), None).px
        };
        let removed = with(Kind::Remove, [0; 3]);
        assert_eq!((removed[5], removed[60][3]), (p.px[5], 0));
        let blue = with(Kind::Color, [0, 0, 255]);
        assert_eq!((blue[5], blue[60]), (p.px[5], [0, 0, 255, 255]));
        let blurred = with(Kind::Blur, [0; 3]);
        assert_eq!(blurred[5], p.px[5]);
        assert_ne!(blurred[60], p.px[60]);
        assert!(blurred[33][0] > 125, "it spills over: {:?}", blurred[33]);
    }

    #[test]
    fn a_lamp_lights_what_is_near_it() {
        let p = plain(60, 60, [90, 90, 90, 255]);
        let relief = relief(Map {
            w: 60,
            h: 60,
            v: vec![[0.5]; 3600],
        });
        let lamp = Lamp {
            x: 0.2,
            y: 0.5,
            color: [255, 200, 120],
            intensity: 80.,
            softness: 30.,
        };
        let state = State {
            lamps: vec![lamp],
            dim: 40.,
            ..Default::default()
        };
        let lit = show(&p, &state, None, Some(&relief)).px;
        let (near, far) = (lit[30 * 60 + 12], lit[30 * 60 + 58]);
        assert!(
            near[0] > 120 && near[0] > near[2] && far[0] < 90,
            "{near:?} {far:?}"
        );
    }

    #[test]
    fn ink_stays_where_it_was_drawn_although_the_picture_turns() {
        let p = plain(80, 40, [255; 4]);
        let stroke = |marker, points: &[[f32; 2]]| Stroke {
            marker,
            color: [255, 0, 0],
            width: 6.,
            points: points.to_vec(),
        };
        let state = |turn, stroke| State {
            turn,
            strokes: vec![stroke],
            ..Default::default()
        };
        let line = stroke(false, &[[10., 10.], [30., 10.], [31., 10.]]);
        let red = [255, 0, 0, 255];
        assert_eq!(edit(&p, state(0, line.clone())).px[10 * 80 + 20], red);
        assert_eq!(edit(&p, state(1, line)).px[20 * 40 + 29], red);
        let c = edit(&p, state(0, stroke(true, &[[20., 20.]]))).px[20 * 80 + 20];
        assert!(c[0] == 255 && (140..165).contains(&c[1]), "{c:?}");
    }
}
