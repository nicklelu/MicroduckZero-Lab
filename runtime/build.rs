// Build the portable sources with the same ABI as robotd. Set ZERO_CC and
// ZERO_AR to target tools for cross builds (one executable path each).
use std::{env, path::PathBuf, process::Command};

fn run(cmd: &mut Command) {
    assert!(cmd.status().expect("run C toolchain").success(), "{cmd:?}");
}

fn main() {
    println!("cargo:rerun-if-changed=zero");
    println!("cargo:rerun-if-env-changed=ZERO_CC");
    println!("cargo:rerun-if-env-changed=ZERO_AR");
    let out = PathBuf::from(env::var_os("OUT_DIR").unwrap());
    let cross = env::var_os("HOST") != env::var_os("TARGET");
    let board = env::var("TARGET").as_deref() == Ok("aarch64-unknown-linux-gnu");
    let compiler = || {
        if let Some(explicit) = env::var_os("ZERO_CC") {
            return Command::new(explicit);
        }
        if cross && board {
            // Match the glibc floor of the pinned upstream cargo board alias.
            let mut cc = Command::new("zig");
            cc.args(["cc", "-target", "aarch64-linux-gnu.2.31"]);
            return cc;
        }
        assert!(!cross, "set ZERO_CC and ZERO_AR for this target");
        Command::new("cc")
    };
    let mut archive = match env::var_os("ZERO_AR") {
        Some(path) => Command::new(path),
        None if cross && board => {
            let mut zig = Command::new("zig");
            zig.arg("ar");
            zig
        }
        None => Command::new("ar"),
    };
    archive.arg("crs").arg(out.join("libmicroduck_zero.a"));
    for unit in ["motion", "zero", "behavior"] {
        let object = out.join(format!("{unit}.o"));
        run(compiler()
            .args([
                "-std=c99",
                "-pedantic-errors",
                "-O2",
                "-fPIC",
                "-ffp-contract=off",
                "-fno-fast-math",
                "-c",
            ])
            .arg(format!("zero/{unit}.c"))
            .arg("-o")
            .arg(&object));
        archive.arg(object);
    }
    run(&mut archive);
    println!("cargo:rustc-link-search=native={}", out.display());
    println!("cargo:rustc-link-lib=static=microduck_zero");
    println!("cargo:rustc-link-lib=m");
}
