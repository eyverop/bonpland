//! System preferences for new Chrome profiles and the locally signed CRX3.
use crate::{json, Result};
use std::{
    fs,
    io::Write,
    os::unix::fs::{OpenOptionsExt, PermissionsExt},
    path::Path,
    process::{Command, Stdio},
};

const SHARE: &str = "/usr/local/share/bonpland-chrome";
const PREFS: &str = "/opt/google/chrome/initial_preferences";
const EXTENSIONS: &str = "/usr/share/google-chrome/extensions";

fn run(command: &mut Command, input: &[u8]) -> Result<Vec<u8>> {
    let mut child = command
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .spawn()?;
    child
        .stdin
        .take()
        .ok_or("No input pipe")?
        .write_all(input)?;
    let result = child.wait_with_output()?;
    if !result.status.success() {
        return Err(format!("{:?} exited with {}", command.get_program(), result.status).into());
    }
    Ok(result.stdout)
}
fn field(number: usize, data: &[u8]) -> Vec<u8> {
    fn varint(out: &mut Vec<u8>, mut n: usize) {
        while n >= 128 {
            out.push(n as u8 | 128);
            n >>= 7;
        }
        out.push(n as u8)
    }
    let mut out = Vec::new();
    varint(&mut out, number << 3 | 2);
    varint(&mut out, data.len());
    out.extend(data);
    out
}
fn crc32(data: &[u8]) -> u32 {
    !data.iter().fold(!0, |crc, byte| {
        (0..8).fold(crc ^ u32::from(*byte), |c, _| {
            (c >> 1) ^ (0xedb8_8320 & (c & 1).wrapping_neg())
        })
    })
}
fn list(folder: &Path, prefix: &str, files: &mut Vec<(String, Vec<u8>)>) -> Result<()> {
    for entry in fs::read_dir(folder)? {
        let path = entry?.path();
        let name = path
            .file_name()
            .and_then(|n| n.to_str())
            .ok_or("Bad file name")?;
        let name = format!("{prefix}{name}");
        if path.is_dir() {
            list(&path, &format!("{name}/"), files)?;
        } else {
            files.push((name, fs::read(&path)?));
        }
    }
    Ok(())
}
/// A ZIP without compression: the page is a few small files.
fn archive(folder: &Path) -> Result<Vec<u8>> {
    let mut files = vec![];
    list(folder, "", &mut files)?;
    files.sort();
    let (mut out, mut index) = (Vec::<u8>::new(), Vec::<u8>::new());
    for (name, data) in &files {
        let offset = u32::try_from(out.len())?;
        // Version 1.0, no flags, stored, 1980-01-01.
        let mut entry = vec![10, 0, 0, 0, 0, 0, 0, 0, 0x21, 0];
        entry.extend(crc32(data).to_le_bytes());
        entry.extend(u32::try_from(data.len())?.to_le_bytes().repeat(2));
        entry.extend(u16::try_from(name.len())?.to_le_bytes());
        entry.extend([0, 0]);
        out.extend(b"PK\x03\x04");
        out.extend(&entry);
        out.extend(name.as_bytes());
        out.extend(data);
        index.extend(b"PK\x01\x02\x0a\0");
        index.extend(&entry);
        index.extend([0; 10]);
        index.extend(offset.to_le_bytes());
        index.extend(name.as_bytes());
    }
    let count = u16::try_from(files.len())?.to_le_bytes();
    let start = u32::try_from(out.len())?;
    let size = u32::try_from(index.len())?;
    out.extend(index);
    out.extend(b"PK\x05\x06\0\0\0\0");
    out.extend(count.repeat(2));
    out.extend(size.to_le_bytes());
    out.extend(start.to_le_bytes());
    out.extend([0, 0]);
    Ok(out)
}
fn pack(folder: &Path, key: &Path) -> Result<(Vec<u8>, String)> {
    let zip = archive(folder)?;
    let public = run(
        Command::new("openssl")
            .args(["pkey", "-in"])
            .arg(key)
            .args(["-pubout", "-outform", "DER"]),
        &[],
    )?;
    let digest = run(
        Command::new("openssl").args(["dgst", "-sha256", "-binary"]),
        &public,
    )?;
    let id = digest[..16]
        .iter()
        .flat_map(|b| [b >> 4, b & 15])
        .map(|n| char::from(b'a' + n))
        .collect();
    let signed = field(1, &digest[..16]);
    let mut payload = b"CRX3 SignedData\0".to_vec();
    payload.extend((signed.len() as u32).to_le_bytes());
    payload.extend(&signed);
    payload.extend(&zip);
    let signature = run(
        Command::new("openssl")
            .args(["dgst", "-sha256", "-sign"])
            .arg(key),
        &payload,
    )?;
    let proof = [field(1, &public), field(2, &signature)].concat();
    let header = [field(2, &proof), field(10000, &signed)].concat();
    let mut crx = b"Cr24".to_vec();
    crx.extend(3u32.to_le_bytes());
    crx.extend((header.len() as u32).to_le_bytes());
    crx.extend(header);
    crx.extend(zip);
    Ok((crx, id))
}
fn write(path: &Path, data: &[u8]) -> Result<()> {
    fs::create_dir_all(path.parent().ok_or("Missing directory")?)?;
    fs::write(path, data)?;
    fs::set_permissions(path, fs::Permissions::from_mode(0o644))?;
    Ok(())
}
fn owned() -> Result<bool> {
    let ours = Path::new(SHARE).join("initial_preferences");
    Ok(ours.is_file() && Path::new(PREFS).is_file() && fs::read(PREFS)? == fs::read(ours)?)
}
pub fn install(folder: &Path, start_page: bool) -> Result<()> {
    let share = Path::new(SHARE);
    write(&share.join("installed"), &[])?;
    fs::set_permissions(share, fs::Permissions::from_mode(0o755))?;
    if !Path::new(PREFS).exists() || owned()? {
        let prefs = include_str!("initial_preferences.json")
            .trim_end()
            .as_bytes();
        write(Path::new(PREFS), prefs)?;
        write(&share.join("initial_preferences"), prefs)?;
    }
    let package = share.join("start-page.crx");
    if !start_page && !package.is_file() {
        return Ok(());
    }
    let key = share.join("key.pem");
    if !key.is_file() {
        let pem = run(
            Command::new("openssl").args([
                "genpkey",
                "-algorithm",
                "RSA",
                "-pkeyopt",
                "rsa_keygen_bits:2048",
            ]),
            &[],
        )?;
        fs::OpenOptions::new()
            .create_new(true)
            .write(true)
            .mode(0o600)
            .open(&key)?
            .write_all(&pem)?;
    }
    let version = json(&folder.join("manifest.json"))?["version"].clone();
    let (crx, id) = pack(folder, &key)?;
    write(&package, &crx)?;
    write(&share.join("id"), id.as_bytes())?;
    let registration = serde_json::json!({"external_crx":package,"external_version":version});
    write(
        &Path::new(EXTENSIONS).join(format!("{id}.json")),
        &serde_json::to_vec(&registration)?,
    )
}
pub fn remove() -> Result<()> {
    if owned()? {
        fs::remove_file(PREFS)?;
    }
    let share = Path::new(SHARE);
    if share.join("id").is_file() {
        let id = fs::read_to_string(share.join("id"))?;
        if id.len() != 32 || !id.bytes().all(|b| (b'a'..=b'p').contains(&b)) {
            return Err("Invalid Chrome extension id".into());
        }
        let file = Path::new(EXTENSIONS).join(format!("{id}.json"));
        if file.exists() {
            fs::remove_file(file)?;
        }
    }
    if share.exists() {
        fs::remove_dir_all(share)?;
    }
    Ok(())
}
