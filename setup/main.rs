//! Short-lived commands shared by the installer and --restore.
mod chrome;
mod icons;
mod settings;
mod system;

use std::{env, fs, path::Path};

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
fn json(path: &Path) -> Result<serde_json::Value> {
    Ok(serde_json::from_slice(&fs::read(path)?)?)
}
fn main() -> Result<()> {
    let args: Vec<_> = env::args().skip(1).collect();
    let words: Vec<_> = args.iter().map(String::as_str).collect();
    match words.as_slice() {
        ["fits", file, version] => {
            if !json(Path::new(file))?["shell-version"]
                .as_array()
                .is_some_and(|v| v.iter().any(|value| value.as_str() == Some(version)))
            {
                std::process::exit(1);
            }
        }
        ["icons"] => icons::run(false)?,
        ["icons", "--remove"] => icons::run(true)?,
        ["changed", last, new] => settings::changed(last, new)?,
        ["enable", extensions @ ..] => settings::enable(extensions)?,
        ["desktop", mode @ ("remember" | "install" | "update" | "restore")] => chrome::run(mode)?,
        ["system", "install", folder] => system::install(Path::new(folder), false)?,
        ["system", "install", folder, "--start-page"] => system::install(Path::new(folder), true)?,
        ["system", "remove"] => system::remove()?,
        _ => return Err("Unknown setup command".into()),
    }
    Ok(())
}
