use super::{
    array, flag, s,
    store::{now, Store},
    Result, V,
};
use gtk::gdk_pixbuf::Pixbuf;
use serde_json::json;
use std::{
    fs::{self, File, OpenOptions},
    io::{self, Write},
    os::unix::fs::{MetadataExt, OpenOptionsExt},
    path::{Path, PathBuf},
};

const READ: &str = "This file cannot be read.";
const WRITE: &str = "This file cannot be written.";
const MISSING: &str = "This attachment is missing.";
fn stamp(path: &Path) -> io::Result<i64> {
    let m = path.metadata()?;
    Ok(m.mtime() * 1_000_000_000 + m.mtime_nsec())
}
fn decode(bytes: &[u8]) -> Result<(String, &'static str)> {
    let (text, encoding) = if bytes.starts_with(b"\xff\xfe") || bytes.starts_with(b"\xfe\xff") {
        let to_unit = if bytes[0] == 0xff {
            u16::from_le_bytes
        } else {
            u16::from_be_bytes
        };
        let (pairs, remainder) = bytes[2..].as_chunks::<2>();
        let data = pairs.iter().copied().map(to_unit).collect::<Vec<_>>();
        (
            remainder
                .is_empty()
                .then(|| String::from_utf16(&data).ok())
                .flatten(),
            "utf-16",
        )
    } else if let Some(data) = bytes.strip_prefix(b"\xef\xbb\xbf") {
        (
            std::str::from_utf8(data).ok().map(str::to_owned),
            "utf-8-sig",
        )
    } else {
        if bytes[..bytes.len().min(8192)].contains(&0) {
            return Err("This is not a text file.".into());
        }
        (std::str::from_utf8(bytes).ok().map(str::to_owned), "utf-8")
    };
    Ok(if let Some(t) = text {
        (t, encoding)
    } else {
        (bytes.iter().copied().map(char::from).collect(), "latin-1")
    })
}
fn encode(text: String, encoding: &str) -> (Vec<u8>, &str) {
    match encoding {
        "utf-8-sig" => (
            [b"\xef\xbb\xbf".as_slice(), text.as_bytes()].concat(),
            encoding,
        ),
        "utf-16" => (
            std::iter::once(0xfeff)
                .chain(text.encode_utf16())
                .flat_map(u16::to_le_bytes)
                .collect(),
            encoding,
        ),
        "latin-1" if text.chars().all(|c| u32::from(c) <= 255) => {
            (text.chars().map(|c| c as u8).collect(), encoding)
        }
        _ => (text.into_bytes(), "utf-8"),
    }
}
struct Document {
    text: String,
    encoding: &'static str,
    eol: &'static str,
    mtime: i64,
}
fn read(path: &Path) -> Result<Document> {
    let meta = path.metadata().map_err(|_| READ)?;
    if !meta.is_file() {
        return Err(READ.into());
    }
    if meta.len() > 50_000_000 {
        return Err("This file is too big to edit here.".into());
    }
    let data = fs::read(path).map_err(|_| READ)?;
    let after = path.metadata().map_err(|_| READ)?;
    if (meta.dev(), meta.ino(), meta.mtime(), meta.mtime_nsec())
        != (after.dev(), after.ino(), after.mtime(), after.mtime_nsec())
    {
        return Err(READ.into());
    }
    let mtime = meta.mtime() * 1_000_000_000 + meta.mtime_nsec();
    let (text, encoding) = decode(&data)?;
    let eol = if text.matches("\r\n").count() * 2 > text.matches('\n').count() {
        "\r\n"
    } else {
        "\n"
    };
    Ok(Document {
        text: text.replace("\r\n", "\n").replace('\r', "\n"),
        encoding,
        eol,
        mtime,
    })
}
fn replace(target: &Path, data: &[u8]) -> io::Result<i64> {
    let tmp = target.with_file_name(format!(".notes-{}", glib::uuid_string_random()));
    let mode = if target.exists() { 0o600 } else { 0o666 };
    // Never truncate the original when staging fails (including ENOSPC).
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(mode)
        .open(&tmp)?;
    let result = (|| {
        file.write_all(data)?;
        if target.exists() {
            file.set_permissions(target.metadata()?.permissions())?;
        }
        file.sync_all()?;
        let mtime = stamp(&tmp)?;
        fs::rename(&tmp, target)?;
        Ok(mtime)
    })();
    if result.is_err() {
        let _ = fs::remove_file(tmp);
    }
    result
}

fn thumbnail(path: &Path, target: &Path) -> Result<()> {
    let (_, w, h) = Pixbuf::file_info(path).ok_or(MISSING)?;
    if w.max(h) <= 520 {
        return Err(MISSING.into());
    }
    let pix = Pixbuf::from_file_at_scale(path, 520, 520, true)?;
    let tmp = target.with_file_name(".partial");
    pix.apply_embedded_orientation()
        .unwrap_or(pix)
        .savev(&tmp, "png", &[])?;
    fs::rename(tmp, target)?;
    Ok(())
}
fn mime(name: &str) -> String {
    let (kind, _) = gtk::gio::content_type_guess(Some(Path::new(name)), None);
    gtk::gio::content_type_get_mime_type(&kind)
        .map(|s| s.to_string())
        .unwrap_or_else(|| "application/octet-stream".into())
}
pub fn free(folder: &Path, name: &str) -> Result<PathBuf> {
    fs::create_dir_all(folder)?;
    let clean: String = name
        .chars()
        .map(|c| {
            if c < ' '
                || "/\\:*?\"<>|".contains(c)
                || matches!(c,'\u{202a}'..='\u{202e}'|'\u{2066}'..='\u{2069}')
            {
                '_'
            } else {
                c
            }
        })
        .collect();
    let clean = clean
        .trim_matches([' ', '.'])
        .chars()
        .take(120)
        .collect::<String>();
    let base = if clean.is_empty() { "Note" } else { &clean };
    let stem = Path::new(base)
        .file_stem()
        .and_then(|s| s.to_str())
        .unwrap_or(base);
    let mut target = folder.join(base);
    let mut n = 2;
    while target.exists() {
        target = folder.join(format!("{stem} {n}{}", &base[stem.len()..]));
        n += 1;
    }
    Ok(target)
}
impl Store {
    pub fn file(&self, id: &str) -> Result<(V, PathBuf)> {
        let info = self.row("SELECT * FROM files WHERE id=?", &[json!(id)])?;
        if info.is_null() || id.is_empty() || id.contains('/') {
            return Err(MISSING.into());
        }
        for entry in fs::read_dir(&self.files)? {
            let entry = entry?;
            let filename = entry.file_name();
            let name = filename.to_string_lossy();
            if name.split('.').next() == Some(id)
                && !name.ends_with(".thumb")
                && entry.file_type()?.is_file()
            {
                return Ok((info, entry.path()));
            }
        }
        Err(MISSING.into())
    }
    pub fn picture(&self, id: &str, small: bool) -> Result<(String, PathBuf)> {
        let (row, path) = self.file(id)?;
        let mime = s(&row["mime"]);
        if !mime.starts_with("image/") {
            return Err(MISSING.into());
        }
        let thumb = self.files.join(format!("{id}.thumb"));
        if small && mime != "image/svg+xml" && (thumb.is_file() || thumbnail(&path, &thumb).is_ok())
        {
            return Ok(("image/png".into(), thumb));
        }
        Ok((mime.into(), path))
    }
    fn attach(&self, a: &V) -> Result<V> {
        let name = s(&a["name"])
            .rsplit('/')
            .next()
            .filter(|s| !s.is_empty())
            .unwrap_or("file");
        let mime = a["mime"]
            .as_str()
            .filter(|s| !s.is_empty())
            .map(str::to_owned)
            .unwrap_or_else(|| mime(name));
        let id = glib::uuid_string_random().to_string();
        let ext = name.rsplit_once('.').map(|(_, ext)| ext).filter(|ext| {
            (1..=10).contains(&ext.chars().count())
                && ext.chars().all(|c| c.is_alphanumeric() || c == '_')
        });
        let target = self.files.join(format!(
            "{id}{}",
            ext.map(|s| format!(".{s}")).unwrap_or_default()
        ));
        let mut file = File::create_new(&target)?;
        let result = (|| {
            if let Some(path) = a["path"].as_str().filter(|s| !s.is_empty()) {
                io::copy(&mut File::open(path)?, &mut file)?;
            } else {
                file.write_all(&glib::base64_decode(s(&a["data"])))?;
            }
            file.sync_all()?;
            let size = file.metadata()?.len();
            self.db.execute(
                "INSERT INTO files VALUES (?,?,?,?,?)",
                rusqlite::params![id, name, mime, size, now()],
            )?;
            Ok(json!({"id":id,"name":name,"mime":mime,"size":size}))
        })();
        if result.is_err() {
            let _ = fs::remove_file(target);
        }
        result
    }
    fn draft(&self, tab: &str, path: &Path, encoding: &str, eol: &str, mtime: i64) -> Result<()> {
        self.db.execute(
            "INSERT OR REPLACE INTO drafts VALUES (?,?,NULL,?,?,?)",
            rusqlite::params![tab, path.to_str().ok_or(READ)?, encoding, eol, mtime],
        )?;
        Ok(())
    }
    fn load(&self, tab: &str, reload: bool) -> Result<V> {
        let row = self.row("SELECT * FROM drafts WHERE tab=?", &[json!(tab)])?;
        if row.is_null() {
            return Err(READ.into());
        }
        let path = Path::new(s(&row["path"]));
        let dirty = !reload && !row["text"].is_null();
        let mut result = json!({"path":path,"name":path.file_name().and_then(|s|s.to_str()),"encoding":row["encoding"],"eol":row["eol"],"text":row["text"],"dirty":dirty,"conflict":null,"base":null});
        match read(path) {
            Ok(doc) => {
                if !dirty {
                    if reload
                        || row["mtime"] != doc.mtime
                        || row["encoding"] != doc.encoding
                        || row["eol"] != doc.eol
                    {
                        self.draft(tab, path, doc.encoding, doc.eol, doc.mtime)?;
                    }
                    result["text"] = json!(doc.text);
                    result["encoding"] = json!(doc.encoding);
                    result["eol"] = json!(doc.eol);
                } else if row["mtime"] != doc.mtime {
                    result["conflict"] = json!("changed");
                }
                result["base"] = V::String(doc.text);
            }
            Err(_) if dirty => result["conflict"] = json!("missing"),
            Err(err) => return Err(err),
        }
        Ok(result)
    }
    fn save(&self, tab: &str, a: &V) -> Result<V> {
        let row = self.row("SELECT * FROM drafts WHERE tab=?", &[json!(tab)])?;
        if row.is_null() {
            return Err(READ.into());
        }
        let other = a["path"].as_str().filter(|p| !p.is_empty());
        let path = Path::new(other.unwrap_or_else(|| s(&row["path"])));
        let target = path
            .canonicalize()
            .or_else(|_| std::path::absolute(path))
            .map_err(|_| WRITE)?;
        if !flag(&a["force"]) && (other.is_none() || target == Path::new(s(&row["path"]))) {
            match stamp(&target) {
                Ok(mtime) if row["mtime"] == mtime => {}
                Ok(_) => return Ok(json!({"conflict":"changed"})),
                Err(e) if e.kind() == io::ErrorKind::NotFound => {
                    return Ok(json!({"conflict":"missing"}))
                }
                Err(_) => return Err(WRITE.into()),
            }
        }
        let eol = s(&row["eol"]);
        let (data, encoding) = encode(s(&a["text"]).replace('\n', eol), s(&row["encoding"]));
        let mtime = replace(&target, &data).map_err(|_| WRITE)?;
        self.draft(tab, &target, encoding, eol, mtime)?;
        self.load(tab, false)
    }
    pub fn documents(&self, name: &str, a: &V) -> Result<V> {
        let tab = s(&a["tab"]);
        match name {
            "attach" => self.attach(a),
            "save_attachment" => {
                let (info, path) = self.file(s(&a["identifier"]))?;
                let target = free(&self.downloads, s(&info["name"]))?;
                fs::copy(path, &target)?;
                Ok(json!(target.file_name().and_then(|s| s.to_str())))
            }
            "read_text" => {
                let path = Path::new(s(&a["path"]));
                Ok(json!({"name":path.file_stem().and_then(|s|s.to_str()),"text":read(path)?.text}))
            }
            "file_open" => {
                let path = Path::new(s(&a["path"])).canonicalize().map_err(|_| READ)?;
                let doc = read(&path)?;
                self.draft(tab, &path, doc.encoding, doc.eol, doc.mtime)?;
                // The UI loads the contents when it mounts the tab. Avoid sending
                // two full copies through the bridge just to get the tab title.
                if flag(&a["metadataOnly"]) {
                    return Ok(
                        json!({"path":path,"name":path.file_name().and_then(|s|s.to_str())}),
                    );
                }
                Ok(
                    json!({"path":path,"name":path.file_name().and_then(|s|s.to_str()),"text":doc.text,"base":doc.text,"dirty":false,"encoding":doc.encoding,"eol":doc.eol,"conflict":null}),
                )
            }
            "file_load" => self.load(tab, false),
            "file_reload" => self.load(tab, true),
            "file_draft" => {
                self.exec(
                    "UPDATE drafts SET text=? WHERE tab=?",
                    &[a["text"].clone(), json!(tab)],
                )?;
                Ok(V::Null)
            }
            "file_save" => self.save(tab, a),
            "file_close" => {
                let keep = array(&a["keep"]);
                let marks = vec!["?"; keep.len()].join(",");
                self.exec(
                    &format!("DELETE FROM drafts WHERE tab NOT IN ({marks})"),
                    keep,
                )?;
                Ok(V::Null)
            }
            _ => Err(format!("Unknown operation {name}").into()),
        }
    }
}
