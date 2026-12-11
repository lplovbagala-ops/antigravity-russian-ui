"""Regression checks for archive preservation, updates and recovery."""

import copy
import json
from pathlib import Path
import tempfile
import shutil
import unittest
from unittest.mock import patch

import install


def archive_fixture(version='2.39.0'):
    entries = {
        'package.json': json.dumps({'name': 'antigravity', 'version': version}).encode(),
        'dist/main.js': b'const electron_1 = require("electron");',
        'dist/preload.js': b'const existingBridge = true;',
        'dist/menu.js': (b'const electron_1 = require("electron");\n'
                         b'void addWslConnectMenu(menu);\n'
                         b'items.find(item => item.label === "unchanged");'),
        'dist/tray.js': b'tray.setContextMenu(contextMenu);',
        'dist/unchanged.dat': b'\x00\xffunchanged payload',
    }
    header = {'files': {'package.json': {}, 'dist': {'files': {
        name.removeprefix('dist/'): {} for name in entries if name.startswith('dist/')
    }}, 'external.node': {'unpacked': True, 'size': 42}, 'linked': {'link': 'dist/unchanged.dat'}}}
    return install.make_archive(header, entries)


class InstallerChecks(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        root = Path(self.temporary.name)
        self.archive = root / 'app.asar'
        self.state = root / 'state'
        self.original = archive_fixture()
        self.archive.write_bytes(self.original)
        self.patches = [patch.object(install, 'ARCHIVE', self.archive),
                        patch.object(install, 'STATE', self.state),
                        patch.object(install, 'ensure_closed')]
        for item in self.patches:
            item.start()
        self.addCleanup(self.temporary.cleanup)
        self.addCleanup(lambda: [item.stop() for item in reversed(self.patches)])

    def test_roundtrip_preserves_every_original_entry(self):
        header, entries = install.read_archive(self.original)
        rebuilt = install.make_archive(copy.deepcopy(header), entries)
        self.assertEqual(install.read_archive(rebuilt), (header, entries))
        patched_header, patched = install.read_archive(install.build(self.original))
        self.assertEqual(patched['dist/unchanged.dat'], entries['dist/unchanged.dat'])
        self.assertEqual(patched_header['files']['external.node'], header['files']['external.node'])
        self.assertEqual(patched_header['files']['linked'], header['files']['linked'])

    def test_install_repeat_update_and_restore(self):
        install.install_patch()
        first = self.archive.read_bytes()
        install.install_patch()
        self.assertEqual(first, self.archive.read_bytes())
        payload = install.saved_original(first)
        self.assertEqual(payload, self.original)
        install.restore_patch()
        self.assertEqual(self.archive.read_bytes(), self.original)
        install.restore_patch()
        self.assertEqual(self.archive.read_bytes(), self.original)

    def test_running_app_leaves_original_untouched(self):
        with patch.object(install, 'ensure_closed', side_effect=RuntimeError('running')):
            with self.assertRaisesRegex(RuntimeError, 'running'):
                install.install_patch()
        self.assertEqual(self.archive.read_bytes(), self.original)

    def test_updating_the_dictionary_uses_the_original_backup(self):
        install.install_patch()
        first = self.archive.read_bytes()
        payload_root = Path(self.temporary.name) / 'payload'
        payload_root.mkdir()
        for name in ['renderer.js', 'native.js', 'ru.json', 'overrides.json']:
            shutil.copyfile(install.HERE / name, payload_root / name)
        overrides = json.loads((payload_root / 'overrides.json').read_text('utf-8'))
        overrides['Settings'] = 'Обновлённые настройки'
        (payload_root / 'overrides.json').write_text(json.dumps(overrides), encoding='utf-8')
        with patch.object(install, 'HERE', payload_root):
            install.install_patch()
        updated = self.archive.read_bytes()
        self.assertNotEqual(first, updated)
        _, entries = install.read_archive(updated)
        self.assertEqual(entries['dist/preload.js'].count(install.MARKER.encode()), 1)
        self.assertEqual(json.loads(entries['dist/ru.json'])['Settings'], 'Обновлённые настройки')
        install.restore_patch()
        self.assertEqual(self.archive.read_bytes(), self.original)

    def test_unsupported_version_leaves_original_untouched(self):
        self.archive.write_bytes(archive_fixture('2.40.0'))
        before = self.archive.read_bytes()
        with self.assertRaisesRegex(RuntimeError, '2.40.0'):
            install.install_patch()
        self.assertEqual(self.archive.read_bytes(), before)

    def test_modified_backup_is_rejected(self):
        install.install_patch()
        current = self.archive.read_bytes()
        manifest = json.loads((self.state / 'manifest.json').read_text())
        Path(manifest['backup']).write_bytes(b'damaged')
        with self.assertRaises(RuntimeError):
            install.restore_patch()
        self.assertEqual(self.archive.read_bytes(), current)

    def test_failure_after_archive_commit_recovers_via_journal(self):
        original_write = install.atomic_write

        def fail_manifest(path, data):
            if path.name == 'manifest.json':
                raise OSError('simulated interruption')
            original_write(path, data)

        with patch.object(install, 'atomic_write', side_effect=fail_manifest):
            with self.assertRaises(OSError):
                install.install_patch()
        self.assertNotEqual(self.archive.read_bytes(), self.original)
        install.restore_patch()
        self.assertEqual(self.archive.read_bytes(), self.original)

    def test_restore_refuses_unrelated_modified_archive(self):
        install.install_patch()
        current = self.archive.read_bytes() + b'modified'
        self.archive.write_bytes(current)
        with self.assertRaises(RuntimeError):
            install.restore_patch()
        self.assertEqual(self.archive.read_bytes(), current)


if __name__ == '__main__':
    unittest.main()
