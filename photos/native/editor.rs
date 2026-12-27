//! One open picture. The page sends what to do as JSON and gets JSON back, and pixels for its canvas.
use super::{
    file::{self, Loaded, Originals},
    look::{self, Grade, Scene, FILTERS},
    picture::Picture,
    state::{Rect, State},
    Result,
};
use serde_json::{json, Value as V};
use std::{
    fs,
    path::{Path, PathBuf},
};

pub struct Editor {
    originals: Originals,
    open: Option<Open>,
}

struct Open {
    path: PathBuf,
    /// The file as it was read: what is written over it has to come from this, and not from a newer one.
    data: Vec<u8>,
    hash: String,
    file: Loaded,
    original: Option<Loaded>,
    base: Base,
}

/// What is made once for each source of pixels.
struct Base {
    original: bool,
    sizes: Vec<Picture>,
    auto: Grade,
}

impl Base {
    fn new(original: bool, picture: Picture) -> Self {
        let mut sizes = vec![picture];
        while sizes[sizes.len() - 1].w.min(sizes[sizes.len() - 1].h) > 64 {
            sizes.push(sizes[sizes.len() - 1].half());
        }
        let small = sizes.iter().find(|p| p.w.max(p.h) <= 1024);
        let auto = Grade::auto(small.unwrap_or(&sizes[0]));
        Self {
            original,
            sizes,
            auto,
        }
    }
}

impl Open {
    fn base(&mut self, state: &State) -> &Base {
        let original = state.original && self.original.is_some();
        if self.base.original != original {
            let from = match &self.original {
                Some(file) if original => file,
                _ => &self.file,
            };
            self.base = Base::new(original, from.picture.clone());
        }
        &self.base
    }
    fn draw(&mut self, state: &State, view: Rect, out: (usize, usize), fine: bool) -> Picture {
        let base = self.base(state);
        let scene = Scene {
            sizes: &base.sizes,
            auto: &base.auto,
            mask: None,
            relief: None,
            blurred: None,
        };
        look::draw(&scene, state, view, out, fine)
    }
    fn info(&self, originals: &Originals) -> V {
        json!({
            "path": self.path,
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

fn state(a: &V) -> Result<State> {
    Ok(serde_json::from_value(a["state"].clone())?)
}

impl Editor {
    pub fn new(folder: &Path) -> Self {
        Self {
            originals: Originals(folder.join("originals")),
            open: None,
        }
    }
    fn opened(&mut self) -> Result<&mut Open> {
        self.open
            .as_mut()
            .ok_or_else(|| "There is no picture open.".into())
    }
    fn open(&mut self, path: PathBuf) -> Result<V> {
        let data = fs::read(&path)?;
        let hash = file::hash(&data);
        let loaded = file::load(&data)?;
        let original = self
            .originals
            .of(&hash)
            .and_then(|data| file::load(&data).ok());
        let base = Base::new(false, loaded.picture.clone());
        let open = Open {
            path,
            data,
            hash,
            file: loaded,
            original,
            base,
        };
        let info = open.info(&self.originals);
        self.open = Some(open);
        Ok(info)
    }
    /// An answer, and pixels if they were asked for.
    pub fn call(&mut self, name: &str, a: &V) -> Result<(V, Option<Vec<u8>>)> {
        match name {
            "open" => {
                let path = a["path"].as_str().unwrap_or_default();
                Ok((self.open(path.into())?, None))
            }
            "frame" => {
                let state = state(a)?;
                let view: Rect = serde_json::from_value(a["view"].clone())?;
                let side = |v: &V| v.as_u64().unwrap_or(1).clamp(1, 8192) as usize;
                let out = (side(&a["width"]), side(&a["height"]));
                let open = self.opened()?;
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
                let open = self.opened()?;
                let base = &open.base(&state).sizes[0];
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
            "save" => Ok((self.save(&state(a)?, a["path"].as_str())?, None)),
            _ => Err(format!("Unknown request: {name}").into()),
        }
    }
    /// Over the open file, or in another one. It goes on with what was written.
    fn save(&mut self, state: &State, to: Option<&str>) -> Result<V> {
        let originals = &self.originals;
        let open = self.open.as_mut().ok_or("There is no picture open.")?;
        let to = to.map_or_else(|| open.path.clone(), PathBuf::from);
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
        let base = &open.base(state).sizes[0];
        let view = look::crop(base.w, base.h, state);
        let picture = open.draw(state, view, (view.w as usize, view.h as usize), true);
        let from = match &open.original {
            Some(original) if state.original => original,
            _ => &open.file,
        };
        // The original itself comes back byte by byte, and not packed again.
        let kept = originals.of(&open.hash).filter(|_| {
            let same_look = *state
                == State {
                    original: true,
                    ..State::default()
                };
            same && same_look && open.original.is_some()
        });
        let data = match kept {
            Some(data) => data,
            None => file::encode(&picture, format, from)?,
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
        editor
            .call("save", &json!({"state": {"original": true}}))
            .unwrap();
        assert_eq!(
            fs::read(&path).unwrap(),
            first,
            "the same file, byte by byte"
        );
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
