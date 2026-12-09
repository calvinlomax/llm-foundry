#!/usr/bin/env python3
"""Map local file references and recursively inventory SHA-256 duplicates.

This command writes reports only; it never deletes or rewrites audited files.
"""
import argparse
import ast
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess


ROOT = Path(__file__).resolve().parents[1]
GRAPH = Path('docs/file-dependencies.md')
INCLUDE_DIRS = ('include', 'src/core', 'src/backends', 'src/gui',
                'vendor/cjson', 'vendor/llama.cpp/include',
                'vendor/llama.cpp/ggml/include')


def source_files(root):
    """Include tracked and new first-party files, respecting Git exclusions."""
    result = subprocess.run(
        ['git', 'ls-files', '--cached', '--others', '--exclude-standard', '-z'],
        cwd=root, check=True, capture_output=True)
    return sorted({name for name in os.fsdecode(result.stdout).split('\0')
                   if name and not name.startswith('vendor/')
                   and (root / name).is_file()})


def dependencies(root, paths):
    """Return direct include/import edges and explicitly spelled local references."""
    edges = defaultdict(set)
    for name in paths:
        # The generated graph describes edges; it is not an input to those files.
        if name == GRAPH.as_posix():
            continue
        path = root / name
        try:
            content = path.read_text(encoding='utf-8')
        except UnicodeError:
            continue

        def add(target, kind):
            # Normalize '..' without resolving symlinks into a different file.
            target = Path(os.path.abspath(target))
            if target.is_relative_to(root) and target.is_file():
                relative = target.relative_to(root).as_posix()
                if relative != name:
                    edges[(name, relative)].add(kind)

        if path.suffix in {'.c', '.cpp', '.h'}:
            for include in re.findall(r'^\s*#\s*include\s*"([^"]+)"', content, re.M):
                for directory in (path.parent, *(root / p for p in INCLUDE_DIRS)):
                    target = directory / include
                    if target.is_file():
                        add(target, 'include')
                        break
                else:
                    raise ValueError(f'Unresolved project include: {name}: {include}')
        if path.suffix == '.py':
            for node in ast.walk(ast.parse(content, filename=name)):
                modules = ([alias.name for alias in node.names]
                           if isinstance(node, ast.Import) else
                           [node.module] if isinstance(node, ast.ImportFrom) and node.module else [])
                for module in modules:
                    base = path.parent
                    if isinstance(node, ast.ImportFrom):
                        for _ in range(max(0, node.level - 1)):
                            base = base.parent
                    module_path = base / module.replace('.', '/')
                    for target in (module_path.with_suffix('.py'), module_path / '__init__.py'):
                        if target.is_file():
                            add(target, 'import')

        for reference in re.findall(r'\]\(([^)]+)\)|(?:src|href)="([^"]+)"', content):
            target = next(part for part in reference if part)
            if '://' not in target and not target.startswith('#'):
                target = target.split('#', 1)[0]
                if target:
                    add(path.parent / target, 'link')
        # CMake, shell, CI, registry examples, and documentation spell repository
        # paths directly. This also counts references to files without imports.
        reference_content = re.sub(
            r'\$\{(?:CMAKE_CURRENT_SOURCE_DIR|CMAKE_SOURCE_DIR|sourceDir)\}/|\$PWD/|(?<![\w./])\./',
            '', content)
        for target in paths:
            if target != name and re.search(
                    r'(?<![\w./-])' + re.escape(target) + r'(?![\w./-])', reference_content):
                add(root / target, 'reference')
        # g_build_filename() and Python launcher tests spell these as basenames.
        for target in re.findall(r'[\'\"]([^/\'\"]+\.command)[\'\"]', content):
            add(root / target, 'reference')
        if name == 'CMakeLists.txt':
            for target in re.findall(r'\bvendor/[\w./-]+', content):
                add(root / target, 'build input')
        if name == 'CMakePresets.json':
            add(root / 'CMakeLists.txt', 'configure')
        if re.search(r'\bcmake\s+--preset\b', content):
            add(root / 'CMakePresets.json', 'configure')
    return [{'source': source, 'target': target, 'kinds': sorted(kinds)}
            for (source, target), kinds in sorted(edges.items())]


def incoming_counts(edges):
    incoming = defaultdict(set)
    for edge in edges:
        incoming[edge['target']].add(edge['source'])
    return {path: len(sources) for path, sources in incoming.items()}


def canonical_order(path, incoming):
    # Prefer more distinct dependents, then a shallower path, then lexical order.
    return (-incoming.get(path, 0), len(Path(path).parts), path)


def inventory(root, output):
    files = []
    for directory, dirs, names in os.walk(root, followlinks=False):
        kept = []
        for name in sorted(dirs):
            path = Path(directory) / name
            if name == '.git' or path == output:
                continue
            if path.is_symlink():
                names.append(name)
            else:
                kept.append(name)
        dirs[:] = kept
        for name in sorted(names):
            path = Path(directory) / name
            if name == '.git' or path == output:
                continue
            relative = path.relative_to(root).as_posix()
            if path.is_symlink():
                files.append({'path': relative, 'type': 'symlink',
                              'target': os.readlink(path), 'broken': not path.exists()})
                continue
            before = path.stat()
            if not stat.S_ISREG(before.st_mode):
                raise ValueError(f'Unsupported file type: {relative}')
            digest = hashlib.sha256()
            with path.open('rb') as handle:
                for block in iter(lambda: handle.read(4 * 1024 * 1024), b''):
                    digest.update(block)
            after = path.stat()
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise ValueError(f'File changed while hashing: {relative}; rerun when idle')
            files.append({'path': relative, 'type': 'file', 'bytes': after.st_size,
                          'sha256': digest.hexdigest()})
    return sorted(files, key=lambda entry: entry['path'])


def duplicate_groups(files, incoming):
    groups = defaultdict(list)
    for entry in files:
        if entry['type'] == 'file':
            groups[(entry['bytes'], entry['sha256'])].append(entry['path'])
    return [{'bytes': size, 'sha256': digest,
             'preferred': sorted(paths, key=lambda p: canonical_order(p, incoming))[0],
             'paths': sorted(paths, key=lambda p: canonical_order(p, incoming))}
            for (size, digest), paths in sorted(groups.items()) if len(paths) > 1]


def graph_markdown(paths, edges):
    nodes = sorted(set(paths) | {edge['target'] for edge in edges})
    ids = {name: f'f{index}' for index, name in enumerate(nodes)}
    lines = ['# File dependency map', '',
             'Generated by `python3 scripts/audit_repository.py --write-graph`.', '',
             'Arrows point from a consumer to the file it uses. This is a static map of',
             'first-party files: quoted C/C++ includes, local Python imports, Markdown/HTML',
             'links, and explicitly spelled repository paths in build files, launchers, CI,',
             'tests, and documentation. All conditional branches are combined. System',
             'headers, dynamic paths, symbol calls, and upstream internals are outside this',
             'map; referenced vendor headers and build inputs remain visible at the boundary.',
             'Reference counts measure distinct mapped consumers, not runtime usage.', '',
             'The generated graph has no outgoing edges. Ignored local assets and generated',
             'build outputs are covered by the recursive hash inventory, rather than this map.',
             'See [architecture](architecture.md) for runtime and library relationships.', '']
    categories = (
        ('C and C++ includes', lambda e: 'include' in e['kinds']),
        ('Python imports', lambda e: 'import' in e['kinds']),
        ('Build, launchers, tests, and automation', lambda e:
         not set(e['kinds']) & {'include', 'import'} and
         Path(e['source']).suffix != '.md'),
        ('Documentation and asset references', lambda e:
         not set(e['kinds']) & {'include', 'import'} and
         Path(e['source']).suffix == '.md'),
    )
    for title, select in categories:
        selected = [edge for edge in edges if select(edge)]
        lines += [f'## {title}', '', '```mermaid', 'flowchart LR']
        used = sorted({e[key] for e in selected for key in ('source', 'target')})
        lines += [f'  {ids[name]}["{name}"]' for name in used]
        lines += [f'  {ids[e["source"]]} --> {ids[e["target"]]}' for e in selected]
        lines += ['```', '']
    incoming = incoming_counts(edges)
    outgoing = defaultdict(int)
    for edge in edges:
        outgoing[edge['source']] += 1
    lines += ['## File index', '',
              'Zero incoming references do not establish that a file is safe to delete;',
              'executables, configuration, licenses, and discovery-based files may be entry points.', '',
              '| File | Consumers | Dependencies |', '| --- | ---: | ---: |']
    lines += [f'| `{name}` | {incoming.get(name, 0)} | {outgoing[name]} |' for name in nodes]
    return '\n'.join(lines) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('build/repository-audit'),
                        help='report directory, excluded from its own inventory')
    parser.add_argument('--write-graph', action='store_true',
                        help='refresh docs/file-dependencies.md before hashing')
    args = parser.parse_args()
    output = (ROOT / args.output).resolve()
    if output == ROOT or ROOT.is_relative_to(output):
        parser.error('output must not contain the repository root')
    paths = source_files(ROOT)
    graph = GRAPH.as_posix()
    if args.write_graph and graph not in paths:
        paths = sorted([*paths, graph])
    edges = dependencies(ROOT, paths)
    if args.write_graph:
        (ROOT / GRAPH).write_text(graph_markdown(paths, edges), encoding='utf-8')
    files = inventory(ROOT, output)
    duplicates = duplicate_groups(files, incoming_counts(edges))
    regular = [entry for entry in files if entry['type'] == 'file']
    summary = {'regular_files': len(regular), 'symlinks': len(files) - len(regular),
               'bytes_hashed': sum(entry['bytes'] for entry in regular),
               'duplicate_groups': len(duplicates),
               'redundant_bytes': sum(g['bytes'] * (len(g['paths']) - 1) for g in duplicates),
               'mapped_files': len(paths), 'dependency_edges': len(edges)}
    output.mkdir(parents=True, exist_ok=True)
    reports = {'inventory.json': files, 'duplicates.json': duplicates,
               'dependencies.json': edges, 'summary.json': summary}
    for name, value in reports.items():
        (output / name).write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')
    (output / 'SHA256SUMS').write_text(
        ''.join(f'{entry["sha256"]}  {entry["path"]}\n' for entry in regular), encoding='utf-8')
    print(json.dumps(summary, indent=2))
    print(f'Reports: {output.relative_to(ROOT) if output.is_relative_to(ROOT) else output}')


if __name__ == '__main__':
    main()
