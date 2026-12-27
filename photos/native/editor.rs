//! One open picture. The page sends what to do as JSON and gets JSON back, and pixels for its canvas.
use super::{
    brain::{self, Brain, Patch, Task},
    file::{self, Loaded, Originals},
    look::{self, Grade, Scene, FILTERS},
    picture::{Map, Picture},
    state::{Kind, Rect, State, Stroke},
    Result,
};
use serde_json::{json, Value as V};
use std::{
    fs,
    path::{Path, PathBuf},
};
use tiny_skia::{FillRule, LineCap, LineJoin, Mask, PathBuilder, Transform};

pub struct Editor {
    originals: Originals,
    models: PathBuf,
    brain: Brain,
    open: Option<Open>,
}

struct Open {
    path: PathBuf,
    /// The file as it was read: what is written over it has to come from this, and not from a newer one.
    data: Vec<u8>,
    hash: String,
    file: Loaded,
    original: Option<Loaded>,
    /// What covers each removed object. `State::erased` says which ones are seen.
    patches: Vec<Patch>,
    base: Base,
}

/// What is made once for each source of pixels: the file or its original, without what was removed.
struct Base {
    original: bool,
    erased: Vec<usize>,
    sizes: Vec<Picture>,
    auto: Grade,
    mask: Option<Map<1>>,
    relief: Option<Map<4>>,
    blurred: Option<(f32, Map<3>)>,
}

impl Base {
    fn new(original: bool, erased: Vec<usize>, picture: Picture) -> Self {
        let mut sizes = vec![picture];
        while sizes[sizes.len() - 1].w.min(sizes[sizes.len() - 1].h) > 64 {
            sizes.push(sizes[sizes.len() - 1].half());
        }
        let auto = Grade::auto(small(&sizes));
        Self {
            original,
            erased,
            sizes,
            auto,
            mask: None,
            relief: None,
            blurred: None,
        }
    }
    /// What the background and the lamps need. Without their model they do nothing.
    fn prepare(&mut self, state: &State, brain: &mut Brain, models: &Path) -> Result<()> {
        let kind = state.background.kind;
        if kind != Kind::Keep
            && self.mask.is_none()
            && brain::missing(models, Task::Background) == 0
        {
            self.mask = Some(brain.background(&self.sizes[0])?);
        }
        if let (Kind::Blur, Some(mask)) = (kind, &self.mask) {
            let amount = state.background.blur;
            if self.blurred.as_ref().map(|b| b.0) != Some(amount) {
                self.blurred = Some((amount, look::blur(small(&self.sizes), mask, amount)));
            }
        }
        if !state.lamps.is_empty()
            && self.relief.is_none()
            && brain::missing(models, Task::Depth) == 0
        {
            self.relief = Some(look::relief(brain.depth(&self.sizes[0])?));
        }
        Ok(())
    }
}

/// Enough to look at the whole picture.
fn small(sizes: &[Picture]) -> &Picture {
    let found = sizes.iter().find(|p| p.w.max(p.h) <= 1024);
    found.unwrap_or(&sizes[sizes.len() - 1])
}

/// Every pixel under the stroke, and what it goes around.
fn covered(w: usize, h: usize, stroke: &Stroke) -> Option<Vec<u8>> {
    let (first, rest) = stroke.points.split_first()?;
    let mut mask = Mask::new(w as u32, h as u32)?;
    let mut line = PathBuilder::new();
    line.move_to(first[0], first[1]);
    // One point alone is still a dot.
    line.line_to(first[0] + 0.01, first[1]);
    rest.iter().for_each(|p| line.line_to(p[0], p[1]));
    let line = line.finish()?;
    let brush = tiny_skia::Stroke {
        width: stroke.width.max(1.),
        line_cap: LineCap::Round,
        line_join: LineJoin::Round,
        ..Default::default()
    };
    let thick = line.stroke(&brush, 1.)?;
    mask.fill_path(&thick, FillRule::Winding, true, Transform::identity());
    let last = rest.last().unwrap_or(first);
    let gap = (last[0] - first[0]).hypot(last[1] - first[1]);
    let bounds = line.bounds();
    let size = bounds.width().hypot(bounds.height());
    if size > 3. * stroke.width && gap < (0.2 * size).max(1.5 * stroke.width) {
        mask.fill_path(&line, FillRule::Winding, true, Transform::identity());
    }
    Some(
        mask.data()
            .iter()
            .map(|&v| if v > 0 { 255 } else { 0 })
            .collect(),
    )
}

impl Open {
    fn base(&mut self, state: &State) -> &mut Base {
        let original = state.original && self.original.is_some();
        if self.base.original != original || self.base.erased != state.erased {
            let from = match &self.original {
                Some(file) if original => file,
                _ => &self.file,
            };
            let mut picture = from.picture.clone();
            for patch in state.erased.iter().filter_map(|&n| self.patches.get(n)) {
                for (y, line) in patch.picture.px.chunks_exact(patch.picture.w).enumerate() {
                    let at = (patch.y + y) * picture.w + patch.x;
                    picture.px[at..at + line.len()].copy_from_slice(line);
                }
            }
            self.base = Base::new(original, state.erased.clone(), picture);
        }
        &mut self.base
    }
    fn draw(&self, state: &State, view: Rect, out: (usize, usize), fine: bool) -> Picture {
        let base = &self.base;
        let scene = Scene {
            sizes: &base.sizes,
            auto: &base.auto,
            mask: base.mask.as_ref(),
            relief: base.relief.as_ref(),
            blurred: base.blurred.as_ref().map(|b| &b.1),
        };
        look::draw(&scene, state, view, out, fine)
    }
    fn info(&self, originals: &Originals) -> V {
        json!({
            "path": file::path_to(&self.path),
            "name": self.path.file_name().unwrap_or_default().to_string_lossy(),
            "width": self.file.picture.w,
            "height": self.file.picture.h,
            "original": self.original.as_ref().map(|o| [o.picture.w, o.picture.h]),
            "kept": originals.has(&self.hash),
            "format": format!("{:?}", self.file.format).to_uppercase(),
            "writable": file::writable(self.file.format) && !moves(&self.data),
        })
    }
}

/// Animated PNG and WebP: writing one picture over them would lose the rest.
fn moves(data: &[u8]) -> bool {
    let head = &data[..data.len().min(4096)];
    let has = |what: &[u8]| head.windows(what.len()).any(|w| w == what);
    (data.starts_with(b"\x89PNG") && has(b"acTL")) || (data.starts_with(b"RIFF") && has(b"ANIM"))
}

fn task(a: &V) -> Result<Task> {
    let name = a["task"].as_str().unwrap_or_default();
    Task::named(name).ok_or_else(|| "Unknown task.".into())
}

fn state(a: &V) -> Result<State> {
    Ok(serde_json::from_value(a["state"].clone())?)
}

impl Editor {
    pub fn new(folder: &Path) -> Self {
        Self {
            originals: Originals(folder.join("originals")),
            models: folder.join("models"),
            brain: Brain::new(&folder.join("models")),
            open: None,
        }
    }
    /// The open picture, with all that `state` needs to be drawn.
    fn ready(&mut self, state: &State) -> Result<&mut Open> {
        let open = self.open.as_mut().ok_or("There is no picture open.")?;
        open.base(state)
            .prepare(state, &mut self.brain, &self.models)?;
        Ok(open)
    }
    fn open(&mut self, path: PathBuf) -> Result<V> {
        let data = fs::read(&path)?;
        let hash = file::hash(&data);
        let loaded = file::load(&data)?;
        let original = self
            .originals
            .of(&hash)
            .and_then(|data| file::load(&data).ok());
        let base = Base::new(false, Vec::new(), loaded.picture.clone());
        let open = Open {
            path,
            data,
            hash,
            file: loaded,
            original,
            patches: Vec::new(),
            base,
        };
        let info = open.info(&self.originals);
        self.open = Some(open);
        Ok(info)
    }
    /// An answer, and pixels if they were asked for.
    pub fn call(&mut self, name: &str, a: &V) -> Result<(V, Option<Vec<u8>>)> {
        match name {
            "open" => Ok((self.open(file::path_from(&a["path"]))?, None)),
            "frame" => {
                let state = state(a)?;
                let view: Rect = serde_json::from_value(a["view"].clone())?;
                let side = |v: &V| v.as_u64().unwrap_or(1).clamp(1, 8192) as usize;
                let out = (side(&a["width"]), side(&a["height"]));
                let open = self.ready(&state)?;
                let picture = open.draw(&state, view, out, a["fine"] == true);
                let base = &open.base.sizes[0];
                let to = look::matrix(base.w, base.h, &state, view, out).0;
                Ok((
                    json!({"width": out.0, "height": out.1, "matrix": to}),
                    Some(picture.px.into_flattened()),
                ))
            }
            // The picture with every filter, one under another, the first without any.
            "filters" => {
                let mut state = state(a)?;
                let side = a["side"].as_u64().unwrap_or(64).clamp(16, 256) as usize;
                let open = self.ready(&state)?;
                let base = &open.base.sizes[0];
                let c = look::crop(base.w, base.h, &state);
                let size = c.w.min(c.h);
                let view = Rect {
                    x: c.x + (c.w - size) / 2.,
                    y: c.y + (c.h - size) / 2.,
                    w: size,
                    h: size,
                };
                state.filter.amount = 100.;
                state.filter.name.clear();
                let mut all = open.draw(&state, view, (side, side), false).px;
                for (name, _) in FILTERS {
                    state.filter.name = name.into();
                    all.extend(open.draw(&state, view, (side, side), false).px);
                }
                let names: Vec<_> = FILTERS.iter().map(|f| f.0).collect();
                Ok((
                    json!({"side": side, "names": names}),
                    Some(all.into_flattened()),
                ))
            }
            "save" => Ok((
                self.save(&state(a)?, Some(&a["path"]).filter(|p| !p.is_null()))?,
                None,
            )),
            "need" => {
                let bytes = brain::missing(&self.models, task(a)?);
                Ok((json!({"bytes": bytes}), None))
            }
            // The slow part, apart from the frames.
            "prepare" => {
                let mut state = state(a)?;
                match task(a)? {
                    Task::Background if state.background.kind == Kind::Keep => {
                        state.background.kind = Kind::Remove;
                    }
                    Task::Depth if state.lamps.is_empty() => {
                        let lamp = json!({"x": 0, "y": 0, "color": [0, 0, 0], "intensity": 0, "softness": 0});
                        state.lamps.push(serde_json::from_value(lamp)?);
                    }
                    _ => {}
                }
                self.ready(&state)?;
                Ok((V::Null, None))
            }
            "erase" => {
                let state = state(a)?;
                let stroke: Stroke = serde_json::from_value(a["stroke"].clone())?;
                let open = self.open.as_mut().ok_or("There is no picture open.")?;
                let picture = &open.base(&state).sizes[0];
                let mask = covered(picture.w, picture.h, &stroke);
                let mask = mask.filter(|m| m.contains(&255)).ok_or("cancelled")?;
                let patch = self.brain.erase(picture, &mask)?;
                open.patches.push(patch);
                Ok((json!({"patch": open.patches.len() - 1}), None))
            }
            "rest" => {
                self.brain.rest();
                Ok((V::Null, None))
            }
            _ => Err(format!("Unknown request: {name}").into()),
        }
    }
    /// Over the open file, or in another one. It goes on with what was written.
    fn save(&mut self, state: &State, to: Option<&V>) -> Result<V> {
        let originals = &self.originals;
        let open = self.open.as_mut().ok_or("There is no picture open.")?;
        let to = to.map_or_else(|| open.path.clone(), file::path_from);
        let same = fs::canonicalize(&to).ok() == fs::canonicalize(&open.path).ok();
        let format = if same {
            Some(open.file.format).filter(|f| file::writable(*f) && !moves(&open.data))
        } else {
            file::format_of(&to)
        };
        let format = format.ok_or("needs-png")?;
        let before = match fs::read(&to) {
            Ok(data) => Some(data),
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => None,
            Err(e) => return Err(e.into()),
        };
        if same && before.as_ref().is_some_and(|d| *d != open.data) {
            return Err("changed".into());
        }
        open.base(state)
            .prepare(state, &mut self.brain, &self.models)?;
        let base = &open.base.sizes[0];
        let view = look::crop(base.w, base.h, state);
        let picture = open.draw(state, view, (view.w as usize, view.h as usize), true);
        let from = match &open.original {
            Some(original) if state.original => original,
            _ => &open.file,
        };
        // What nobody changed, and the original, stay byte by byte: packing a picture again wears it.
        let data = if same && state.untouched() {
            let original = originals
                .of(&open.hash)
                .filter(|_| state.original && open.original.is_some());
            original.unwrap_or_else(|| open.data.clone())
        } else {
            file::encode(&picture, format, from)?
        };
        if let Some(before) = before {
            originals.keep(&before, &data)?;
        }
        file::write(&to, &data)?;
        self.open(to)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    struct Folder(PathBuf);
    impl Folder {
        fn new(name: &str) -> Self {
            let name = format!("bonpland-photos-{name}-{}", std::process::id());
            let path = std::env::temp_dir().join(name);
            let _ = fs::remove_dir_all(&path);
            fs::create_dir_all(&path).unwrap();
            Self(path)
        }
        fn picture(&self, name: &str) -> PathBuf {
            let mut image = image::RgbImage::new(200, 100);
            for (x, y, p) in image.enumerate_pixels_mut() {
                *p = image::Rgb([x as u8, y as u8 * 2, 60]);
            }
            let path = self.0.join(name);
            image.save(&path).unwrap();
            path
        }
    }
    impl Drop for Folder {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }
    fn size(path: &Path) -> (u32, u32) {
        image::image_dimensions(path).unwrap()
    }

    #[test]
    fn saving_and_going_back() {
        let folder = Folder::new("save");
        let path = folder.picture("a b.jpg");
        let first = fs::read(&path).unwrap();
        let mut editor = Editor::new(&folder.0.join("data"));
        let info = editor.call("open", &json!({"path": path})).unwrap().0;
        assert_eq!(
            (&info["format"], &info["kept"]),
            (&json!("JPEG"), &json!(false))
        );
        let turned = json!({"state": {"turn": 1, "light": {"brightness": 20}}});
        let info = editor.call("save", &turned).unwrap().0;
        assert_eq!((size(&path), &info["kept"]), ((100, 200), &json!(true)));
        assert_eq!(info["original"], json!([200, 100]));
        editor
            .call(
                "save",
                &json!({"state": {"filter": {"name": "Noir", "amount": 100}}}),
            )
            .unwrap();
        assert_eq!(size(&path), (100, 200));
        // As the page sends it: what is off keeps its last amount.
        let mut state = json!({
            "original": true,
            "background": {"kind": "keep", "blur": 50, "color": [255, 255, 255]},
            "filter": {"name": "", "amount": 100},
        });
        let info = editor.call("save", &json!({"state": state})).unwrap().0;
        assert_eq!(
            fs::read(&path).unwrap(),
            first,
            "the same file, byte by byte"
        );
        assert_eq!(info["kept"], false, "there is nothing to go back to");
        state["original"] = json!(false);
        editor.call("save", &json!({"state": state})).unwrap();
        assert_eq!(fs::read(&path).unwrap(), first, "nothing was changed");
    }

    #[test]
    fn a_copy_leaves_the_file_alone() {
        let folder = Folder::new("copy");
        let path = folder.picture("a.png");
        let first = fs::read(&path).unwrap();
        let mut editor = Editor::new(&folder.0.join("data"));
        editor.call("open", &json!({"path": path})).unwrap();
        let copy = folder.0.join("b.webp");
        let crop = json!({"x": 0, "y": 0, "w": 0.5, "h": 0.5});
        let info = editor
            .call("save", &json!({"path": copy, "state": {"crop": crop}}))
            .unwrap()
            .0;
        assert_eq!((size(&copy), &info["name"]), ((100, 50), &json!("b.webp")));
        assert_eq!(fs::read(&path).unwrap(), first);
        let odd = json!({"path": folder.0.join("b.xyz"), "state": {}});
        assert_eq!(
            editor.call("save", &odd).unwrap_err().to_string(),
            "needs-png"
        );
    }

    #[test]
    fn a_file_that_somebody_else_changed_is_not_written_over() {
        let folder = Folder::new("changed");
        let path = folder.picture("a.png");
        let mut editor = Editor::new(&folder.0.join("data"));
        editor.call("open", &json!({"path": path})).unwrap();
        fs::write(&path, "newer").unwrap();
        let error = editor.call("save", &json!({"state": {"turn": 1}}));
        assert_eq!(error.unwrap_err().to_string(), "changed");
        assert_eq!(fs::read(&path).unwrap(), b"newer");
    }

    #[test]
    fn a_lasso_covers_what_it_goes_around() {
        let stroke = |points: &[[f32; 2]]| Stroke {
            width: 4.,
            points: points.to_vec(),
            ..Stroke::default()
        };
        let at = |points: &[[f32; 2]], x: usize, y: usize| {
            covered(100, 80, &stroke(points)).unwrap()[y * 100 + x] == 255
        };
        let ring = [[20., 20.], [60., 20.], [60., 60.], [20., 60.], [21., 24.]];
        assert!(at(&ring, 40, 40) && at(&ring, 20, 40) && !at(&ring, 80, 40));
        let line = [[20., 20.], [60., 20.], [60., 60.]];
        assert!(at(&line, 40, 20) && !at(&line, 50, 30));
        assert!(at(&[[50., 50.]], 50, 50) && !at(&[[50., 50.]], 55, 50));
        assert!(covered(100, 80, &stroke(&[])).is_none());
    }

    #[cfg(unix)]
    #[test]
    fn a_name_that_is_not_text() {
        use std::os::unix::ffi::OsStrExt;
        let folder = Folder::new("name");
        let path = folder.0.join(std::ffi::OsStr::from_bytes(b"\xffa.png"));
        fs::rename(folder.picture("a.png"), &path).unwrap();
        let mut editor = Editor::new(&folder.0.join("data"));
        let info = editor.call("open", &json!({"path": file::path_to(&path)}));
        let info = info.unwrap().0;
        assert_eq!(file::path_from(&info["path"]), path);
        editor.call("save", &json!({"state": {"turn": 1}})).unwrap();
        assert_eq!(size(&path), (100, 200));
    }

    #[test]
    fn a_frame_has_the_size_that_was_asked_for() {
        let folder = Folder::new("frame");
        let path = folder.picture("a.png");
        let mut editor = Editor::new(&folder.0.join("data"));
        assert!(editor.call("frame", &json!({"state": {}})).is_err());
        editor.call("open", &json!({"path": path})).unwrap();
        let view = json!({"x": 0, "y": 0, "w": 200, "h": 100});
        let ask = json!({"state": {}, "view": view, "width": 50, "height": 25});
        let (info, pixels) = editor.call("frame", &ask).unwrap();
        assert_eq!(pixels.unwrap().len(), 50 * 25 * 4);
        assert_eq!(info["matrix"][0], json!(4.));
        let (info, pixels) = editor
            .call("filters", &json!({"state": {}, "side": 20}))
            .unwrap();
        assert_eq!(info["names"].as_array().unwrap().len(), 15);
        assert_eq!(pixels.unwrap().len(), 16 * 20 * 20 * 4);
    }
}
