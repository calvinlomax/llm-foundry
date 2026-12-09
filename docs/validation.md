# Development validation evidence

## Model storage migration — 2026-12-09

- Moved the 1,820,414,656-byte SmolLM2 weight file and 815,310,432-byte staged
  Gemma weight file to `model/<name>/weights/`. SHA-256 hashes matched their
  original digest names before and after the moves.
- Updated the local SmolLM2 registry and inspection paths; model resolution works
  through both `FOUNDRY_HOME=model` and the older `models/registry` compatibility
  link. The staged Gemma manifest still resolves its weight layer through a link.
- Rebuilt the release GUI, macOS app bundle, C SDK, and CLI. The release CTest
  suite passed 11/11 tests, including inference and GUI worker checks using the
  moved SmolLM2 file. The importer suite covers 13 synthetic cases, including
  default saved imports, explicit references, promotion to copies, missing-source
  behavior, legacy records, corrupt saved weights, and concurrent name conflicts.
- The AddressSanitizer/UndefinedBehaviorSanitizer CPU suite passed 6/6 tests.
- A repeated full release run timed out in `gui-worker-model` after generating
  a valid response. The isolated failed-test rerun passed in 14.66 seconds; the
  cause of the intermittent timeout was not established. No GUI worker or
  generation implementation was changed by the storage migration.
- Rebuilt the existing CPU and diagnostics binaries and refreshed the local
  installation. All 13 importer cases also passed against the installed CLI.
- Independent verification of the original SmolLM2 manifest and all metadata
  layers passed using the new default weights directory.

The following evidence describes the earlier development preview.

Executed locally on 2026-09-09 using the environment in [environment.md](environment.md).
These are development checks on one macOS ARM64 machine, not completion of all
release gates or evidence of broader platform/architecture support.

## Completed checks

| Check | Result |
| --- | --- |
| Independent Python SHA-256 verification of all copied manifest layers | Passed; model and all five non-weight layers match their descriptors |
| Native Ollama import and preservation of metadata | Passed for the original copied model |
| Direct pinned llama.cpp CPU generation | Passed; raw `The capital of France is` generates a completion beginning ` Paris.` |
| Foundry raw completion parity | Same 16 generated-token text as direct backend, ignoring the direct tool's terminal-added trailing newlines |
| Release CTest suite | 8/8 tests passed, including native core/import CLI, SDK, real model, GTK version, and real-model GUI worker |
| Synthetic importer regression cases | Valid import, known tensor bounds, null/config-only entries, copy mode, hashes, bad paths/options, truncation, oversized counts, and concurrent conflicting name import |
| C API with real model | Load/session ownership, busy unload, raw generation, callback cancellation, reset/reuse, low-level tokenization/prefill/decode, chat render, context rejection |
| Chat golden cases | Exact explicit-system multi-turn Unicode output; exact default-system/empty-user output and its canonical token IDs |
| AddressSanitizer / UndefinedBehaviorSanitizer CPU suite | 4/4 tests passed on Foundry code; no sanitizer finding in those cases |
| GTK worker with actual model | Load, streamed response, cancellation acknowledgement, reset, orderly release |
| Installed GUI desktop startup | `foundry-gui --smoke-test` opened and closed the GTK window successfully in the normal macOS desktop session |
| CMake install and SDK consumer | Installed CLI/sample start; a separate C-only CMake consumer resolves `Foundry::foundry` and generates with local weights |
| Runtime dependency inspection | Installed CLI uses `@rpath/libfoundry_core.1.dylib`; core depends on system C/C++ libraries and Accelerate |
| Benchmark harness | Two warm-ups and seven measured raw-completion requests each generated 32 tokens; JSON samples and explicit missing observations were retained |
| Bounded tuning harness | Completed CPU thread search and seven independent evaluation samples within a 60-second diagnostic budget; reported `--threads 4` without automatically applying it |

Local command/test logs live under ignored `build/` and `benchmarks/runs/`.
Initial smoke timings overlapped other development work and are not a benchmark
comparison. The benchmark harness also retained a zero-output early-EOS case as
an incomplete decode measurement rather than inventing throughput or suppressing
EOS. Use partial raw-completion prompts or explicit chat formatting for suitable
workloads. Repeated harness samples are diagnostic evidence, not a speed claim.

The local Ollama executable is present, but its API was not listening at
`127.0.0.1:11434` during validation. No Ollama timing baseline or comparison is
claimed. The script is supplied for a deliberately started local service.

## Limits of this evidence

Hosted GitHub CI has not been run because no remote repository has been created.
Linux execution, Metal inference, a second architecture family, manual desktop
accessibility/visual review, extended memory-pressure tests, independent Jinja
renderer token fixtures, and a clean-machine portable GTK install remain open.
The standalone development `.app` depends on system GTK and an adjacent library
installation. It is not a signed/notarized portable application release.

The initial model remains outside Git. Its weight SHA-256 is
`4d2396b16114669389d7555c15a1592aad584750310f648edad5ca8c4eccda17` and the pinned
backend is `f3f1a8f2760f28325a5ec20c05b171e5b7c83a29`.
See [release gates](releasing.md) before changing the preview's status.
