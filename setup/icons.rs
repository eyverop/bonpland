//! Coloured icons for Settings and desktop search. Keep the user's own launchers.
use crate::Result;
use gdk_pixbuf::{prelude::*, PixbufLoader};
use std::{
    collections::{HashMap, HashSet},
    fs,
    path::{Path, PathBuf},
    process::Command,
    time::SystemTime,
};

const MARK: &str = "X-Bonpland-Icon=true";

fn draw(dir: &Path, name: &str, [top, bottom, glyph]: &[String; 3]) -> Result<()> {
    let svg = include_str!("icon.svg")
        .trim_end()
        .replace("@top@", top)
        .replace("@bottom@", bottom)
        .replace("@glyph@", glyph);
    let loader = PixbufLoader::with_type("svg")?;
    loader.write(svg.as_bytes())?;
    loader.close()?;
    let icon = loader.pixbuf().ok_or("Cannot draw icon")?;
    for suffix in ["-symbolic", ""] {
        icon.savev(
            dir.join(format!("bonpland-settings-{name}{suffix}.png")),
            "png",
            &[],
        )?;
    }
    Ok(())
}
fn files(dir: &Path) -> impl Iterator<Item = PathBuf> {
    fs::read_dir(dir)
        .into_iter()
        .flatten()
        .flatten()
        .map(|e| e.path())
}
fn panel(path: &Path) -> Option<&str> {
    path.file_name()?
        .to_str()?
        .strip_prefix("gnome-")?
        .strip_suffix("-panel.desktop")
}
fn ours(path: &Path) -> Result<bool> {
    Ok(fs::read_to_string(path)?.lines().any(|line| line == MARK))
}
pub fn run(remove: bool) -> Result<()> {
    let data = glib::user_data_dir();
    let theme = data.join("icons/hicolor");
    let icons = theme.join("128x128/apps");
    let launchers = data.join("applications");
    if remove {
        for path in files(&launchers) {
            if panel(&path).is_some() && ours(&path)? {
                fs::remove_file(path)?;
            }
        }
        for path in files(&icons) {
            if path
                .file_name()
                .and_then(|p| p.to_str())
                .is_some_and(|f| f.starts_with("bonpland-settings-") && f.ends_with(".png"))
            {
                fs::remove_file(path)?;
            }
        }
    } else {
        fs::create_dir_all(&icons)?;
        fs::create_dir_all(&launchers)?;
        let art: HashMap<String, [String; 3]> = serde_json::from_str(include_str!("icons.json"))?;
        let mut done = HashSet::new();
        let mut dirs = glib::system_data_dirs();
        dirs.push("/usr/share".into());
        for dir in dirs {
            for source in files(&dir.join("applications")) {
                let Some(name) = panel(&source) else { continue };
                let Some(icon) = art.get(name) else { continue };
                let target = launchers.join(format!("gnome-{name}-panel.desktop"));
                if done.contains(name) || (target.exists() && !ours(&target)?) {
                    continue;
                }
                draw(&icons, name, icon)?;
                let mut text = fs::read_to_string(&source)?.replace("\r\n", "\n");
                if let Some(start) = text.find("\nIcon=") {
                    let start = start + 1;
                    let end = text[start..].find('\n').map_or(text.len(), |n| start + n);
                    text.replace_range(
                        start..end,
                        &format!("Icon=bonpland-settings-{name}\n{MARK}"),
                    );
                }
                fs::write(target, text)?;
                done.insert(name.to_string());
            }
        }
        println!("{} icons for GNOME Settings", done.len());
    }
    if theme.join("icon-theme.cache").exists() {
        let _ = Command::new("gtk-update-icon-cache")
            .args(["-q", "-f", "-t"])
            .arg(theme)
            .output();
    } else if theme.is_dir() {
        fs::File::open(theme)?.set_modified(SystemTime::now())?;
    }
    Ok(())
}
