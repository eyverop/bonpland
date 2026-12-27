//! Pixels, their smaller copies, and maps (what a model saw) that stretch over them.

#[derive(Clone, Debug, PartialEq)]
pub struct Picture {
    pub w: usize,
    pub h: usize,
    /// Straight alpha.
    pub px: Vec<[u8; 4]>,
}

/// Splits the rows of `out` between the processors.
pub fn rows<T: Send>(out: &mut [T], width: usize, row: impl Fn(usize, &mut [T]) + Sync) {
    if width == 0 || out.is_empty() {
        return;
    }
    let height = out.len() / width;
    let threads = std::thread::available_parallelism().map_or(1, usize::from);
    let each = height.div_ceil(threads).max(16);
    std::thread::scope(|scope| {
        for (n, part) in out.chunks_mut(width * each).enumerate() {
            let row = &row;
            scope.spawn(move || {
                for (y, line) in part.chunks_mut(width).enumerate() {
                    row(n * each + y, line);
                }
            });
        }
    });
}

fn mix4(a: [f32; 4], b: [f32; 4], t: f32) -> [f32; 4] {
    std::array::from_fn(|k| a[k] + (b[k] - a[k]) * t)
}

impl Picture {
    pub fn new(w: usize, h: usize) -> Self {
        Self {
            w,
            h,
            px: vec![[0; 4]; w * h],
        }
    }
    pub fn clear(&self) -> bool {
        self.px.iter().any(|p| p[3] < 255)
    }
    pub fn bytes(&self) -> &[u8] {
        self.px.as_flattened()
    }
    /// Colour times alpha, so that what is clear does not stain what is next to it.
    fn at(&self, x: isize, y: isize) -> [f32; 4] {
        let x = x.clamp(0, self.w as isize - 1) as usize;
        let y = y.clamp(0, self.h as isize - 1) as usize;
        let [r, g, b, a] = self.px[y * self.w + x];
        if a == 255 {
            return [r as f32, g as f32, b as f32, 255.];
        }
        let k = a as f32 / 255.;
        [r as f32 * k, g as f32 * k, b as f32 * k, a as f32]
    }
    /// `x` and `y` in pixels, with their centres at .5. Colours from 0 to 1, and alpha.
    pub fn sample(&self, x: f32, y: f32, fine: bool) -> [f32; 4] {
        let (x, y) = (x - 0.5, y - 0.5);
        let (left, top) = (x.floor(), y.floor());
        let (tx, ty) = (x - left, y - top);
        let (left, top) = (left as isize, top as isize);
        let sum = if fine && (tx > 0.001 || ty > 0.001) {
            // Catmull-Rom: a turned picture stays sharp.
            let weights = |t: f32| {
                [
                    ((-0.5 * t + 1.) * t - 0.5) * t,
                    (1.5 * t - 2.5) * t * t + 1.,
                    ((-1.5 * t + 2.) * t + 0.5) * t,
                    (0.5 * t - 0.5) * t * t,
                ]
            };
            let (wx, wy) = (weights(tx), weights(ty));
            let mut sum = [0.; 4];
            for (j, wy) in wy.iter().enumerate() {
                for (i, wx) in wx.iter().enumerate() {
                    let p = self.at(left + i as isize - 1, top + j as isize - 1);
                    for k in 0..4 {
                        sum[k] += p[k] * wx * wy;
                    }
                }
            }
            sum
        } else {
            mix4(
                mix4(self.at(left, top), self.at(left + 1, top), tx),
                mix4(self.at(left, top + 1), self.at(left + 1, top + 1), tx),
                ty,
            )
        };
        let a = (sum[3] / 255.).clamp(0., 1.);
        if a < 0.002 {
            return [0.; 4];
        }
        let k = 1. / (255. * a);
        [
            (sum[0] * k).clamp(0., 1.),
            (sum[1] * k).clamp(0., 1.),
            (sum[2] * k).clamp(0., 1.),
            a,
        ]
    }
    pub fn half(&self) -> Self {
        let (w, h) = ((self.w / 2).max(1), (self.h / 2).max(1));
        let mut small = Self::new(w, h);
        rows(&mut small.px, w, |y, line| {
            for (x, out) in line.iter_mut().enumerate() {
                // The far edge takes three, where the side is odd.
                let end =
                    |n: usize, size: usize, all: usize| if n + 1 == size { all } else { n * 2 + 2 };
                let (mut sum, mut n) = ([0.; 4], 0.);
                for v in y * 2..end(y, h, self.h) {
                    for u in x * 2..end(x, w, self.w) {
                        let p = self.at(u as isize, v as isize);
                        for k in 0..4 {
                            sum[k] += p[k];
                        }
                        n += 1.;
                    }
                }
                *out = straight(sum.map(|s| s / n));
            }
        });
        small
    }
    /// A piece of it at another size.
    pub fn resized(&self, x: f32, y: f32, w: f32, h: f32, to: (usize, usize)) -> Self {
        let mut from = std::borrow::Cow::Borrowed(self);
        let mut scale = 1.;
        while w * scale / to.0 as f32 >= 2. && h * scale / to.1 as f32 >= 2. {
            from = std::borrow::Cow::Owned(from.half());
            scale /= 2.;
        }
        let mut out = Self::new(to.0, to.1);
        rows(&mut out.px, to.0, |j, line| {
            for (i, p) in line.iter_mut().enumerate() {
                let u = (x + (i as f32 + 0.5) * w / to.0 as f32) * scale;
                let v = (y + (j as f32 + 0.5) * h / to.1 as f32) * scale;
                *p = byte(from.sample(u, v, w <= to.0 as f32));
            }
        });
        out
    }
}

fn straight([r, g, b, a]: [f32; 4]) -> [u8; 4] {
    if a < 0.5 {
        return [0; 4];
    }
    let k = 255. / a;
    [r * k, g * k, b * k, a].map(|c| (c + 0.5) as u8)
}

pub fn byte(c: [f32; 4]) -> [u8; 4] {
    c.map(|c| (c * 255. + 0.5) as u8)
}

/// One number for each place of the picture, at its own size.
#[derive(Clone, Debug)]
pub struct Map<const N: usize> {
    pub w: usize,
    pub h: usize,
    pub v: Vec<[f32; N]>,
}

impl<const N: usize> Map<N> {
    /// `u` and `v` are fractions of the picture.
    pub fn sample(&self, u: f32, v: f32) -> [f32; N] {
        let x = (u * self.w as f32 - 0.5).clamp(0., self.w as f32 - 1.);
        let y = (v * self.h as f32 - 0.5).clamp(0., self.h as f32 - 1.);
        let (left, top) = (x as usize, y as usize);
        let (right, low) = ((left + 1).min(self.w - 1), (top + 1).min(self.h - 1));
        let (tx, ty) = (x - left as f32, y - top as f32);
        let at = |x: usize, y: usize| &self.v[y * self.w + x];
        let (a, b, c, d) = (at(left, top), at(right, top), at(left, low), at(right, low));
        std::array::from_fn(|k| {
            let up = a[k] + (b[k] - a[k]) * tx;
            let down = c[k] + (d[k] - c[k]) * tx;
            up + (down - up) * ty
        })
    }
    /// Three box blurs, which nobody tells from a Gaussian.
    pub fn blur(&mut self, radius: usize) {
        if radius == 0 {
            return;
        }
        for _ in 0..3 {
            for _ in 0..2 {
                // Blurs along the rows and turns the map, so the second time does the columns.
                let (w, h) = (self.w, self.h);
                let mut out = vec![[0.; N]; w * h];
                let from = &self.v;
                rows(&mut out, w, |y, line| {
                    let row = &from[y * w..(y + 1) * w];
                    let at = |x: isize| &row[x.clamp(0, w as isize - 1) as usize];
                    let r = radius as isize;
                    let mut sum = [0f64; N];
                    for x in -r..=r {
                        (0..N).for_each(|k| sum[k] += at(x)[k] as f64);
                    }
                    for (x, out) in line.iter_mut().enumerate() {
                        *out = std::array::from_fn(|k| (sum[k] / (2 * r + 1) as f64) as f32);
                        let x = x as isize;
                        (0..N).for_each(|k| sum[k] += (at(x + r + 1)[k] - at(x - r)[k]) as f64);
                    }
                });
                let mut turned = vec![[0.; N]; w * h];
                rows(&mut turned, h, |x, line| {
                    for (y, p) in line.iter_mut().enumerate() {
                        *p = out[y * w + x];
                    }
                });
                (self.w, self.h, self.v) = (h, w, turned);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn whole_pixels_come_back_as_they_were() {
        let mut p = Picture::new(37, 23);
        for (n, px) in p.px.iter_mut().enumerate() {
            *px = [(n * 7) as u8, (n * 13) as u8, n as u8, 255];
        }
        assert_eq!(p.resized(0., 0., 37., 23., (37, 23)), p);
        let half = p.half();
        assert_eq!((half.w, half.h), (18, 11));
    }

    #[test]
    fn what_is_clear_does_not_stain() {
        let mut p = Picture::new(2, 1);
        p.px = vec![[255, 0, 0, 255], [0, 255, 0, 0]];
        let c = p.sample(1., 0.5, false);
        assert!(c[0] > 0.99 && c[1] < 0.01 && (c[3] - 0.5).abs() < 0.01);
    }

    #[test]
    fn a_blur_keeps_the_total_and_the_shape() {
        let mut m = Map {
            w: 40,
            h: 20,
            v: vec![[0.]; 800],
        };
        m.v[10 * 40 + 20] = [100.];
        m.blur(2);
        assert_eq!((m.w, m.h), (40, 20));
        assert!((m.v.iter().map(|v| v[0]).sum::<f32>() - 100.).abs() < 0.01);
        assert!(m.v[10 * 40 + 20][0] > m.v[10 * 40 + 23][0]);
    }
}
