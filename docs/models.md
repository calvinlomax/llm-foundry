# Models, registry, and provenance

The registry lives at `FOUNDRY_HOME` when set, otherwise
`$HOME/.local/share/cinder-foundry`. It contains:

```text
registry/<name>.json             Versioned model record
<name>/weights/sha256-<digest>    Saved weights (or an explicit reference link)
```

The repository launcher sets `FOUNDRY_HOME` to the ignored `model/` directory.
For example, SmolLM2's weights live under `model/smollm2/weights/` and its record
is `model/registry/smollm2.json`. Use `export FOUNDRY_HOME="$PWD/model"` for the
same registry in a terminal. Outside the launcher, the default home remains
`$HOME/.local/share/cinder-foundry` unless overridden.

Names allow 1–96 ASCII letters, digits, dots, underscores, and hyphens and cannot
start with a dot. A name already assigned to different bytes is rejected. Reimport
of the same bytes is repeatable. Writes use private temporary files, fsync, and
rename so readers do not observe partial JSON. A per-record file lock serializes
concurrent writers before identity checks and commit. Garbage collection is not
implemented in this preview.

A record has `schema_version: 1`, `name`, absolute `path`, weight `sha256`, `mode`,
`imported_at`, and `inspection`. Ollama imports also retain `provenance.manifest`,
`manifest_sha256`, and each metadata layer's original descriptor and text (hex
for embedded-NUL byte content). Licenses, system prompts, templates, stop parameters,
and unknown manifest fields are retained. No remote-only entry is silently
converted into a local model.

All referenced layers are size-checked and SHA-256 checked at import. Direct GGUF
imports are hashed as well. The CLI and GUI save a verified copy by default;
`--copy` explicitly selects the same behavior. `--reference` leaves external
weights in their original path and saves a symlink in the model's weights folder.
The C API's `copy` argument continues to choose between these two modes.
Copies are rehashed before committing. A model already in its destination folder
is verified and reused without copying onto itself. Reference imports can be
promoted to saved copies by reimporting the same name without `--reference`.
References are not
immutable filesystem objects: if you modify a referenced file later, reimport
and compare its current `inspect` hash before trusting the recorded identity.
Loads structurally validate and ask the backend to check tensors, but do not
rehash every previously imported weight file. Do not modify Ollama cache blobs.

Registry records from the previous external-reference or `artifacts/` layout
remain readable. Reimporting their name with the same bytes writes the new layout
and updates the record; external source files are never automatically deleted.
The local SmolLM2 registry and staged Gemma weights have been migrated into
`model/<name>/weights/`. Compatibility links retain the old local `models/`
registry, inspection, and Ollama staging paths. The former root-level SmolLM2
weight file has been moved, and active diagnostics and CMake tests use its new
path. Historical benchmark records retain the original paths they observed.

The reader supports little-endian GGUF v2/v3. It bounds metadata to 64 MiB,
individual strings to 16 MiB, metadata elements to one million, and tensors to
100,000. It validates shape arithmetic, alignment, data boundaries, and recognized
block sizes. Unknown tensor types remain visible with `type_name: "unknown"` and
`all_tensor_extents_validated: false`; execution must be validated by the backend.
The complete tensor inventory and metadata are retained in inspection JSON.
Tokenizer data can be embedded and does not require a separate tokenizer file.

Null/missing/empty layers and config-only entries return `remote_only_model`.
Invalid hashes, missing files, truncation, and partial downloads fail explicitly.
More than one distinct model layer and sharded GGUF are unsupported. Safetensors,
conversion, downloads, training, adapters, multimodal inputs, and remote providers
are outside this release. File size and a model tag do not establish compatibility.

The canonical chat formatter is an exact translation of the initial artifact's
embedded SmolLM2 template. It injects that template's default system message only
when the first message is not a system message. Foreign Ollama Go templates are
preserved without being executed. Other embedded chat templates return unsupported
until they receive their own golden tests. Special-token spellings in user content
are preserved; this formatting layer does not provide a security boundary between
trusted and untrusted conversation text.
