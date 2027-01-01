# Contributing to Microduck Zero

Bug reports, clearer owner instructions, motion experiments, voice improvements and translations are welcome. English and Chinese are both welcome. Start with a small reproducible example.

1. Follow the [development setup](README.md#make-the-simulated-duck-respond). Work on one change at a time. Use Python 3.12, Node 22 or newer, Make and a C99 compiler on macOS or Linux.
2. Add a regression test that exercises the public entry point. Run `make check PYTHON=.venv/bin/python`. The optional reference policies are not required for the test suite.
3. Explain the user-visible behavior, list what you tested and flag any hardware assumptions in the pull request. Keep PRs free of credentials, personal paths, cached meshes, downloaded policies and unlicensed content.

## Platforms and performance

Run `make check PYTHON=.venv/bin/python CC=clang` on either platform for the complete suite. It keeps the same gait targets everywhere. CI uses macOS ARM64 for those full reference checks. Its Ubuntu job tests a first launch without installed Python packages, verifies the archive, builds the C99 core, runs browser tests and exercises the controller, full-body tasks and voice in `tests/`. The Linux job does not certify the gait targets in `lab/test_experiments.py`.

To reproduce the [Ubuntu 24.04 x86-64 gait results](https://github.com/nicklelu/MicroduckZero-Lab/actions/runs/53128864971), run the following after setup.

```sh
CC=clang .venv/bin/python -m unittest -v lab.test_experiments
```

The initial Ubuntu run failed sprint pushes at 3.60 s (sideL) and 3.62 s (sideR), walking pushes at 8.30 s (back) and 8.14 s (sideR), and the unperturbed walking yaw target. The exact cause of the divergence is open. Report your OS, architecture, Python, MuJoCo, NumPy and compiler versions with repeat measurements. Keep the original thresholds and saved trials intact.

## Runtime

For client, installer or bridge changes, run `make -C runtime all test` and `.venv/bin/python runtime/test_motion.py` after setup. See the [integration guide](runtime/INTEGRATION.md) for the Rust toolchain, pinned daemon and limits of the simulated checks. Keep stock controls available, live actions off by default and release checksums aligned with the exact distributed client. Never include a private signing key or a locally built daemon in a release.

## Motion and sound

- Keep the controller and voice runtime in portable C99 with fixed-size state and explicit timing. Put host I/O, training, downloads and simulation in the adapters. Keep neural reference policies out of Zero’s runtime.
- Compare the same initial conditions, controller rate, equipment, delays and perturbations. Report speed, stability and failures together. Distinguish tuning cases, independent evaluations and hardware measurements. A three-repeat group passes only when all three pass.
- Read [TUNING.md](TUNING.md) and [the archive guide](GUIDE.md#experiment-ledger) before a search. Record every candidate, including failures. Append a short note about the hypothesis, ranges, results and next step. Preserve all original files, receipts and ordering. Share batch IDs. Coordinate large data submissions before opening a PR.
- Provide source, edition and redistribution terms for new sound material. Test the rendered PCM. Do not put private scores or recordings in a public experiment archive.
- Keep English and Chinese labels synchronized, including accessible names. Test controls with a keyboard and check that deep links open the intended recording.

By submitting a contribution you agree to license your original work under [Apache-2.0](LICENSE). Identify any third-party material and its terms. For sensitive reports use [the security policy](SECURITY.md).
