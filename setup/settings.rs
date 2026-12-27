//! Apply only changed defaults on update. Keep user-defined key bindings and dock choices.
use crate::Result;
use gio::{prelude::*, Settings, SettingsSchemaSource};
use std::{
    collections::{HashMap, HashSet},
    env, fs,
    process::Command,
};

type Pair = (String, String);
fn read(text: &str) -> Result<Vec<(Pair, String)>> {
    let ini = glib::KeyFile::new();
    ini.load_from_data(text, glib::KeyFileFlags::NONE)?;
    let mut values = vec![];
    for section in ini.groups().iter() {
        for key in ini.keys(section)?.iter() {
            let value = glib::Variant::parse(None, &ini.value(section, key)?)?.print(true);
            values.push(((section.to_string(), key.to_string()), value.to_string()));
        }
    }
    Ok(values)
}
pub fn changed(last: &str, new: &str) -> Result<()> {
    let previous: HashMap<_, _> = read(&fs::read_to_string(last)?)?.into_iter().collect();
    let dump = Command::new("dconf").args(["dump", "/"]).output()?;
    if !dump.status.success() {
        return Err("Could not read dconf".into());
    }
    let now: HashMap<_, _> = read(std::str::from_utf8(&dump.stdout)?)?
        .into_iter()
        .collect();
    for (pair, value) in read(&fs::read_to_string(new)?)? {
        if now.get(&pair) == previous.get(&pair) && previous.get(&pair) != Some(&value) {
            println!("[{}]\n{}={value}", pair.0, pair.1);
        }
    }
    Ok(())
}

fn list(settings: &Settings, key: &str) -> Vec<String> {
    settings.strv(key).iter().map(ToString::to_string).collect()
}
fn extensions(shell: &Settings, ours: &[&str]) -> Result<()> {
    let mut conflicts = vec![];
    if ours.contains(&"dash2dock-lite@icedman.github.com") {
        conflicts.extend(["ubuntu-dock@ubuntu.com", "dash-to-dock@micxgx.gmail.com"]);
    }
    if ours.contains(&"tilingshell@ferrarodomenico.com") {
        conflicts.extend([
            "tiling-assistant@ubuntu.com",
            "tiling-assistant@leleat-on-github",
        ]);
    }
    for (key, extra) in [
        ("enabled-extensions", ours),
        ("disabled-extensions", &conflicts[..]),
    ] {
        let mut values = list(shell, key);
        values.retain(|v| {
            !ours.contains(&v.as_str())
                && !conflicts.contains(&v.as_str())
                && !(key == "enabled-extensions" && v == "CoverflowAltTab@palatis.blogspot.com")
        });
        values.extend(extra.iter().map(|e| e.to_string()));
        shell.set_strv(key, values)?;
    }
    if ours.contains(&"kiwi@kemma") {
        let dir = glib::home_dir().join(".local/share/gnome-shell/extensions/kiwi@kemma/schemas");
        let schema = SettingsSchemaSource::from_directory(dir, None, false)?
            .lookup("org.gnome.shell.extensions.kiwi", false)
            .ok_or("Missing Kiwi schema")?;
        let kiwi = Settings::new_full(&schema, None::<&gio::SettingsBackend>, None);
        for key in schema.list_keys().iter() {
            if schema.key(key).value_type().as_str() == "b" {
                kiwi.set_boolean(
                    key,
                    matches!(
                        key.as_str(),
                        "move-calendar-right"
                            | "keep-notification-panel"
                            | "reduce-window-animations"
                            | "panel-hover-fullscreen"
                            | "skip-overview-on-login"
                    ),
                )?;
            }
        }
        if schema.has_key("notification-indicator-style") {
            kiwi.set_string("notification-indicator-style", "symbolic")?;
        }
    }
    Ok(())
}

fn keys(text: &str) -> (Vec<String>, String) {
    let mut parts: Vec<_> = text
        .to_lowercase()
        .replace("primary", "control")
        .replace("ctrl", "control")
        .split(['<', '>'])
        .filter(|s| !s.is_empty())
        .map(str::to_owned)
        .collect();
    let key = parts.pop().unwrap_or_default();
    parts.sort_unstable();
    parts.dedup();
    (parts, key)
}
fn shortcuts(update: bool) -> Result<()> {
    const MEDIA: &str = "org.gnome.settings-daemon.plugins.media-keys";
    const CUSTOM: &str = "custom-keybindings";
    let media = Settings::new(MEDIA);
    let binding = |path: &str| {
        keys(
            &Settings::with_path(
                "org.gnome.settings-daemon.plugins.media-keys.custom-keybinding",
                path,
            )
            .string("binding"),
        )
    };
    let mut own = ["monitor", "emoji", "accessibility"]
        .map(|s| {
            format!(
                "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/bonpland-{s}/"
            )
        })
        .to_vec();
    let mut theirs = list(&media, CUSTOM);
    theirs.retain(|p| !own.contains(p));
    let taken: HashSet<_> = theirs.iter().map(|p| binding(p)).collect();
    if update {
        let last = fs::read_to_string(env::var("LAST")?)?;
        theirs = list(&media, CUSTOM);
        own.retain(|p| !last.contains(&format!("[{}]", p.trim_matches('/'))));
    }
    theirs.extend(own.into_iter().filter(|p| !taken.contains(&binding(p))));
    media.set_strv(CUSTOM, theirs)?;
    for name in [
        "org.gnome.desktop.wm.keybindings",
        "org.gnome.shell.keybindings",
        MEDIA,
    ] {
        let settings = Settings::new(name);
        for key in settings
            .settings_schema()
            .ok_or("Missing schema")?
            .list_keys()
            .iter()
        {
            if key.as_str() == CUSTOM || settings.value(key).type_().as_str() != "as" {
                continue;
            }
            let mut values = list(&settings, key);
            let size = values.len();
            values.retain(|s| !taken.contains(&keys(s)));
            if size != values.len() {
                settings.set_strv(key, values)?;
            }
        }
    }
    Ok(())
}
fn dock(shell: &Settings) -> Result<()> {
    let mut dirs = glib::system_data_dirs();
    dirs.push(glib::home_dir().join(".local/share"));
    dirs.push("/var/lib/snapd/desktop".into());
    let rows: &[&[&str]] = &[
        &["org.gnome.Nautilus"],
        &["org.gnome.eog", "org.gnome.Loupe"],
        &["org.gnome.Totem", "org.gnome.Showtime"],
        &["org.gnome.Calendar"],
        &["top.eyver.bonpland.Notes"],
        &[
            "google-chrome",
            "firefox_firefox",
            "firefox",
            "firefox-esr",
            "org.mozilla.firefox",
        ],
        &["org.gnome.Shotwell", "shotwell"],
        &["org.gnome.Ptyxis", "org.gnome.Terminal"],
        &[
            "org.gnome.SystemMonitor",
            "gnome-system-monitor",
            "net.nokyan.Resources",
        ],
    ];
    let apps: Vec<_> = rows
        .iter()
        .filter_map(|row| {
            row.iter().map(|app| format!("{app}.desktop")).find(|file| {
                dirs.iter()
                    .any(|d| d.join("applications").join(file).exists())
            })
        })
        .collect();
    shell.set_strv("favorite-apps", apps)?;
    Ok(())
}
fn terminal() -> Result<()> {
    let schemas = SettingsSchemaSource::default().ok_or("Missing system schemas")?;
    if schemas
        .lookup("org.gnome.Terminal.ProfilesList", true)
        .is_some()
    {
        let id = Settings::new("org.gnome.Terminal.ProfilesList").string("default");
        let profile = Settings::with_path(
            "org.gnome.Terminal.Legacy.Profile",
            &format!("/org/gnome/terminal/legacy/profiles:/:{id}/"),
        );
        profile.set_boolean("use-theme-colors", true)?;
        if profile
            .settings_schema()
            .is_some_and(|s| s.has_key("use-transparent-background"))
        {
            profile.set_boolean("use-transparent-background", true)?;
            profile.set_int("background-transparency-percent", 12)?;
        }
    }
    if let Some(schema) = schemas.lookup("org.gnome.Ptyxis", true) {
        let settings = Settings::new("org.gnome.Ptyxis");
        if schema.has_key("interface-style") {
            settings.set_string("interface-style", "system")?;
        }
        let mut id = settings.string("default-profile-uuid").to_string();
        if id.is_empty() {
            id = glib::uuid_string_random().replace('-', "");
            settings.set_strv("profile-uuids", [id.as_str()])?;
            settings.set_string("default-profile-uuid", &id)?;
        }
        let profile = Settings::with_path(
            "org.gnome.Ptyxis.Profile",
            &format!("/org/gnome/Ptyxis/Profiles/{id}/"),
        );
        profile.set_string("palette", "gnome")?;
        profile.set_double("opacity", 0.88)?;
    }
    Ok(())
}
pub fn enable(ours: &[&str]) -> Result<()> {
    let update = env::var_os("UPDATE").is_some_and(|v| !v.is_empty());
    let shell = Settings::new("org.gnome.shell");
    extensions(&shell, ours)?;
    shortcuts(update)?;
    if !update {
        shell.set_boolean("disable-user-extensions", false)?;
        dock(&shell)?;
        terminal()?;
    }
    Settings::sync();
    Ok(())
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn shortcut_aliases() {
        assert_eq!(keys("<Primary><Shift>m"), keys("<shift><Ctrl>M"));
        assert_ne!(keys("<Primary>m"), keys("m"));
    }
    #[test]
    fn values_keep_their_types() {
        let ini = read("[desktop]\nfirst=uint32 1\nnext=1\n").unwrap();
        assert_ne!(ini[0].1, ini[1].1);
    }
}
