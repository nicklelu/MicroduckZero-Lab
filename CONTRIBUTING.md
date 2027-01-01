# Contributing to Microduck Zero

Bug reports, clearer owner instructions, motion experiments, voice improvements and translations are welcome. English and Chinese are both welcome. Start with a small reproducible example.

1. Follow the [development setup](README.md#make-the-simulated-duck-respond). Work on one change at a time. Use Python 3.12, Node 22 or newer, Make and a C99 compiler on macOS or Linux.
2. Add a regression test that exercises the public entry point. Run `make check PYTHON=.venv/bin/python`. The optional reference policies are not required for the test suite.
3. Explain the user-visible behavior, list what you tested and flag any hardware assumptions in the pull request. Keep PRs free of credentials, personal paths, cached meshes, downloaded policies and unlicensed content.

## Motion and sound

- Keep the controller and voice runtime in portable C99 with fixed-size state and explicit timing. Put host I/O, training, downloads and simulation in the adapters. Keep neural reference policies out of Zero’s runtime.
- Compare the same initial conditions, controller rate, equipment, delays and perturbations. Report speed, stability and failures together. Distinguish tuning cases, independent evaluations and hardware measurements. A three-repeat group passes only when all three pass.
- Read [TUNING.md](TUNING.md) and [the archive guide](GUIDE.md#训练档案) before a search. Record every candidate, including failures. Append a short note about the hypothesis, ranges, results and next step. Preserve all original files, receipts and ordering. Share batch IDs. Coordinate large data submissions before opening a PR.
- Provide source, edition and redistribution terms for new sound material. Test the rendered PCM. Do not put private scores or recordings in a public experiment archive.
- Keep English and Chinese labels synchronized, including accessible names. Test controls with a keyboard and check that deep links open the intended recording.

By submitting a contribution you agree to license your original work under [Apache-2.0](LICENSE). Identify any third-party material and its terms. For sensitive reports use [the security policy](SECURITY.md).
