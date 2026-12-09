#!/usr/bin/env python3
"""Exercise dependency resolution and audit behavior on a disposable repository."""
import importlib.util
from pathlib import Path
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('audit_repository', ROOT / 'scripts/audit_repository.py')
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


class RepositoryAuditTests(unittest.TestCase):
    def test_dependencies_resolve_relative_includes_imports_and_links(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            contents = {
                'include/shared.h': '',
                'src/core/local.h': '',
                'src/core/main.c': '#include "local.h"\n#include "shared.h"\n#include <stdio.h>\n',
                'scripts/helper.py': '',
                'scripts/run.py': 'from helper import work\nimport os\n',
                'docs/guide.md': '[Source](../src/core/main.c#example)\n<img src="image.svg">',
                'docs/image.svg': '<svg/>',
                'CMakeLists.txt': 'add_library(core ${CMAKE_CURRENT_SOURCE_DIR}/src/core/main.c)',
                'CMakePresets.json': '{}',
                'launch.command': 'cmake --preset release\npython3 ./scripts/run.py',
                'docs/file-dependencies.md': 'src/core/main.c',
            }
            for name, content in contents.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content)
            edges = {(e['source'], e['target']): e['kinds']
                     for e in audit.dependencies(root, sorted(contents))}
            self.assertEqual(edges[('src/core/main.c', 'include/shared.h')], ['include'])
            self.assertEqual(edges[('src/core/main.c', 'src/core/local.h')], ['include'])
            self.assertEqual(edges[('scripts/run.py', 'scripts/helper.py')], ['import'])
            self.assertIn('link', edges[('docs/guide.md', 'src/core/main.c')])
            self.assertIn(('docs/guide.md', 'docs/image.svg'), edges)
            self.assertIn(('CMakeLists.txt', 'src/core/main.c'), edges)
            self.assertIn(('CMakePresets.json', 'CMakeLists.txt'), edges)
            self.assertIn(('launch.command', 'CMakePresets.json'), edges)
            self.assertIn(('launch.command', 'scripts/run.py'), edges)
            self.assertFalse(any(source == 'docs/file-dependencies.md' for source, _ in edges))

    def test_canonical_priority_counts_consumers_before_depth(self):
        files = [{'path': path, 'type': 'file', 'bytes': 4, 'sha256': 'same'}
                 for path in ('shallow', 'deep/copy', 'other/copy')]
        edges = [{'source': 'a', 'target': 'deep/copy'},
                 {'source': 'a', 'target': 'deep/copy'},
                 {'source': 'b', 'target': 'deep/copy'}]
        incoming = audit.incoming_counts(edges)
        self.assertEqual(incoming['deep/copy'], 2)
        group = audit.duplicate_groups(files, incoming)[0]
        self.assertEqual(group['paths'], ['deep/copy', 'shallow', 'other/copy'])
        self.assertEqual(audit.duplicate_groups(files, {})[0]['preferred'], 'shallow')

    def test_inventory_includes_hidden_ignored_and_empty_files_without_following_links(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / 'reports'
            output.mkdir()
            (output / 'previous.json').write_text('excluded')
            (root / '.git').mkdir()
            (root / '.git' / 'config').write_text('excluded')
            (root / '.hidden').write_text('identical')
            (root / 'copy').write_text('identical')
            (root / 'empty').touch()
            (root / 'alias').symlink_to('.hidden')
            (root / 'broken').symlink_to('absent')
            (root / 'loop').symlink_to('.', target_is_directory=True)
            files = audit.inventory(root, output)
            by_path = {entry['path']: entry for entry in files}
            self.assertEqual(set(by_path), {'.hidden', 'copy', 'empty', 'alias', 'broken', 'loop'})
            self.assertTrue(by_path['broken']['broken'])
            self.assertEqual(by_path['alias']['target'], '.hidden')
            self.assertEqual(by_path['loop']['type'], 'symlink')
            self.assertEqual(by_path['empty']['sha256'],
                             'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855')
            self.assertEqual(audit.duplicate_groups(files, {})[0]['paths'], ['.hidden', 'copy'])

    def test_unresolved_project_include_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'main.c').write_text('#include "missing.h"\n')
            with self.assertRaisesRegex(ValueError, 'Unresolved project include'):
                audit.dependencies(root, ['main.c'])


if __name__ == '__main__':
    unittest.main()
