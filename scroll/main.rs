//! Ask GNOME Shell about wheel clicks, then turn relative motion into wheel events.
mod linux;
mod motion;
use linux::{DROPPED, KEY, LEFT, MIDDLE, REL, SYN};
use motion::{Motion, TICK_MS};
use std::collections::BTreeMap;
use std::fs::{self, File, Permissions};
use std::io::{self, Read, Write};
use std::os::fd::{AsRawFd, RawFd};
use std::os::unix::{
    fs::PermissionsExt,
    net::{UnixListener, UnixStream},
};
use std::path::Path;
use std::time::{Duration, Instant};

const SOCKET: &str = "/run/bonpland-scroll/socket";
const CLICK: Duration = Duration::from_millis(400);
const DRAG: u32 = 25;

struct Mouse {
    file: File,
    held: u8,
    pressed: Option<Instant>,
    moved: u32,
    grabbed: bool,
}
impl Mouse {
    fn grab(&mut self, on: bool) -> io::Result<()> {
        linux::grab(&self.file, on)?;
        self.grabbed = on;
        linux::listen(&self.file, on)
    }
}

struct Scroll {
    fd: RawFd,
    motion: Motion,
    last: Instant,
}

struct Service {
    wheel: linux::Wheel,
    mice: BTreeMap<RawFd, Mouse>,
    client: Option<UnixStream>,
    pending: Vec<u8>,
    asked: Option<RawFd>,
    scrolling: Option<Scroll>,
}

fn factor(word: &[u8]) -> Option<f64> {
    let v = std::str::from_utf8(word.strip_prefix(b"start ")?)
        .ok()?
        .trim()
        .parse::<f64>()
        .ok()?;
    v.is_finite().then(|| v.clamp(-2., 2.))
}

fn added(data: &[u8]) -> Option<&str> {
    if !data.starts_with(b"add@") {
        return None;
    }
    let field = data
        .split(|b| *b == 0)
        .find_map(|s| s.strip_prefix(b"DEVNAME=input/event"))?;
    if field.is_empty() || !field.iter().all(u8::is_ascii_digit) {
        return None;
    }
    std::str::from_utf8(field).ok()
}

fn listen(path: &Path) -> io::Result<UnixListener> {
    // systemd's UMask is 0077. Publish only the fully configured socket,
    // atomically replacing any stale listener in the root-owned runtime dir.
    let next = path.with_extension("new");
    if let Err(err) = fs::remove_file(&next) {
        if err.kind() != io::ErrorKind::NotFound {
            return Err(err);
        }
    }
    let server = UnixListener::bind(&next)?;
    server.set_nonblocking(true)?;
    fs::set_permissions(&next, Permissions::from_mode(0o666))?;
    fs::rename(&next, path)?;
    Ok(server)
}

impl Service {
    fn add(&mut self, path: &Path) {
        if let Ok(file) = linux::open(path) {
            self.mice.insert(
                file.as_raw_fd(),
                Mouse {
                    file,
                    held: 0,
                    pressed: None,
                    moved: 0,
                    grabbed: false,
                },
            );
            println!("mouse {}", path.display());
        }
    }
    fn remove(&mut self, fd: RawFd) {
        self.mice.remove(&fd);
        if self.active(fd) {
            self.scrolling = None;
            self.tell(b"stop\n");
        }
        if self.asked == Some(fd) {
            self.asked = None;
        }
    }
    fn active(&self, fd: RawFd) -> bool {
        self.scrolling.as_ref().is_some_and(|s| s.fd == fd)
    }

    fn tell(&mut self, message: &[u8]) {
        if let Some(client) = &mut self.client {
            let _ = client.write_all(message);
        }
    }
    fn disconnect(&mut self) {
        self.stop();
        self.client = None;
        self.pending.clear();
        self.asked = None;
    }
    fn accept(&mut self, connection: UnixStream) -> io::Result<()> {
        if linux::allowed(&connection) {
            connection.set_nonblocking(true)?;
            self.disconnect();
            self.client = Some(connection);
        }
        Ok(())
    }
    fn hear(&mut self) {
        let mut buf = [0; 256];
        let Some(client) = self.client.as_mut() else {
            return;
        };
        let len = match client.read(&mut buf) {
            Err(e) if e.kind() == io::ErrorKind::WouldBlock => return,
            Err(_) | Ok(0) => return self.disconnect(),
            Ok(n) => n,
        };
        // Unix streams can split a command anywhere or deliver several at once.
        for &byte in &buf[..len] {
            if byte == b'\n' {
                if self.pending == b"stop" {
                    self.stop();
                } else if let Some(scale) = factor(&self.pending) {
                    self.start(scale);
                }
                self.pending.clear();
            } else if self.pending.len() == buf.len() {
                return self.disconnect();
            } else {
                self.pending.push(byte);
            }
        }
    }
    fn start(&mut self, scale: f64) {
        let Some(fd) = self.asked.take() else {
            return self.tell(b"stop\n");
        };
        let Some(mouse) = self.mice.get_mut(&fd) else {
            return self.tell(b"stop\n");
        };
        if mouse.held != 0 || self.scrolling.is_some() {
            return self.tell(b"stop\n");
        }
        if mouse.grab(true).is_err() {
            // Even a mask failure after EVIOCGRAB must give the mouse back.
            if mouse.grabbed {
                self.remove(fd);
            }
            return self.tell(b"stop\n");
        }
        self.scrolling = Some(Scroll {
            fd,
            motion: Motion::new(scale),
            last: Instant::now(),
        });
    }
    fn stop(&mut self) {
        if let Some(scroll) = self.scrolling.take() {
            self.tell(b"stop\n");
            // Swallow both halves of the click that stopped scrolling.
            if let Some(mouse) = self.mice.get_mut(&scroll.fd) {
                if mouse.held == 0 && mouse.grab(false).is_err() {
                    self.remove(scroll.fd);
                }
            }
        }
    }

    fn event(&mut self, fd: RawFd, (kind, code, value): linux::Event) -> io::Result<()> {
        let Some(mouse) = self.mice.get_mut(&fd) else {
            return Ok(());
        };
        match kind {
            REL if code <= 1 => {
                mouse.moved = mouse.moved.saturating_add(value.unsigned_abs());
                if let Some(scroll) = self.scrolling.as_mut().filter(|s| s.fd == fd) {
                    scroll.motion.move_by(code.into(), value);
                }
            }
            SYN if code == DROPPED => {
                mouse.held = linux::held(&mouse.file)?;
                mouse.pressed = None;
                if mouse.held == 0 {
                    if mouse.grabbed {
                        if self.scrolling.as_ref().is_none_or(|s| s.fd != fd) {
                            mouse.grab(false)?;
                        }
                    } else {
                        linux::listen(&mouse.file, false)?;
                    }
                }
                self.stop();
            }
            KEY if (LEFT..LEFT + 8).contains(&code) && value != 2 => {
                let bit = 1 << (code - LEFT);
                if value != 0 {
                    mouse.held |= bit;
                } else {
                    mouse.held &= !bit;
                }
                if value != 0 {
                    self.stop();
                }
                let active = self.active(fd);
                let Some(mouse) = self.mice.get_mut(&fd) else {
                    return Ok(());
                };
                if mouse.grabbed {
                    if mouse.held == 0 && !active {
                        mouse.grab(false)?;
                    }
                } else if code != MIDDLE {
                    self.asked = None;
                } else if value != 0 {
                    self.asked = None;
                    mouse.pressed = Some(Instant::now());
                    mouse.moved = 0;
                    linux::listen(&mouse.file, true)?;
                } else {
                    linux::listen(&mouse.file, false)?;
                    if mouse.pressed.take().is_some_and(|t| t.elapsed() < CLICK)
                        && mouse.moved < DRAG
                        && mouse.held == 0
                    {
                        if let Some(client) = &self.client {
                            if linux::allowed(client) {
                                self.asked = Some(fd);
                                self.tell(b"click\n");
                            } else {
                                self.disconnect();
                            }
                        }
                    }
                }
            }
            _ => {}
        }
        Ok(())
    }
    fn read(&mut self, fd: RawFd) -> io::Result<()> {
        let Some(mouse) = self.mice.get_mut(&fd) else {
            return Ok(());
        };
        let mut events = [(0, 0, 0); 64];
        let count = linux::read(&mut mouse.file, &mut events)?;
        for event in &events[..count] {
            self.event(fd, *event)?;
        }
        Ok(())
    }

    fn run(mut self) -> io::Result<()> {
        let server = listen(Path::new(SOCKET))?;
        let mut hotplug = linux::hotplug()?;
        if let Ok(dir) = fs::read_dir("/dev/input") {
            for entry in dir.flatten() {
                if entry.file_name().as_encoded_bytes().starts_with(b"event") {
                    self.add(&entry.path());
                }
            }
        }
        let mut fds = Vec::new();
        loop {
            fds.clear();
            fds.push(linux::watch(server.as_raw_fd()));
            fds.push(linux::watch(hotplug.as_raw_fd()));
            if let Some(client) = &self.client {
                fds.push(linux::watch(client.as_raw_fd()));
            }
            fds.extend(self.mice.keys().copied().map(linux::watch));
            linux::wait(&mut fds, self.scrolling.is_some())?;
            for entry in fds.iter().filter(|p| p.revents != 0) {
                let fd = entry.fd;
                if fd == server.as_raw_fd() {
                    if let Ok((stream, _)) = server.accept() {
                        self.accept(stream)?;
                    }
                } else if fd == hotplug.as_raw_fd() {
                    let mut buf = [0; 8192];
                    if let Ok(n) = hotplug.read(&mut buf) {
                        if let Some(num) = added(&buf[..n]) {
                            self.add(Path::new(&format!("/dev/input/event{num}")));
                        }
                    }
                } else if self.client.as_ref().is_some_and(|s| s.as_raw_fd() == fd) {
                    self.hear();
                } else if let Err(e) = self.read(fd) {
                    if e.kind() != io::ErrorKind::WouldBlock {
                        self.remove(fd);
                    }
                }
            }
            if let Some(scroll) = self.scrolling.as_mut() {
                let now = Instant::now();
                let elapsed = now.duration_since(scroll.last);
                if elapsed >= Duration::from_millis(TICK_MS as u64) {
                    scroll.last = now;
                    let (axis, units) = scroll.motion.step(elapsed.as_secs_f64());
                    if units != 0 {
                        self.wheel.turn(axis, units)?;
                    }
                }
            }
        }
    }
}
fn main() -> io::Result<()> {
    Service {
        wheel: linux::Wheel::new()?,
        mice: BTreeMap::new(),
        client: None,
        pending: Vec::new(),
        asked: None,
        scrolling: None,
    }
    .run()
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn socket_is_published_after_setup() -> io::Result<()> {
        let dir = std::env::temp_dir().join(format!("wheel-{}", std::process::id()));
        fs::create_dir(&dir)?;
        let path = dir.join("socket");
        let stale = UnixListener::bind(&path)?;
        let server = listen(&path)?;
        assert_ne!(server.local_addr()?.as_pathname(), Some(path.as_path()));
        assert_eq!(path.metadata()?.permissions().mode() & 0o777, 0o666);
        let _client = UnixStream::connect(&path)?;
        server.accept()?;
        drop(stale);
        fs::remove_file(path)?;
        fs::remove_dir(dir)
    }

    #[test]
    fn commands() {
        assert_eq!(factor(b"start -3"), Some(-2.));
        assert_eq!(factor(b"start 0.125"), Some(0.125));
        for bad in [
            &b"stop"[..],
            b"start NaN",
            b"start inf",
            b"start \xff",
            b"start",
        ] {
            assert_eq!(factor(bad), None);
        }
    }
    #[test]
    fn only_input_events() {
        assert_eq!(added(b"add@dev\0DEVNAME=input/event123\0"), Some("123"));
        assert_eq!(added(b"remove@dev\0DEVNAME=input/event1\0"), None);
        assert_eq!(added(b"add@dev\0DEVNAME=input/event/other\0"), None);
    }
}
