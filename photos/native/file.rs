//! Reading and writing. What the camera wrote about the picture stays in it, a file is never left half
//! written, and the picture as it was before the first save is kept.
use super::{picture::Picture, Result};
use image::{
    codecs::{bmp, jpeg, png, tiff, webp},
    ExtendedColorType, ImageDecoder, ImageEncoder, ImageFormat, ImageReader,
};
use sha2::{Digest, Sha256};
use std::{
    fs,
    io::{Cursor, Write},
    path::{Path, PathBuf},
};

pub struct Loaded {
    pub picture: Picture,
    pub format: ImageFormat,
    icc: Option<Vec<u8>>,
    exif: Option<Vec<u8>>,
    /// Pieces of the same kind of file that are copied as they are.
    extras: Vec<u8>,
}

pub fn hash(data: &[u8]) -> String {
    Sha256::digest(data)
        .iter()
        .map(|b| format!("{b:02x}"))
        .collect()
}

pub fn load(data: &[u8]) -> Result<Loaded> {
    let reader = ImageReader::new(Cursor::new(data)).with_guessed_format()?;
    let format = reader
        .format()
        .ok_or("This kind of picture cannot be edited.")?;
    let mut decoder = reader.into_decoder()?;
    let icc = decoder.icc_profile()?;
    let exif = decoder.exif_metadata()?;
    let orientation = decoder.orientation()?;
    let mut image = image::DynamicImage::from_decoder(decoder)?;
    image.apply_orientation(orientation);
    // shortcut: 16 bits per colour become 8, when somebody edits scans or raw exports
    let image = image.into_rgba8();
    let picture = Picture {
        w: image.width() as usize,
        h: image.height() as usize,
        px: image.pixels().map(|p| p.0).collect(),
    };
    Ok(Loaded {
        picture,
        format,
        // The pixels are RGB now: a profile of greys or inks would be wrong.
        icc: icc.filter(|p| p.get(16..20) == Some(b"RGB ")),
        exif,
        extras: match format {
            ImageFormat::Jpeg => jpeg_extras(data),
            ImageFormat::Png => png_extras(data),
            _ => vec![],
        },
    })
}

/// None of the others can be written back without losing something.
pub fn writable(format: ImageFormat) -> bool {
    use ImageFormat::*;
    matches!(format, Jpeg | Png | Bmp | Tiff | WebP)
}

pub fn format_of(path: &Path) -> Option<ImageFormat> {
    ImageFormat::from_path(path).ok().filter(|f| writable(*f))
}

fn put(
    mut encoder: impl ImageEncoder,
    (pixels, w, h, color): (&[u8], u32, u32, ExtendedColorType),
    from: &Loaded,
) -> Result<()> {
    // A format without a place for them says so, and the picture is written without.
    if let Some(icc) = &from.icc {
        let _ = encoder.set_icc_profile(icc.clone());
    }
    if let Some(mut exif) = from.exif.clone() {
        refresh(&mut exif, w, h);
        let _ = encoder.set_exif_metadata(exif);
    }
    Ok(encoder.write_image(pixels, w, h, color)?)
}

pub fn encode(picture: &Picture, format: ImageFormat, from: &Loaded) -> Result<Vec<u8>> {
    let clear = picture.clear();
    if clear && matches!(format, ImageFormat::Jpeg | ImageFormat::Bmp) {
        return Err("needs-png".into());
    }
    let (pixels, color): (Vec<u8>, _) = if clear {
        (picture.bytes().to_vec(), ExtendedColorType::Rgba8)
    } else {
        let rgb = picture.px.iter().flat_map(|p| [p[0], p[1], p[2]]);
        (rgb.collect(), ExtendedColorType::Rgb8)
    };
    let what = (&pixels[..], picture.w as u32, picture.h as u32, color);
    let mut out = Cursor::new(vec![]);
    match format {
        ImageFormat::Jpeg => put(
            jpeg::JpegEncoder::new_with_quality(&mut out, 95),
            what,
            from,
        )?,
        ImageFormat::Png => put(png::PngEncoder::new(&mut out), what, from)?,
        ImageFormat::Bmp => put(bmp::BmpEncoder::new(&mut out), what, from)?,
        ImageFormat::Tiff => put(tiff::TiffEncoder::new(&mut out), what, from)?,
        ImageFormat::WebP => put(webp::WebPEncoder::new_lossless(&mut out), what, from)?,
        _ => return Err("This kind of picture cannot be written.".into()),
    }
    let mut out = out.into_inner();
    if format == from.format && !from.extras.is_empty() {
        let at = match format {
            // After the start and, if there is one, the JFIF header, which has to be first.
            ImageFormat::Jpeg if out[2..4] == [0xff, 0xe0] => {
                4 + u16::from_be_bytes([out[4], out[5]]) as usize
            }
            ImageFormat::Jpeg => 2,
            _ => 33, // after the header
        };
        out.splice(at..at, from.extras.iter().copied());
    }
    Ok(out)
}

/// XMP, IPTC and comments.
fn jpeg_extras(data: &[u8]) -> Vec<u8> {
    let (mut at, mut kept) = (2, vec![]);
    while let Some(&[0xff, kind, a, b]) = data.get(at..at + 4) {
        let end = at + 2 + u16::from_be_bytes([a, b]) as usize;
        let Some(piece) = data.get(at..end) else {
            break;
        };
        if kind == 0xda || piece.len() < 4 {
            break;
        }
        let xmp = kind == 0xe1 && piece[4..].starts_with(b"http://ns.adobe.com/x");
        if xmp || kind == 0xed || kind == 0xfe {
            kept.extend_from_slice(piece);
        }
        at = end;
    }
    kept
}

fn png_extras(data: &[u8]) -> Vec<u8> {
    let (mut at, mut kept) = (8, vec![]);
    while let Some(head) = data.get(at..at + 8) {
        let end = at + 12 + u32::from_be_bytes([head[0], head[1], head[2], head[3]]) as usize;
        let Some(piece) = data.get(at..end) else {
            break;
        };
        if matches!(
            &head[4..],
            b"tEXt" | b"zTXt" | b"iTXt" | b"pHYs" | b"gAMA" | b"cHRM" | b"sRGB" | b"cICP"
        ) {
            kept.extend_from_slice(piece);
        }
        at = end;
    }
    kept
}

/// The numbers of an EXIF block, in its own order of bytes.
struct Exif<'a>(&'a mut [u8], bool);

impl Exif<'_> {
    fn short(&self, at: usize) -> Option<u16> {
        let b = [*self.0.get(at)?, *self.0.get(at.checked_add(1)?)?];
        Some(if self.1 {
            u16::from_le_bytes(b)
        } else {
            u16::from_be_bytes(b)
        })
    }
    fn long(&self, at: usize) -> Option<u32> {
        let (a, b) = (
            self.short(at)? as u32,
            self.short(at.checked_add(2)?)? as u32,
        );
        Some(if self.1 { a | b << 16 } else { a << 16 | b })
    }
    /// The tags of a list and where each one is.
    fn list(&self, at: usize) -> Vec<(u16, usize)> {
        (0..self.short(at).unwrap_or(0) as usize)
            .map(|n| at + 2 + n * 12)
            .map_while(|entry| Some((self.short(entry)?, entry)))
            .collect()
    }
    fn get(&self, entry: usize) -> Option<usize> {
        if self.short(entry + 2)? == 3 {
            self.short(entry + 8).map(usize::from)
        } else {
            self.long(entry + 8).map(|v| v as usize)
        }
    }
    fn set(&mut self, entry: usize, value: u32) {
        let bytes = match (self.short(entry + 2) == Some(3), self.1) {
            (true, true) => (value as u16).to_le_bytes().to_vec(),
            (true, false) => (value as u16).to_be_bytes().to_vec(),
            (false, true) => value.to_le_bytes().to_vec(),
            (false, false) => value.to_be_bytes().to_vec(),
        };
        if let Some(place) = self.0.get_mut(entry + 8..entry + 8 + bytes.len()) {
            place.copy_from_slice(&bytes);
        }
    }
    fn wipe(&mut self, at: usize, size: usize) {
        if let Some(bytes) = self.0.get_mut(at..at.saturating_add(size)) {
            bytes.fill(0);
        }
    }
}

/// The picture is upright now and has another size, and the small copy inside would still show what was
/// removed from it. shortcut: not the previews that some cameras hide in their own notes.
fn refresh(exif: &mut [u8], w: u32, h: u32) {
    let little = exif.starts_with(b"II");
    let mut exif = Exif(exif, little);
    let Some(first) = exif.long(4).map(|v| v as usize) else {
        return;
    };
    let list = exif.list(first);
    for &(tag, entry) in &list {
        if tag == 0x0112 {
            exif.set(entry, 1);
        } else if tag == 0x8769 {
            for (tag, entry) in exif.list(exif.get(entry).unwrap_or(usize::MAX / 2)) {
                match tag {
                    0xa002 => exif.set(entry, w),
                    0xa003 => exif.set(entry, h),
                    _ => {}
                }
            }
        }
    }
    let next = first + 2 + list.len() * 12;
    let Some(small) = exif.long(next).filter(|v| *v > 0) else {
        return;
    };
    let list = exif.list(small as usize);
    let find = |exif: &Exif, tag: u16| {
        let entry = list.iter().find(|e| e.0 == tag)?.1;
        exif.get(entry)
    };
    for (place, size) in [(0x0201, 0x0202), (0x0111, 0x0117)] {
        if let (Some(at), Some(size)) = (find(&exif, place), find(&exif, size)) {
            exif.wipe(at, size);
        }
    }
    exif.wipe(next, 4);
}

/// Whole or not at all: a full disk or a power cut leaves the old file.
pub fn write(path: &Path, data: &[u8]) -> Result<()> {
    let path = fs::canonicalize(path).unwrap_or_else(|_| path.to_owned()); // through links, not over them
    let folder = path.parent().ok_or("There is no folder for this file.")?;
    let name = path.file_name().unwrap_or_default().to_string_lossy();
    let new = folder.join(format!(".{name}.{}.new", std::process::id()));
    let done = (|| -> Result<()> {
        let mut file = fs::File::create(&new)?;
        file.write_all(data)?;
        if let Ok(old) = fs::metadata(&path) {
            fs::set_permissions(&new, old.permissions())?;
        }
        file.sync_all()?;
        drop(file);
        Ok(fs::rename(&new, &path)?)
    })();
    if done.is_err() {
        let _ = fs::remove_file(&new);
    }
    done
}

/// Pictures as they were before the first save, under the hash of what was written over them. They are
/// found again although the file is renamed or moved.
pub struct Originals(pub PathBuf);

impl Originals {
    pub fn of(&self, hash: &str) -> Option<Vec<u8>> {
        fs::read(self.0.join(hash)).ok()
    }
    pub fn has(&self, hash: &str) -> bool {
        self.0.join(hash).is_file()
    }
    /// `old` is about to become `new`.
    pub fn keep(&self, old: &[u8], new: &[u8]) -> Result<()> {
        fs::create_dir_all(&self.0)?;
        let (from, to) = (hash(old), hash(new));
        if from == to || self.has(&to) {
            return Ok(());
        }
        // Going back to the original leaves nothing to go back to.
        if self.of(&from).is_some_and(|first| hash(&first) == to) {
            return Ok(());
        }
        let place = self.0.join(&to);
        if fs::hard_link(self.0.join(&from), &place).is_ok() {
            return Ok(());
        }
        write(&place, self.of(&from).as_deref().unwrap_or(old))
    }
}

/// Names of files are bytes, and not all of them are text. The page only gives back what it got.
pub fn path_to(path: &Path) -> serde_json::Value {
    path.to_str().map_or_else(
        || path.as_os_str().as_encoded_bytes().into(),
        serde_json::Value::from,
    )
}
pub fn path_from(value: &serde_json::Value) -> std::path::PathBuf {
    #[cfg(unix)]
    if let Some(bytes) = value.as_array() {
        use std::os::unix::ffi::OsStringExt;
        let bytes = bytes.iter().map(|b| b.as_u64().unwrap_or(0) as u8);
        return std::ffi::OsString::from_vec(bytes.collect()).into();
    }
    value.as_str().unwrap_or_default().into()
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Little-endian EXIF: turned, 640x480, with a camera and a small copy.
    fn exif() -> Vec<u8> {
        let mut d = b"II*\0\x08\0\0\0".to_vec();
        let entry = |d: &mut Vec<u8>, tag: u16, kind: u16, n: u32, v: u32| {
            d.extend(tag.to_le_bytes());
            d.extend(kind.to_le_bytes());
            d.extend(n.to_le_bytes());
            d.extend(v.to_le_bytes());
        };
        d.extend(3u16.to_le_bytes());
        entry(&mut d, 0x010f, 2, 9, 110); // make
        entry(&mut d, 0x0112, 3, 1, 6);
        entry(&mut d, 0x8769, 4, 1, 50);
        d.extend(80u32.to_le_bytes());
        assert_eq!(d.len(), 50);
        d.extend(2u16.to_le_bytes());
        entry(&mut d, 0xa002, 4, 1, 640);
        entry(&mut d, 0xa003, 3, 1, 480);
        d.extend([0; 4]);
        assert_eq!(d.len(), 80);
        d.extend(2u16.to_le_bytes());
        entry(&mut d, 0x0201, 4, 1, 119);
        entry(&mut d, 0x0202, 4, 1, 6);
        d.extend([0; 4]);
        assert_eq!(d.len(), 110);
        d.extend(b"Bonpland\0SECRET");
        d
    }

    fn gradient(w: usize, h: usize) -> Picture {
        let mut p = Picture::new(w, h);
        for (n, px) in p.px.iter_mut().enumerate() {
            *px = [(n % w * 255 / w) as u8, (n / w * 255 / h) as u8, 90, 255];
        }
        p
    }
    fn plain(picture: &Picture, format: ImageFormat) -> Loaded {
        Loaded {
            picture: picture.clone(),
            format,
            icc: None,
            exif: None,
            extras: vec![],
        }
    }

    #[test]
    fn a_photograph_keeps_what_the_camera_wrote() {
        let picture = gradient(64, 48);
        let mut data = encode(
            &picture,
            ImageFormat::Jpeg,
            &plain(&picture, ImageFormat::Jpeg),
        )
        .unwrap();
        let xmp = b"http://ns.adobe.com/xap/1.0/\0<x:xmpmeta/>";
        let segment = |kind: u8, body: &[u8]| {
            let mut s = vec![0xff, kind];
            s.extend((body.len() as u16 + 2).to_be_bytes());
            s.extend(body);
            s
        };
        let mut extra = segment(0xe1, &[b"Exif\0\0", &exif()[..]].concat());
        extra.extend(segment(0xe1, xmp));
        extra.extend(segment(0xfe, b"a comment"));
        data.splice(2..2, extra);

        let loaded = load(&data).unwrap();
        assert_eq!(
            (loaded.picture.w, loaded.picture.h),
            (48, 64),
            "it is upright"
        );
        let out = encode(&loaded.picture, ImageFormat::Jpeg, &loaded).unwrap();
        let has = |what: &[u8]| out.windows(what.len()).any(|w| w == what);
        assert!(has(b"Bonpland") && has(xmp) && has(b"a comment"));
        assert!(!has(b"SECRET"), "the small copy is gone");
        let again = load(&out).unwrap();
        assert_eq!(
            (again.picture.w, again.picture.h),
            (48, 64),
            "and it does not turn twice"
        );
        assert!(loaded
            .picture
            .px
            .iter()
            .zip(&again.picture.px)
            .all(|(a, b)| (0..3).all(|k| a[k].abs_diff(b[k]) < 12)));
    }

    #[test]
    fn every_format_that_can_be_written_reads_the_same() {
        let picture = gradient(31, 17);
        for format in [
            ImageFormat::Png,
            ImageFormat::Bmp,
            ImageFormat::Tiff,
            ImageFormat::WebP,
        ] {
            let loaded =
                load(&encode(&picture, format, &plain(&picture, format)).unwrap()).unwrap();
            assert_eq!(loaded.format, format);
            assert!(loaded.picture == picture, "{format:?}");
        }
        let mut hole = picture.clone();
        hole.px[3] = [0; 4];
        let from = plain(&picture, ImageFormat::Jpeg);
        let error = encode(&hole, ImageFormat::Jpeg, &from).unwrap_err();
        assert_eq!(error.to_string(), "needs-png");
        let png = load(&encode(&hole, ImageFormat::Png, &from).unwrap()).unwrap();
        assert!(png.picture == hole);
    }

    #[test]
    fn a_png_keeps_its_texts() {
        let picture = gradient(9, 9);
        let mut from = plain(&picture, ImageFormat::Png);
        let mut data = encode(&picture, ImageFormat::Png, &from).unwrap();
        let chunk = b"\0\0\0\x0btEXtTitle\0hello\0\0\0\0";
        data.splice(33..33, chunk.iter().copied());
        from.extras = png_extras(&data);
        assert_eq!(from.extras, chunk);
        let out = encode(&picture, ImageFormat::Png, &from).unwrap();
        assert_eq!(&out[33..33 + chunk.len()], chunk);
    }

    #[test]
    fn nonsense_does_not_break_it() {
        let whole = exif();
        for end in 0..whole.len() {
            refresh(&mut whole[..end].to_vec(), 1, 1);
        }
        for at in 0..whole.len() {
            let mut bad = whole.clone();
            bad[at] = 0xff;
            refresh(&mut bad, 1, 1);
        }
        assert!(load(b"not a picture").is_err());
        jpeg_extras(b"\xff\xd8\xff\xe1\0\0\xff\xe1");
        png_extras(b"\x89PNG\r\n\x1a\n\xff\xff\xff\xfftEXt");
    }

    #[test]
    fn the_original_is_found_after_two_saves() {
        let dir = std::env::temp_dir().join(format!("bonpland-photos-{}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        let store = Originals(dir.join("originals"));
        let path = dir.join("a.png");
        fs::create_dir_all(&dir).unwrap();
        fs::write(&path, "one").unwrap();
        store.keep(b"one", b"two").unwrap();
        write(&path, b"two").unwrap();
        store.keep(b"two", b"three").unwrap();
        write(&path, b"three").unwrap();
        assert_eq!(fs::read(&path).unwrap(), b"three");
        assert_eq!(store.of(&hash(b"three")).unwrap(), b"one");
        assert_eq!(store.of(&hash(b"two")).unwrap(), b"one");
        assert_eq!(
            fs::read_dir(&dir).unwrap().count(),
            2,
            "nothing is left behind"
        );
        assert!(write(&dir.join("none/a.png"), b"x").is_err());
        fs::remove_dir_all(&dir).unwrap();
    }
}
