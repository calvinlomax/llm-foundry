# Changelog

## Unreleased — 2026-12-09

- Save CLI and GUI imports under `<FOUNDRY_HOME>/<name>/weights/` by default.
  Explicit `--reference` imports retain external weights through a managed link.
- Move repository-local SmolLM2 and staged Gemma weights to `model/<name>/weights/`,
  update the registry and diagnostics, and retain compatibility with older local
  registry and import-source paths.

## 0.1.0-dev — 2026-09-09

Initial development preview based on the LLM Foundry implementation plan.

- Added C17 runtime API and lifecycle, pinned llama.cpp adapter, sampling,
  cancellation, UTF-8 streaming, and stop filtering.
- Added native GGUF/Ollama imports, SHA-256 identity, atomic registry writes,
  bounded inspection, and advisory/hard-budget planning.
- Added raw completion, verified SmolLM2 chat, tokenization, capabilities, JSON
  metrics, warm-model benchmarking, and a C17 GTK desktop interface.
- Added C SDK installation, example consumer, macOS development bundle, Linux
  launcher/icon, tests, sanitizer preset, CI, documentation, and benchmark tools.

This preview does not claim broad architecture compatibility, faster inference,
portable GTK binaries, or completed production release gates. See the compatibility
matrix, validation evidence, and roadmap for exact status.
