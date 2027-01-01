// Real Unix sockets and native C99, with a deterministic sensor provider.
// No physical I/O. The last target is a sentinel for the stock controller.
#[allow(dead_code)]
mod bridge;
use bridge::{Bridge, Sample};
use std::io::{Read, Write};
use std::os::unix::net::UnixStream;
use std::path::Path;
use std::time::{Duration, Instant};

const HOME: [f64; 15] = [
    0., -0.0873, -0.4579, -0.0049, 0.453, 0.3491, 0.3491, 0., 0., 0.25, 0., 0.0873, 0.4579, 0.0049,
    -0.453,
];
fn sample() -> Sample {
    Sample {
        q: HOME,
        gyro: [0.; 3],
        gravity: [0., 0., -1.],
        xyz: [1., 1., 0.12],
        yaw: 0.,
    }
}
fn connect(path: &Path, b: u8) -> UnixStream {
    let mut peer = UnixStream::connect(path).unwrap();
    peer.write_all(&[b]).unwrap();
    peer.set_read_timeout(Some(Duration::from_millis(500)))
        .unwrap();
    peer
}
fn read(s: &mut UnixStream) -> u8 {
    let mut b = [0];
    s.read_exact(&mut b).unwrap();
    b[0]
}

fn main() {
    let dir = std::env::args().nth(1).unwrap();
    let path = Path::new(&dir);
    assert!(Bridge::bind(path, HOME, "bad_allow_entry").is_err());
    let mut bridge = Bridge::bind(path, HOME, "bow").unwrap();
    let mut t = Instant::now();
    macro_rules! tick {
        ($sample:expr,$live:expr,$ms:expr) => {{
            let (sample, live, ms) = ($sample, $live, $ms);
            let mut targets = HOME;
            t += Duration::from_millis(ms);
            assert_eq!(bridge.tick(t, sample, &mut targets), live);
            assert_eq!(targets[9], HOME[9]);
            assert!(targets.iter().all(|x| x.is_finite()));
            if live {
                assert_ne!(targets, HOME);
            } else {
                assert_eq!(targets, HOME);
            }
        }};
    }
    let mut too_early = connect(path, b'A');
    tick!(Some(sample()), false, 20);
    assert_eq!(read(&mut too_early), b'X');
    for reason in [
        "denied",
        "cancel",
        "stop",
        "expired",
        "disconnect",
        "late",
        "no_sample",
        "fall",
        "bad_imu",
        "done",
        "shadow",
    ] {
        for _ in 0..26 {
            tick!(Some(sample()), false, 20);
        }
        let mut cli = connect(
            path,
            match reason {
                "shadow" => b'a',
                "denied" => b'F',
                _ => b'A',
            },
        );
        tick!(Some(sample()), false, 20);
        if reason == "denied" {
            assert_eq!(read(&mut cli), b'L');
            continue;
        }
        assert_eq!(read(&mut cli), b'?');
        cli.write_all(b".").unwrap();
        tick!(Some(sample()), reason != "shadow", 20);
        assert_eq!(read(&mut cli), b'?');
        match reason {
            "stop" => {
                bridge::stop();
                tick!(Some(sample()), false, 20);
            }
            "cancel" => {
                let mut busy = connect(path, b'A');
                tick!(Some(sample()), true, 20);
                assert_eq!(read(&mut busy), b'B');
                let mut restore = connect(path, b'!');
                tick!(Some(sample()), false, 20);
                assert_eq!(read(&mut restore), b'O');
            }
            "expired" => {
                for _ in 0..6 {
                    tick!(Some(sample()), true, 20);
                }
                tick!(Some(sample()), false, 20);
            }
            "disconnect" => {
                drop(cli);
                tick!(Some(sample()), false, 20);
                continue;
            }
            "late" => tick!(Some(sample()), false, 60),
            "no_sample" => tick!(None, false, 20),
            "fall" => {
                let mut s = sample();
                s.gravity = [1., 0., 0.];
                tick!(Some(s), false, 20);
            }
            "bad_imu" => {
                let mut s = sample();
                s.gyro[0] = f64::NAN;
                tick!(Some(s), false, 20);
            }
            _ => {
                let mut done = false;
                for _ in 0..300 {
                    cli.write_all(b".").unwrap();
                    let mut targets = HOME;
                    t += Duration::from_millis(20);
                    let live = bridge.tick(t, Some(sample()), &mut targets);
                    let result = read(&mut cli);
                    if result == b'D' {
                        assert!(!live);
                        assert_eq!(targets, HOME);
                        done = true;
                        break;
                    }
                    assert_eq!(result, b'?');
                    assert_eq!(live, reason == "done");
                    if !live {
                        assert_eq!(targets, HOME);
                    }
                }
                assert!(done);
                continue;
            }
        }
        assert_eq!(read(&mut cli), b'X');
    }
    println!("Bridge lease, shadow, interlocks and restore checks passed");
}
