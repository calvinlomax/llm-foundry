# Repository cleanup and hash audit

Cleanup performed on 2026-12-09. The [file dependency map](file-dependencies.md)
shows direct project includes, local Python imports, build inputs, launcher and
test references, and documentation links. Its file index counts distinct incoming
consumers and outgoing dependencies. The [architecture](architecture.md) explains
runtime relationships that cannot be inferred from file references alone.

## Reproduce the audit

From the repository root:

```sh
python3 scripts/audit_repository.py --write-graph
python3 tests/unit/test_repository_audit.py
python3 scripts/check_repository.py
```

The audit streams every regular file through SHA-256, including hidden files,
ignored model assets, metadata, benchmarks, build products, and vendored code.
Git administrative directories and `.git` submodule pointer files are excluded.
Its output directory is excluded to avoid hashing the reports into themselves.
Symlinks are recorded with their targets and broken-link status; their contents
are not hashed again, and linked directories are not traversed. No model contents
or private prompts are copied into tracked documentation.

Reports are written to ignored `build/repository-audit/`:

| Report | Contents |
| --- | --- |
| `inventory.json` | File paths, sizes, SHA-256 digests, and symlink records |
| `SHA256SUMS` | SHA-256 manifest of regular files, relative to the repository root |
| `duplicates.json` | Identical size/digest groups and preferred canonical paths |
| `dependencies.json` | Direct file edges and the evidence category for each edge |
| `summary.json` | Current file, byte, edge, and duplicate counts |
| `before.json` | Original complete inventory and duplicate groups from this cleanup |
| `migrations.json` | The four local migrations, original digests, and relative link targets |
| `removed-finder-metadata.json` | Paths of ten removed `.DS_Store` files |

Use `--output /path/to/report-directory` for another destination. Run the audit
while builds and other file writers are idle. The command reports a file that
changes while being hashed; the inventory is not an atomic filesystem snapshot.
The audit only writes reports and, with `--write-graph`, the graph. It never
deletes files or applies its preferred-path suggestions automatically.

## Findings and selection policy

The initial recursive scan covered **5,345 regular files and 21 symlinks** and
hashed **3,412,085,042 bytes**. It found **399 duplicate groups**, representing
16,825,989 redundant bytes. There were **no identical first-party source files**.

For interchangeable files, retain the path with more incoming consumers. Resolve
ties by fewer path components (closer to the repository root), then lexical path
order. The automated ranking uses mapped first-party references; implicit runtime
consumers and external tools still require review. Identical bytes alone do not
make two paths interchangeable.

| Initial duplicate category | Groups | Action |
| --- | ---: | --- |
| Entirely generated build files | 377 | Retain independent build configurations |
| Entirely pinned upstream files | 10 | Retain upstream layout and submodule revision |
| Local inspection and measurement archives | 3 | Consolidate four redundant regular files |
| Source/install copies and empty structural files | 9 | Retain installation layout, licenses, locks, and markers |

Generated objects and CMake configuration files need independent write lifetimes.
Deleting or linking them across build trees could invalidate incremental builds.
Installed SDK headers, examples, icons, and licenses need their installed paths;
the install tree must also remain usable independently of the source tree.
Empty lock files, package markers, typing markers, and ignore files have distinct
roles. Deleting duplicate upstream files would change the pinned backend and may
break tools outside this project's static map. These are intentional exceptions
to consolidation and remain listed in the full duplicate report.

## Changes made

Four redundant local archive files were removed and their old paths migrated to
relative symlinks. This retains directory-based lookup and byte-for-byte access
while keeping a single regular file for each archive payload. It removes
**1,271,781 bytes** of duplicated regular-file contents, before filesystem allocation
and link overhead. These paths are ignored local data; their changes are present
in this workspace and are not distributed by a Git commit.

| Old path (now a relative symlink) | Kept file | Selection reason |
| --- | --- | --- |
| `benchmarks/runs/inspection.json` | `models/smollm2/model.json` | The development plan references the kept model inventory |
| `profiles/local/20260909T173241178207Z/threads-1-stderr.txt` | `benchmarks/runs/foundry-20260909T153142398243Z/stderr-0.txt` | Equal reference count and depth; lexical order |
| `benchmarks/runs/foundry-20260909T173140344422Z/command-0.json` | `benchmarks/runs/foundry-20260909T171844318433Z/command-0.json` | Equal reference count and depth; lexical order |
| `benchmarks/runs/foundry-20260909T181118692257Z/command-0.json` | `benchmarks/runs/foundry-20260909T171844318433Z/command-0.json` | Equal reference count and depth; lexical order |

Keep each canonical archive in place while its aliases are needed. Copies intended
for independent future editing should be separate files again.

The twelve SVG buttons under `docs/assets/buttons/` had no consumers in the
repository. They were removed; the README uses text navigation links. Active
badges, the logo, and the installed application icon remain in use.
Ten ignored Finder `.DS_Store` files were also removed.

The GUI support source list is now shared by the desktop executable, macOS app
bundle, and UI test in CMake. The UI test continues to include `main.c` directly
and links only the support sources, preserving its access to static rendering
helpers. An unused benchmark-script import was also removed.

## Validation

The audit has synthetic tests for direct dependency resolution, missing includes,
canonical-file ordering, empty/hidden files, output and Git exclusions, and broken
or cyclic symlinks. These tests are registered in CTest for both GUI and CPU builds.
Both presets rebuilt successfully. The release suite passed **11/11 tests**,
including real-model inference, GUI worker/model checks, and the new audit tests.
The AddressSanitizer/UndefinedBehaviorSanitizer CPU suite passed **6/6 tests**.
Repository hygiene/link checks and `git diff --check` also passed.

The first release reconfiguration encountered stale Homebrew include paths in
the existing CMake cache. `cmake --preset release -U '*GTK4*'` refreshed local
GTK discovery, after which the GUI, macOS app bundle, and tests rebuilt normally.
