"""Integrate with a clean checkout of the reviewed robotd. No robot or key access."""
import argparse
from hashlib import sha256
from pathlib import Path
from shutil import copyfile

HERE = Path(__file__).resolve().parent
REV = "40f02ee9a4d21d5dd97a4194ff83a688341cf137"
EXPECTED = {
    "robotd/src/main.rs": "615e104342540b2c16bc60491d98d78caf53204500d63d1d4fa67c342194d733",
    "robotd/src/intents.rs": "31467a258305f97e5d73c1121bf70d01119f0d2a4f1a8018b73b10db898ae9c7",
    "robotd/Cargo.toml": "e6313a936b549c7bd9214e59f5e96236c484080c84913a8be96c9db77f1ac1d7",
    "duck-control/src/model.rs": "b3a9ce41f9eb28d9a990ffad66e0e96e711abc6b8ae12ceac13ede3ad6de892c",
}
HOOK = """
        // Microduck Zero Runtime. An unclaimed tick is always the stock tick.
        // Only a fresh successful idle-policy frame is eligible. Keep the gain,
        // mouth, fault handling and the one safety.apply call inside robotd.
        if let Some(bridge) = zero_bridge.as_mut() {
            let eligible = driving
                && !moving
                && matches!(policy_label.as_ref(), "stand" | "walk")
                && policy_cfg.mode == Mode::Walk
                && !safety.fallen()
                && safety.imu_stale().run == 0
                && shutdown_sit.is_none()
                && !snapshot.pose.active
                && !intents.autonomous()
                && !intents.soccer().active
                && playing.is_none()
                && !policy_mouth
                && theremin_state.is_none()
                && chorale_state.is_none()
                && !laser.active()
                && !follow.active()
                && snapshot.command.twist == [0.0; 3]
                && snapshot.command.head.iter().all(|x| x.abs() < 1e-3)
                && controller.as_ref().is_some_and(|c| !c.busy() && !c.is_sitting());
            let sample = fresh.as_ref().filter(|_| eligible).map(|s| zero_bridge::Sample {
                q: s.positions,
                gyro: s.imu.gyro,
                gravity: s.imu.gravity,
                xyz: odometry.position(),
                yaw: odometry.yaw(),
            });
            if bridge.tick(tick_start, sample, &mut targets) {
                moving = true;
                policy_label = "zero".into();
            }
        }
"""


def once(data, old, new):
    if data.count(old) != 1:
        raise ValueError("Unexpected upstream hook: " + old)
    return data.replace(old, new)


def prepare(root):
    for name, expected in EXPECTED.items():
        path = root / name
        if path.resolve() != path or sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Use an unmodified checkout of {REV}. Mismatch in {name}")
    robot = root/"robotd"
    for path in (robot/"src/zero_bridge.rs", robot/"build.rs", robot/"zero"):
        if path.exists() or path.is_symlink():
            raise FileExistsError(path)
    main = robot/"src/main.rs"
    intents = robot/"src/intents.rs"
    src = once(main.read_text(), 'mod control;', 'mod control;\nmod zero_bridge;')
    src = once(src, '    let mut last_targets = DEFAULT_POSITION;', '''
    let mut zero_bridge = if period == Duration::from_millis(20) {
        match zero_bridge::Bridge::open(DEFAULT_POSITION) {
            Ok(bridge) => Some(bridge),
            Err(e) => {
                tracing::warn!(error = %e, "Zero bridge unavailable, continuing stock control");
                None
            }
        }
    } else { None };
    let mut last_targets = DEFAULT_POSITION;''')
    src = once(src, 'let (mut targets, gain, moving, policy_label)',
               'let (mut targets, gain, mut moving, mut policy_label)')
    anchor = '        state.moving.store(moving, Ordering::Relaxed);'
    src = once(src, anchor, "")
    feedback = "        // The next feature row pairs its reading with this command."
    src = once(src, feedback, HOOK + anchor + "\n" + feedback)
    src = once(src, 'Err(e) => tracing::warn!(error = %e, "bus write failed"),',
               'Err(e) => { zero_bridge::stop(); tracing::warn!(error = %e, "bus write failed"); }')
    stop = '    pub fn stop(&self) {'
    local = once(intents.read_text(), stop, stop + '\n        crate::zero_bridge::stop();')
    folder = robot/"zero"
    folder.mkdir()
    for name in ("motion.c", "actions.h"):
        copyfile(HERE/name, folder/name)
    for name in ("zero.c", "zero.h", "behavior.c", "behavior.h", "motions.h",
                 "routines.h", "poses.h", "landing.h"):
        copyfile(HERE.parent/"components/microduck_zero"/name, folder/name)
    copyfile(HERE/"bridge.rs", robot/"src/zero_bridge.rs")
    copyfile(HERE/"build.rs", robot/"build.rs")
    main.write_text(src)
    intents.write_text(local)
    print("Prepared robotd sources for a developer build. Live actions are disabled by default.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    prepare(parser.parse_args().checkout.resolve())
