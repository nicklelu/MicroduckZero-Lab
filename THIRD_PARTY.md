# Third-party materials

Microduck Zero is independent of Pollen Robotics. The [project license](LICENSE) covers our original contributions. Upstream materials retain their respective terms.

| Material | Source and scope |
| --- | --- |
| MuJoCo model XML | Pollen Robotics [microduck_rl, pinned revision](https://github.com/pollen-robotics/microduck_rl/tree/1e79c29c97d8b38aee9eefde77a545860ba7658e/src/mjlab_microduck/robot/microduck). The simulator project includes [Apache-2.0](model/LICENSE). The simulator builds task-specific scenes locally. |
| Meshes and hardware | [Upstream distinguishes the simulation software and hardware design files](https://github.com/pollen-robotics/microduck_rl/blob/1e79c29c97d8b38aee9eefde77a545860ba7658e/README.md#license). The latter have separate Creative Commons BY-SA-NC terms. No STL, CAD or physical build files ship in the source release. The viewer fetches meshes using [pinned checksums](model/assets.sha256). Check the upstream terms for your use. |
| Optional reference weights | [microduck-policies](https://huggingface.co/pollen-robotics/microduck-policies/tree/9a27b7ae49d1d1fadfaeb8e0a4a783514319d8dc). The release contains measured outputs. It does not redistribute ONNX weights or grant rights to them. |
| Web viewer | [Three.js](https://github.com/mrdoob/three/blob/r180/LICENSE), MIT. Installed with npm or fetched by the launcher using the same [package lock](package-lock.json). The launcher retains its LICENSE alongside the files. |
| Host dependencies | [MuJoCo](https://github.com/google-deepmind/mujoco), [NumPy](https://github.com/numpy/numpy) and optional [ONNX Runtime](https://github.com/microsoft/onnxruntime) are installed separately. Their licenses ship with their packages. |

## Linux ARM64 preview

The [stock client](runtime/stock.c) parses local JSON with [jsmn v1.1.0](https://github.com/zserge/jsmn/blob/v1.1.0/jsmn.h), MIT, included [with its notice](runtime/jsmn.h). No stock or community policy is bundled. The [client](runtime/README.md) is built with Zig 0.14.1 and statically links musl. See [the distributed notices](runtime/RUNTIME-NOTICES.txt). Pollen’s duckctl, ALSA aplay and robotd are separate tools. The optional adapter works with a developer’s own checkout of [Pollen’s software](https://github.com/pollen-robotics/microduck/tree/40f02ee9a4d21d5dd97a4194ff83a688341cf137). The download contains no Pollen firmware.

## DuckVoice

Speech samples are generated with the C99 synthesizer. The public songbook uses the project’s original Duck in Orbit and single-voice settings of three historical scores. [Score references and editions](GUIDE.md#classics-and-originals) identify the sources for Mozart, Beethoven and Brahms. No third-party recordings are included. The Apache license does not grant rights to film or cartoon music, names, brands or optional local songbooks.

## Gallery

The [gallery](https://nicklelu.github.io/MicroduckZero-Lab/) shows simulated motion rendered using Pollen Robotics’ Microduck model. The model, hardware design and Alpha baseline are credited above. The images and videos show rendered views only. The gallery includes no mesh files or policy weights.

| Recording | Source |
| --- | --- |
| Zero vs. Alpha, Walk and Sprint | [2 m gait trials](training_history/batches/20261230T234034763190Z-77daf784a766/end.json). The narrated comparison shows Zero walk round 52 and sprint round 251 against the same Alpha walk, with one second at rest included in each time. The close-up uses slow motion. The narration and simulated footsteps are part of the video. |
| Running, Happy Hop, Flamingo Cycle, Mad Spin, Moonwalk and Polite Bow | [S41 enhanced routines](training_history/batches/20261231T020319503903Z-52d9767fc8ef/end.json), first unperturbed Zero replay for each routine. |
| Ball kick, Forward roll and Get up | [Motion trials](training_history/batches/20261231T003044094854Z-26f04a49c44e/end.json), first Zero replay for each shown condition. |
| Speech and songs | [DuckVoice samples](web/duckvoice) and [Q2 song recordings](training_history/batches/20261231T024419260811Z-ce5b6127ff79/end.json). The videos show the lab players with their C99 audio. See the [score editions](GUIDE.md#classics-and-originals) for the three historical melodies. |

The highlights video uses excerpts from these recordings. The four full-size screenshots show the [local lab](README.md#see-your-first-hop). Each motion clip represents a single simulation trial. See [the experiment guide](GUIDE.md) for repeated trials and limitations.
