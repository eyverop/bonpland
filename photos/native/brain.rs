//! Local models. Only the first use of a tool needs a download.
use super::{
    file,
    picture::{rows, Map, Picture},
    Result,
};
use ort::{environment::Environment, ep, session::Session, value::Tensor};
use std::{
    collections::{hash_map::Entry, HashMap},
    fs,
    path::{Path, PathBuf},
    process::Command,
    sync::{
        atomic::{AtomicBool, Ordering},
        OnceLock,
    },
    thread,
    time::Duration,
};

#[derive(Clone, Copy, PartialEq, Eq, Hash)]
pub enum Task {
    Erase,
    Background,
    Depth,
}

impl Task {
    pub fn named(name: &str) -> Option<Self> {
        match name {
            "erase" => Some(Self::Erase),
            "background" => Some(Self::Background),
            "depth" => Some(Self::Depth),
            _ => None,
        }
    }

    fn model(self) -> Download {
        match self {
            Self::Erase => Download {
                name: "lama-cv.onnx",
                bytes: 92_591_623,
                sha: "7df918ac3921d3daf0aae1d219776cf0dc4e4935f035af81841b40adcf74fdf2",
                url: "https://huggingface.co/opencv/inpainting_lama/resolve/aee6d22f0a13e5e35af1c9a1c3afd62841fc6f3f/inpainting_lama_2025jan.onnx",
            },
            Self::Background => Download {
                name: "ormbg8.onnx",
                bytes: 44_315_205,
                sha: "ffbcae62a7b675d616e64cb392ee028786c4cf74f83596590fba13733ef00171",
                url: "https://huggingface.co/onnx-community/ormbg-ONNX/resolve/034e2d884afbab897e10e78fc5bb566b29533fd6/onnx/model_quantized.onnx",
            },
            Self::Depth => Download {
                name: "depth8.onnx",
                bytes: 27_258_801,
                sha: "fcf51f1b230362b28690bb9d1809bf0431f29cad20534e3f589bd7285547f20d",
                url: "https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/4472b7362082ad9968fee890ca0f1e5aca36b93d/onnx/model_quantized.onnx",
            },
        }
    }
}

struct Download {
    name: &'static str,
    bytes: u64,
    sha: &'static str,
    url: &'static str,
}

const LIB: &str = "libonnxruntime.so.1.28.3";
const ENGINE: Download = if cfg!(target_arch = "aarch64") {
    Download {
        name: LIB,
        bytes: 8_123_797,
        sha: "6c6b1ae96d7b0be9f555092857c6a4f2b0b5587a5298d732d9e52e8253038ce7",
        url: "https://github.com/microsoft/onnxruntime/releases/download/v1.28.3/onnxruntime-linux-aarch64-1.28.3.tgz",
    }
} else {
    Download {
        name: LIB,
        bytes: 9_130_098,
        sha: "db14e4863bd37893fc59729d986ab2a0d043d10b7d44da1913c4982b7e3d009c",
        url: "https://github.com/microsoft/onnxruntime/releases/download/v1.28.3/onnxruntime-linux-x64-1.28.3.tgz",
    }
};

fn size(path: &Path) -> u64 {
    path.metadata().map_or(0, |m| m.len())
}

impl Download {
    fn part(&self, folder: &Path) -> PathBuf {
        folder.join(format!("{}.part", self.name))
    }

    fn left(&self, folder: &Path) -> u64 {
        let installed = if self.name == LIB {
            if cfg!(target_arch = "aarch64") {
                20_657_248
            } else {
                24_301_616
            }
        } else {
            self.bytes
        };
        if size(&folder.join(self.name)) == installed {
            return 0;
        }
        // Only a verified file can be ready.
        let n = size(&self.part(folder));
        if n < self.bytes {
            self.bytes - n
        } else {
            self.bytes
        }
    }

    fn download(&self, part: &Path, progress: impl Fn(u64), cancel: &AtomicBool) -> Result<()> {
        let mut curl = Command::new("curl")
            .args([
                "-q",
                "--proto",
                "=https",
                "--proto-redir",
                "=https",
                "-fsL",
                "--connect-timeout",
                "15",
                "--speed-limit",
                "1",
                "--speed-time",
                "30",
                "-C",
                "-",
                "-o",
            ])
            .arg(part)
            .arg(self.url)
            .spawn()
            .map_err(|_| "offline")?;
        loop {
            if cancel.load(Ordering::Relaxed) {
                let _ = curl.kill();
                let _ = curl.wait();
                return Err("cancelled".into());
            }
            if let Some(status) = curl.try_wait().map_err(|_| "offline")? {
                return match status.code() {
                    Some(0) => Ok(()),
                    Some(23) => Err("full".into()),
                    Some(33) => {
                        let _ = fs::remove_file(part);
                        Err("offline".into())
                    }
                    _ => Err("offline".into()),
                };
            }
            progress(size(part).min(self.bytes));
            thread::sleep(Duration::from_millis(100));
        }
    }

    fn install(&self, folder: &Path, cancel: &AtomicBool) -> Result<()> {
        let part = self.part(folder);
        let to = folder.join(self.name);
        if size(&part) != self.bytes
            || file::hash(&fs::read(&part).map_err(|_| "full")?) != self.sha
        {
            let _ = fs::remove_file(&part);
            return Err("damaged".into());
        }
        if cancel.load(Ordering::Relaxed) {
            return Err("cancelled".into());
        }
        if self.name == LIB {
            // Read just the library, without unpacking links into the models folder.
            let archive = self
                .url
                .rsplit('/')
                .next()
                .unwrap()
                .trim_end_matches(".tgz");
            let tar = Command::new("tar")
                .env_remove("TAR_OPTIONS")
                .args(["-xOzf", "-"])
                .arg(format!("{archive}/lib/{LIB}"))
                .stdin(fs::File::open(&part).map_err(|_| "full")?)
                .output()
                .map_err(|_| "damaged")?;
            if !tar.status.success() || tar.stdout.is_empty() {
                return Err("damaged".into());
            }
            file::write(&to, &tar.stdout).map_err(|_| "full")?;
            let _ = fs::remove_file(part);
        } else {
            fs::rename(part, to).map_err(|_| "full")?;
        }
        Ok(())
    }
}

pub fn missing(folder: &Path, task: Task) -> u64 {
    ENGINE.left(folder) + task.model().left(folder)
}

pub fn fetch(
    folder: &Path,
    task: Task,
    progress: &dyn Fn(u64, u64),
    cancel: &AtomicBool,
) -> Result<()> {
    if cancel.load(Ordering::Relaxed) {
        return Err("cancelled".into());
    }
    fs::create_dir_all(folder).map_err(|_| "full")?;
    let total = missing(folder, task);
    let mut done = 0;
    progress(0, total);
    for file in [ENGINE, task.model()] {
        let left = file.left(folder);
        if left == 0 {
            continue;
        }
        let part = file.part(folder);
        if size(&part) < file.bytes {
            let start = file.bytes - left;
            file.download(
                &part,
                |n| progress(done + n.saturating_sub(start), total),
                cancel,
            )?;
        }
        file.install(folder, cancel)?;
        done += left;
        progress(done, total);
    }
    Ok(())
}

pub struct Brain {
    folder: PathBuf,
    sessions: HashMap<Task, Session>,
}

impl Brain {
    pub fn new(folder: &Path) -> Self {
        Self {
            folder: folder.to_owned(),
            sessions: HashMap::new(),
        }
    }

    pub fn rest(&mut self) {
        self.sessions.clear();
    }

    fn session(&mut self, task: Task) -> Result<&mut Session> {
        match self.sessions.entry(task) {
            Entry::Occupied(entry) => Ok(entry.into_mut()),
            Entry::Vacant(entry) => {
                // ort allows only one environment in the process, even after the last session.
                static ENV: OnceLock<ort::Result<Environment>> = OnceLock::new();
                let builder = ort::init_from(self.folder.join(LIB))?;
                let env = ENV
                    .get_or_init(|| builder.with_telemetry(false).build())
                    .as_ref()
                    .map_err(|e| e.to_string())?;
                let cpu = ep::CPU::default()
                    .with_arena_allocator(false)
                    .build()
                    .error_on_failure();
                let session = Session::builder(env)?
                    .with_execution_providers([cpu])
                    .map_err(ort::Error::<()>::from)?
                    .with_intra_threads(4)
                    .map_err(ort::Error::<()>::from)?
                    .commit_from_file(self.folder.join(task.model().name))?;
                Ok(entry.insert(session))
            }
        }
    }

    pub fn background(&mut self, picture: &Picture) -> Result<Map<1>> {
        self.map(picture, Task::Background, 1024)
    }

    pub fn depth(&mut self, picture: &Picture) -> Result<Map<1>> {
        self.map(picture, Task::Depth, 518)
    }

    fn map(&mut self, picture: &Picture, task: Task, side: usize) -> Result<Map<1>> {
        let session = self.session(task)?;
        let image = input(picture, side, task == Task::Depth)?;
        let out = session.run(ort::inputs![image])?;
        let (_, values) = out[0].try_extract_tensor::<f32>()?;
        if values.len() != side * side || values.iter().any(|v| !v.is_finite()) {
            return Err("damaged".into());
        }
        let (low, high) = if task == Task::Depth {
            let low = values.iter().copied().fold(f32::INFINITY, f32::min);
            let high = values.iter().copied().fold(f32::NEG_INFINITY, f32::max);
            (low, high)
        } else {
            (0., 1.)
        };
        let range = (high - low).max(f32::EPSILON);
        Ok(Map {
            w: side,
            h: side,
            v: values
                .iter()
                .map(|v| [((v - low) / range).clamp(0., 1.)])
                .collect(),
        })
    }

    pub fn erase(&mut self, picture: &Picture, mask: &[u8]) -> Result<Patch> {
        let mut patch = Patch::around(picture, mask)?;
        let area = patch.area(mask, picture.w);
        let session = self.session(Task::Erase)?;
        let image = input(&patch.picture, SIDE, false)?;
        let mask = Tensor::from_array(([1, 1, SIDE, SIDE], area.v.as_flattened().to_vec()))?;
        let out = session.run(ort::inputs!["image" => image, "mask" => mask])?;
        let (_, rgb) = out[0].try_extract_tensor::<f32>()?;
        if rgb.len() != 3 * SIDE * SIDE {
            return Err("damaged".into());
        }
        let fill = Map {
            w: SIDE,
            h: SIDE,
            v: (0..SIDE * SIDE)
                .map(|i| std::array::from_fn(|k| rgb[k * SIDE * SIDE + i]))
                .collect(),
        };
        patch.blend(&fill, &area);
        Ok(patch)
    }
}

fn input(p: &Picture, side: usize, depth: bool) -> Result<Tensor<f32>> {
    let small = p.resized(0., 0., p.w as f32, p.h as f32, (side, side));
    let mut data = Vec::with_capacity(3 * side * side);
    for k in 0..3 {
        data.extend(small.px.iter().map(|p| {
            let v = p[k] as f32 / 255.;
            if depth {
                (v - [0.485, 0.456, 0.406][k]) / [0.229, 0.224, 0.225][k]
            } else {
                v
            }
        }));
    }
    Ok(Tensor::from_array(([1, 3, side, side], data))?)
}

const SIDE: usize = 512;

#[derive(Debug)]
pub struct Patch {
    pub x: usize,
    pub y: usize,
    pub picture: Picture,
}

impl Patch {
    fn around(p: &Picture, mask: &[u8]) -> Result<Self> {
        if p.w.checked_mul(p.h) != Some(mask.len()) || mask.len() != p.px.len() {
            return Err("Wrong mask size.".into());
        }
        let (mut left, mut top, mut right, mut bottom) = (p.w, p.h, 0, 0);
        for (i, &a) in mask.iter().enumerate() {
            if a != 0 {
                let (x, y) = (i % p.w, i / p.w);
                left = left.min(x);
                top = top.min(y);
                right = right.max(x + 1);
                bottom = bottom.max(y + 1);
            }
        }
        if right == 0 {
            return Err("Empty mask.".into());
        }
        let side = ((right - left).max(bottom - top) * 5 / 2).max(SIDE);
        let (w, h) = (side.min(p.w), side.min(p.h));
        let x = ((left + right) / 2).saturating_sub(w / 2).min(p.w - w);
        let y = ((top + bottom) / 2).saturating_sub(h / 2).min(p.h - h);
        let mut picture = Picture::new(w, h);
        for (j, row) in picture.px.chunks_mut(w).enumerate() {
            let start = (y + j) * p.w + x;
            row.copy_from_slice(&p.px[start..start + w]);
        }
        Ok(Self { x, y, picture })
    }

    fn area(&self, mask: &[u8], width: usize) -> Map<1> {
        let (w, h) = (self.picture.w, self.picture.h);
        let mut area = Map {
            w: SIDE,
            h: SIDE,
            v: vec![[0.]; SIDE * SIDE],
        };
        // Cover even a one-pixel stroke, with three extra pixels for the seam.
        let span = |i: usize, size: usize| {
            (i * SIDE / size).saturating_sub(3)..(((i + 1) * SIDE).div_ceil(size) + 3).min(SIDE)
        };
        for y in 0..h {
            let start = (self.y + y) * width + self.x;
            for (x, &a) in mask[start..start + w].iter().enumerate() {
                if a != 0 {
                    let r = span(x, w);
                    for j in span(y, h) {
                        area.v[j * SIDE + r.start..j * SIDE + r.end].fill([1.]);
                    }
                }
            }
        }
        area
    }

    fn blend(&mut self, fill: &Map<3>, area: &Map<1>) {
        let mut soft = area.clone();
        soft.blur(1);
        let (w, h) = (self.picture.w, self.picture.h);
        rows(&mut self.picture.px, w, |y, row| {
            let v = (y as f32 + 0.5) / h as f32;
            for (x, p) in row.iter_mut().enumerate() {
                let u = (x as f32 + 0.5) / w as f32;
                if area.sample(u, v)[0] < 0.5 {
                    continue;
                }
                let a = (2. * soft.sample(u, v)[0] - 1.).clamp(0., 1.);
                let rgb = fill.sample(u, v);
                for k in 0..3 {
                    let old = p[k] as f32;
                    p[k] = (old + a * (rgb[k] - old) + 0.5) as u8;
                }
            }
        });
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn tools_share_the_engine_and_resume_partial_files() -> Result<()> {
        for (name, task) in [
            ("erase", Task::Erase),
            ("background", Task::Background),
            ("depth", Task::Depth),
        ] {
            assert!(Task::named(name) == Some(task));
        }
        assert!(Task::named("other").is_none());
        let folder = std::env::temp_dir().join(format!("bonpland-brain-{}", std::process::id()));
        fs::create_dir(&folder)?;
        let task = Task::Depth;
        let model = task.model();
        let total = ENGINE.bytes + model.bytes;
        assert_eq!(missing(&folder, task), total);
        fs::write(model.part(&folder), b"abc")?;
        assert_eq!(missing(&folder, task), total - 3);
        let cancel = AtomicBool::new(true);
        let result = fetch(&folder, task, &|_, _| panic!(), &cancel);
        assert_eq!(result.unwrap_err().to_string(), "cancelled");
        cancel.store(false, Ordering::Relaxed);
        let small = Download {
            bytes: 3,
            sha: "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
            ..model
        };
        small.install(&folder, &cancel)?;
        assert_eq!(small.left(&folder), 0);
        assert_eq!(missing(&folder, task), total);
        fs::write(small.part(&folder), b"bad")?;
        assert_eq!(
            small.install(&folder, &cancel).unwrap_err().to_string(),
            "damaged"
        );
        assert!(!small.part(&folder).exists());
        assert_eq!(fs::read(folder.join(small.name))?, b"abc");
        fs::remove_dir_all(folder)?;
        Ok(())
    }

    #[test]
    fn empty_and_wrong_masks_need_no_model() {
        let mut brain = Brain::new(Path::new("."));
        let p = Picture::new(2, 3);
        for mask in [&[][..], &[0; 6], &[255; 5], &[255; 7]] {
            assert!(brain.erase(&p, mask).is_err());
        }
    }

    #[test]
    fn a_patch_fits_the_picture_and_only_blends_inside() -> Result<()> {
        let mut p = Picture::new(900, 700);
        p.px.fill([10, 20, 30, 77]);
        let mut mask = vec![0; p.px.len()];
        mask[600 * p.w + 800] = 255;
        let mut patch = Patch::around(&p, &mask)?;
        assert_eq!(
            (patch.x, patch.y, patch.picture.w, patch.picture.h),
            (388, 188, 512, 512)
        );
        let area = patch.area(&mask, p.w);
        let fill = Map {
            w: 1,
            h: 1,
            v: vec![[210., 120., 80.]],
        };
        patch.blend(&fill, &area);
        let i = 412 * SIDE + 412;
        assert_eq!(patch.picture.px[i], [210, 120, 80, 77]);
        assert!((11..210).contains(&patch.picture.px[i + 3][0]));
        for (n, px) in patch.picture.px.iter().enumerate() {
            if (n % SIDE).abs_diff(412) > 3 || (n / SIDE).abs_diff(412) > 3 {
                assert_eq!(*px, [10, 20, 30, 77]);
            }
        }
        mask[600 * p.w + 501] = 255;
        let patch = Patch::around(&p, &mask)?;
        assert_eq!(
            (patch.x, patch.y, patch.picture.w, patch.picture.h),
            (150, 0, 750, 700)
        );
        assert_eq!(
            patch.area(&mask, p.w).sample(351.5 / 750., 600.5 / 700.),
            [1.]
        );
        Ok(())
    }

    #[test]
    #[ignore]
    fn models() -> Result<()> {
        let folder = PathBuf::from(std::env::var("PHOTOS_MODELS")?);
        let out = PathBuf::from(std::env::var("CARGO_TARGET_DIR")?);
        let _ = ort::init_from(std::env::var("ORT_DYLIB_PATH")?)?;
        let mut brain = Brain::new(&folder);
        let p = file::load(&fs::read(folder.join("t-astronaut.png"))?)?.picture;
        // The round badge on the suit.
        let mask: Vec<_> = (0..p.px.len())
            .map(|i| {
                let dx = (i % p.w) as i32 - 171;
                let dy = (i / p.w) as i32 - 386;
                if dx * dx + dy * dy <= 44 * 44 {
                    255
                } else {
                    0
                }
            })
            .collect();
        let patch = brain.erase(&p, &mask)?;
        assert_ne!(patch.picture.px[386 * p.w + 171], p.px[386 * p.w + 171]);
        image::save_buffer(
            out.join("erase.png"),
            patch.picture.bytes(),
            patch.picture.w as u32,
            patch.picture.h as u32,
            image::ColorType::Rgba8,
        )?;
        for (name, map) in [
            ("background", brain.background(&p)?),
            ("depth", brain.depth(&p)?),
        ] {
            assert!(map.v.iter().all(|v| (0.0..=1.).contains(&v[0])));
            assert!(map.sample(0.44, 0.25)[0] > map.sample(0.65, 0.05)[0]);
            let grey: Vec<_> = map.v.iter().map(|v| (v[0] * 255.).round() as u8).collect();
            image::save_buffer(
                out.join(format!("{name}.png")),
                &grey,
                map.w as u32,
                map.h as u32,
                image::ColorType::L8,
            )?;
        }
        brain.rest();
        assert!(brain.sessions.is_empty());
        Ok(())
    }
}
