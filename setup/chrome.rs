//! Chrome obtains its toolbar colours from GTK. Only edit Bonpland's own themes.
use crate::{json, Result};
use gio::{prelude::*, AppInfo, DesktopAppInfo};
use serde_json::Value;
use std::{collections::HashSet, fs, path::Path};

const TYPES: [&str; 4] = [
    "x-scheme-handler/http",
    "x-scheme-handler/https",
    "text/html",
    "application/xhtml+xml",
];
const CHROME: &str = "google-chrome.desktop";

fn current(mime: &str) -> Option<String> {
    AppInfo::default_for_type(mime, false)?.id().map(Into::into)
}
fn defaults(mode: &str, state: &Path) -> Result<()> {
    if mode == "remember" {
        if !state.exists() {
            let mut previous = Value::Object(Default::default());
            for mime in TYPES {
                previous[mime] = current(mime).into();
            }
            serde_json::to_writer(fs::File::create_new(state)?, &previous)?;
        }
        return Ok(());
    }
    if mode == "update" || !state.exists() {
        return Ok(());
    }
    let previous = json(state)?;
    for mime in TYPES {
        let app = current(mime);
        let target = if mode == "restore" {
            if app.as_deref() != Some(CHROME) {
                continue;
            }
            let Some(target) = previous[mime].as_str() else {
                continue;
            };
            target
        } else {
            CHROME
        };
        if app.as_deref() == Some(target) {
            continue;
        }
        if let Some(info) = DesktopAppInfo::new(target) {
            info.set_as_default_for_type(mime)?;
        } else if mode == "install" {
            return Err(format!("Missing Chrome desktop launcher: {target}").into());
        } else {
            eprintln!("Previous handler for {mime} is no longer installed: {target}")
        }
    }
    if mode == "restore" {
        fs::remove_file(state)?;
    }
    Ok(())
}

fn style(home: &Path, remove: bool) -> Result<usize> {
    let bases = [".themes", ".local/share/themes", ".config/gtk-4.0"].map(|dir| home.join(dir));
    let mut done = HashSet::new();
    for (variant, palette) in [
        ("Light", include_str!("Light.css")),
        ("Dark", include_str!("Dark.css")),
    ] {
        let mut files = vec![bases[2].join(format!("gtk-{variant}.css"))];
        for base in &bases[..2] {
            for suffix in ["", "-solid"] {
                let dir = base.join(format!("MacTahoe-{variant}{suffix}/gtk-3.0"));
                files.push(dir.join("gtk.css"));
                if variant == "Dark" {
                    files.push(dir.join("gtk-dark.css"));
                }
            }
        }
        for path in files {
            if !path.is_file() {
                continue;
            }
            let real = path.canonicalize()?;
            if !bases.iter().any(|base| real.starts_with(base)) || !done.insert(real.clone()) {
                continue;
            }
            let old = fs::read_to_string(&real)?;
            let mut new = old.clone();
            const END: &str = "/* end bonpland: Golden Gate */\n";
            while let Some(start) = new.find("\n/* bonpland: Golden Gate for Chromium */") {
                let Some(end) = new[start..].find(END) else {
                    break;
                };
                new.replace_range(start..start + end + END.len(), "");
            }
            if !remove {
                new.push_str(palette);
            }
            if new != old {
                fs::write(real, new)?;
            }
        }
    }
    Ok(done.len())
}
pub fn run(mode: &str) -> Result<()> {
    let home = glib::home_dir();
    defaults(
        mode,
        &home.join(".local/share/bonpland/chrome/previous.json"),
    )?;
    if mode != "remember" {
        let count = style(&home, mode == "restore")?;
        if mode != "restore" {
            println!("    Golden Gate for Chrome: {count} GTK theme files.");
        }
    }
    Ok(())
}
