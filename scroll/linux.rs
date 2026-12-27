//! Linux evdev, uinput and socket calls for 64-bit Linux.
use std::fs::{File, OpenOptions};
use std::io::{self, Read, Write};
use std::mem::{size_of, size_of_val};
use std::os::fd::{AsRawFd, FromRawFd, RawFd};
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::net::UnixStream;
use std::path::Path;

pub const SYN: u16 = 0;
pub const KEY: u16 = 1;
pub const REL: u16 = 2;
pub const DROPPED: u16 = 3;
pub const LEFT: u16 = 0x110;
pub const MIDDLE: u16 = LEFT + 2;
const X: u16 = 0;
const Y: u16 = 1;
const HWHEEL: u16 = 6;
const WHEEL: u16 = 8;
const WHEEL_HI: u16 = 11;
const HWHEEL_HI: u16 = 12;

fn check(n: i32) -> io::Result<i32> {
    if n < 0 {
        Err(io::Error::last_os_error())
    } else {
        Ok(n)
    }
}

fn request(direction: u64, group: u8, number: u16, size: usize) -> libc::c_ulong {
    direction << 30 | (size as u64) << 16 | (group as u64) << 8 | number as u64
}

type Bits = [u8; 96];
fn has(bits: &Bits, code: u16) -> bool {
    bits[usize::from(code / 8)] & (1 << (code % 8)) != 0
}

fn bits(device: &File, number: u16) -> io::Result<Bits> {
    let mut result = [0; 96];
    let req = request(2, b'E', number, result.len());
    // EVIOCGBIT and EVIOCGKEY write at most the requested byte count.
    check(unsafe { libc::ioctl(device.as_raw_fd(), req, result.as_mut_ptr()) })?;
    Ok(result)
}

fn mask(device: &File, kind: u16, codes: impl IntoIterator<Item = u16>) -> io::Result<()> {
    let mut wanted: Bits = [0; 96];
    for code in codes {
        wanted[usize::from(code / 8)] |= 1 << (code % 8);
    }
    let spec = libc::input_mask {
        type_: kind.into(),
        codes_size: wanted.len() as u32,
        codes_ptr: wanted.as_ptr() as u64,
    };
    let req = request(1, b'E', 0x93, size_of_val(&spec));
    // EVIOCSMASK copies the two live buffers synchronously.
    check(unsafe { libc::ioctl(device.as_raw_fd(), req, &spec) })?;
    Ok(())
}

pub fn listen(device: &File, movement: bool) -> io::Result<()> {
    // EV_SYN selects event types. Keep keyboard keys from combined receivers out of the queue.
    mask(device, SYN, SYN..=if movement { REL } else { KEY })
}

pub fn open(path: &Path) -> io::Result<File> {
    let file = OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_NONBLOCK)
        .open(path)?;
    let keys = bits(&file, 0x20 + KEY)?;
    let moves = bits(&file, 0x20 + REL)?;
    if !(has(&keys, MIDDLE) && has(&moves, X) && has(&moves, WHEEL)) {
        return Err(io::Error::other("not a mouse with a wheel"));
    }
    mask(&file, KEY, LEFT..LEFT + 8)?;
    mask(&file, REL, [X, Y])?;
    listen(&file, false)?;
    Ok(file)
}

pub fn held(device: &File) -> io::Result<u8> {
    Ok(bits(device, 0x18)?[usize::from(LEFT / 8)])
}

pub fn grab(device: &File, on: bool) -> io::Result<()> {
    // EVIOCGRAB takes a scalar. Closing the fd also releases a grab.
    check(unsafe { libc::ioctl(device.as_raw_fd(), request(1, b'E', 0x90, 4), i32::from(on)) })?;
    Ok(())
}

pub type Event = (u16, u16, i32);
const EVENT_BYTES: usize = size_of::<libc::input_event>();
const _: () = assert!(EVENT_BYTES == 24);

pub fn read(device: &mut File, events: &mut [Event; 64]) -> io::Result<usize> {
    let mut data = [0; EVENT_BYTES * 64];
    let n = device.read(&mut data)?;
    if n == 0 {
        return Err(io::ErrorKind::UnexpectedEof.into());
    }
    for (out, bytes) in events
        .iter_mut()
        .zip(data[..n].as_chunks::<EVENT_BYTES>().0)
    {
        // Skip the two 64-bit fields of timeval.
        *out = (
            u16::from_ne_bytes(bytes[16..18].try_into().unwrap()),
            u16::from_ne_bytes(bytes[18..20].try_into().unwrap()),
            i32::from_ne_bytes(bytes[20..24].try_into().unwrap()),
        );
    }
    Ok(n / EVENT_BYTES)
}

pub struct Wheel {
    file: File,
    notch: [i32; 2],
}
impl Wheel {
    pub fn new() -> io::Result<Self> {
        let file = OpenOptions::new()
            .write(true)
            .custom_flags(libc::O_NONBLOCK)
            .open("/dev/uinput")?;
        let fd = file.as_raw_fd();
        // libinput needs a mouse with a left button and two axes.
        for (number, values) in [
            (100, &[KEY, REL][..]),
            (101, &[LEFT][..]),
            (102, &[X, Y, WHEEL, HWHEEL, WHEEL_HI, HWHEEL_HI][..]),
        ] {
            for &value in values {
                // UI_SET_*BIT takes an integer.
                check(unsafe { libc::ioctl(fd, request(1, b'U', number, 4), i32::from(value)) })?;
            }
        }
        // All-zero fields are valid in uinput_setup. Set BUS_VIRTUAL and version 1.
        let mut setup: libc::uinput_setup = unsafe { std::mem::zeroed() };
        setup.id.bustype = 6;
        setup.id.version = 1;
        for (c, b) in setup.name.iter_mut().zip(b"bonpland scroll") {
            *c = *b as libc::c_char;
        }
        // UI_DEV_SETUP reads this struct and UI_DEV_CREATE has no argument.
        check(unsafe { libc::ioctl(fd, request(1, b'U', 3, size_of_val(&setup)), &setup) })?;
        check(unsafe { libc::ioctl(fd, request(0, b'U', 1, 0)) })?;
        Ok(Self {
            file,
            notch: [0; 2],
        })
    }

    pub fn turn(&mut self, axis: usize, units: i32) -> io::Result<()> {
        self.notch[axis] += units;
        let steps = self.notch[axis] / 120;
        self.notch[axis] %= 120;
        for (code, value) in [
            ([HWHEEL_HI, WHEEL_HI][axis], units),
            ([HWHEEL, WHEEL][axis], steps),
        ] {
            if value != 0 {
                let mut event = [0; EVENT_BYTES];
                event[16..18].copy_from_slice(&REL.to_ne_bytes());
                event[18..20].copy_from_slice(&code.to_ne_bytes());
                event[20..].copy_from_slice(&value.to_ne_bytes());
                self.file.write_all(&event)?;
            }
        }
        self.file.write_all(&[0; EVENT_BYTES]) // SYN_REPORT
    }
}

pub fn hotplug() -> io::Result<File> {
    let flags = libc::SOCK_DGRAM | libc::SOCK_NONBLOCK | libc::SOCK_CLOEXEC;
    // Take ownership once and close the fd on all error paths.
    let fd = check(unsafe { libc::socket(libc::AF_NETLINK, flags, libc::NETLINK_KOBJECT_UEVENT) })?;
    let file = unsafe { File::from_raw_fd(fd) };
    // The kernel assigns nl_pid. Subscribe to kernel events (group 1).
    let mut address: libc::sockaddr_nl = unsafe { std::mem::zeroed() };
    address.nl_family = libc::AF_NETLINK as _;
    address.nl_groups = 1;
    check(unsafe { libc::bind(fd, (&raw const address).cast(), size_of_val(&address) as _) })?;
    Ok(file)
}

pub fn allowed(client: &UnixStream) -> bool {
    let mut cred = libc::ucred {
        pid: 0,
        uid: 0,
        gid: 0,
    };
    let mut len = size_of_val(&cred) as libc::socklen_t;
    // SO_PEERCRED returns the credentials at connect time. Check the seat again on each click.
    let result = unsafe {
        libc::getsockopt(
            client.as_raw_fd(),
            libc::SOL_SOCKET,
            libc::SO_PEERCRED,
            (&raw mut cred).cast(),
            &mut len,
        )
    };
    result == 0
        && len as usize == size_of_val(&cred)
        && std::fs::read_to_string("/run/systemd/seats/seat0").is_ok_and(|s| {
            let active = format!("ACTIVE_UID={}", cred.uid);
            s.lines().any(|line| line == active)
        })
}

pub fn watch(fd: RawFd) -> libc::pollfd {
    libc::pollfd {
        fd,
        events: libc::POLLIN,
        revents: 0,
    }
}

pub fn wait(fds: &mut [libc::pollfd], scrolling: bool) -> io::Result<()> {
    // A hung service must give the pointer back. Otherwise sleep indefinitely while idle.
    unsafe {
        libc::alarm(if scrolling { 2 } else { 0 });
    }
    // poll writes revents only within the supplied slice.
    check(unsafe {
        libc::poll(
            fds.as_mut_ptr(),
            fds.len() as _,
            if scrolling {
                crate::motion::TICK_MS
            } else {
                -1
            },
        )
    })?;
    Ok(())
}
