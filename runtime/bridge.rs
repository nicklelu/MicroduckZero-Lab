// Linux host adapter only. robotd owns this object on its single control thread.
// The C99 core is the sole generator of Zero targets. Never accept angles over IPC.
use std::ffi::CString;
use std::io::{ErrorKind, Read, Write};
use std::os::unix::fs::{FileTypeExt, PermissionsExt};
use std::os::unix::net::{UnixListener, UnixStream};
use std::path::Path;
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::{Duration, Instant};

static STOP: AtomicBool = AtomicBool::new(false);
pub fn stop() {
    STOP.store(true, Ordering::Release);
}

unsafe extern "C" {
    fn mz_action(name: *const std::ffi::c_char) -> i32;
    fn mz_begin(id: i32, home: *const f64) -> i32;
    fn mz_tick(
        q: *const f64,
        gyro: *const f64,
        gravity: *const f64,
        xyz: *const f64,
        yaw: f64,
        stock: *mut f64,
    ) -> i32;
}

pub struct Sample {
    pub q: [f64; 15],
    pub gyro: [f64; 3],
    pub gravity: [f64; 3],
    pub xyz: [f64; 3],
    pub yaw: f64,
}

struct Lease {
    peer: UnixStream,
    live: bool,
    acknowledged: bool,
    sent: Instant,
}

pub struct Bridge {
    listener: UnixListener,
    allowed: u32,
    home: [f64; 15],
    ready: u8,
    last: Option<Instant>,
    pending: Option<(UnixStream, Instant)>,
    lease: Option<Lease>,
}

const MAX_REPLY: Duration = Duration::from_millis(140);
const SOCKET: &str = "/run/robotd/microduck-zero-v1.sock";

fn receive(peer: &mut UnixStream) -> Result<Option<u8>, ()> {
    let mut byte = [0];
    match peer.read(&mut byte) {
        Ok(1) => Ok(Some(byte[0])),
        Err(e) if e.kind() == ErrorKind::WouldBlock => Ok(None),
        _ => Err(()),
    }
}

impl Bridge {
    pub fn open(home: [f64; 15]) -> std::io::Result<Self> {
        Self::bind(
            Path::new(SOCKET),
            home,
            &std::env::var("MICRODUCK_ZERO_ALLOW").unwrap_or_default(),
        )
    }

    pub fn bind(path: &Path, home: [f64; 15], allow: &str) -> std::io::Result<Self> {
        let mut allowed = 0u32;
        for name in allow.split(',').filter(|s| !s.is_empty()) {
            let word = CString::new(name).map_err(|_| ErrorKind::InvalidInput)?;
            // SAFETY: the string is NUL-terminated and lives through the call.
            let id = unsafe { mz_action(word.as_ptr()) };
            if !(0..11).contains(&id) {
                return Err(ErrorKind::InvalidInput.into());
            }
            allowed |= 1 << id;
        }
        if path
            .symlink_metadata()
            .is_ok_and(|m| m.file_type().is_socket())
            && UnixStream::connect(path).is_err_and(|e| e.kind() == ErrorKind::ConnectionRefused)
        {
            std::fs::remove_file(path)?;
        }
        let listener = UnixListener::bind(path)?;
        listener.set_nonblocking(true)?;
        // The service runs as root:robot in /run/robotd, owned by the service.
        std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o660))?;
        Ok(Self {
            listener,
            allowed,
            home,
            ready: 0,
            last: None,
            pending: None,
            lease: None,
        })
    }

    fn finish(&mut self, result: u8) {
        if let Some(mut l) = self.lease.take() {
            let _ = l.peer.write(&[result]);
            self.ready = 0;
        }
    }

    fn command(&mut self, mut peer: UnixStream, op: u8, now: Instant) {
        let reply = match op {
            b'?' => match &self.lease {
                None => b'O',
                Some(l) if l.live => b'Z',
                _ => b'S',
            },
            b'!' => {
                self.finish(b'X');
                self.ready = 0;
                b'O'
            }
            b'A'..=b'K' | b'a'..=b'k' => {
                let live = op.is_ascii_uppercase();
                let id = op.to_ascii_lowercase() - b'a';
                if self.lease.is_some() {
                    b'B'
                } else if live && self.allowed & (1 << id) == 0 {
                    b'L'
                }
                // SAFETY: this thread owns the C state and supplies all 15 joints.
                else if self.ready < 25
                    || unsafe { mz_begin(i32::from(id), self.home.as_ptr()) } != 0
                {
                    b'X'
                } else if let Ok(1) = peer.write(b"?") {
                    self.lease = Some(Lease {
                        peer,
                        live,
                        acknowledged: false,
                        sent: now,
                    });
                    return;
                } else {
                    b'X'
                }
            }
            _ => b'X',
        };
        let _ = peer.write(&[reply]);
    }

    // No waiting, filesystem operations or unbounded queue draining in the tick.
    pub fn tick(&mut self, now: Instant, sample: Option<Sample>, stock: &mut [f64; 15]) -> bool {
        let timely = self.last.replace(now).is_some_and(|prev| {
            let d = now.saturating_duration_since(prev);
            (Duration::from_millis(8)..=Duration::from_millis(35)).contains(&d)
        });
        if STOP.swap(false, Ordering::AcqRel) || !timely || sample.is_none() {
            self.finish(b'X');
            self.ready = 0;
            self.pending = None;
        } else if self.lease.is_none() {
            self.ready = self.ready.saturating_add(1);
        }

        if self.pending.is_none()
            && let Ok((p, _)) = self.listener.accept()
            && p.set_nonblocking(true).is_ok()
        {
            self.pending = Some((p, now));
        }
        if let Some((mut p, since)) = self.pending.take()
            && now.saturating_duration_since(since) < MAX_REPLY
        {
            match receive(&mut p) {
                Ok(Some(op)) => self.command(p, op, now),
                Ok(None) => self.pending = Some((p, since)),
                Err(()) => (),
            }
        }
        let (Some(l), Some(input)) = (&mut self.lease, sample) else {
            return false;
        };
        if now.saturating_duration_since(l.sent) >= MAX_REPLY {
            self.finish(b'X');
            return false;
        }
        let mut challenge = false;
        match receive(&mut l.peer) {
            Ok(Some(b'.')) => {
                challenge = true;
                l.acknowledged = true;
                l.sent = now;
            }
            Ok(None) if !l.acknowledged => return false,
            Ok(None) => (),
            _ => {
                self.finish(b'X');
                return false;
            }
        }

        let mut target = *stock;
        // SAFETY: fixed lengths (15,3,3,3,15), private output, no retained pointers.
        let result = unsafe {
            mz_tick(
                input.q.as_ptr(),
                input.gyro.as_ptr(),
                input.gravity.as_ptr(),
                input.xyz.as_ptr(),
                input.yaw,
                target.as_mut_ptr(),
            )
        };
        if result != 0 {
            self.finish(if result == 1 { b'D' } else { b'X' });
            return false;
        }
        if challenge && !matches!(l.peer.write(b"?"), Ok(1)) {
            self.finish(b'X');
            return false;
        }
        if l.live {
            *stock = target;
        }
        l.live
    }
}
