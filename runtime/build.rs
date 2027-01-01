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
    let cc = env::var_os("ZERO_CC").unwrap_or_else(|| "cc".into());
    let ar = env::var_os("ZERO_AR").unwrap_or_else(|| "ar".into());
    let mut archive = Command::new(ar);
    archive.arg("crs").arg(out.join("libmicroduck_zero.a"));
    for unit in ["motion", "zero", "behavior"] {
        let object = out.join(format!("{unit}.o"));
        run(Command::new(&cc)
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
