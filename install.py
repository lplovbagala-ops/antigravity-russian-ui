"""Install or restore the Russian UI patch for Antigravity Hub 2.39.0."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
from contextlib import contextmanager


HERE = Path(__file__).resolve().parent
RESOURCES = Path(os.environ['LOCALAPPDATA']) / 'Programs/antigravity/resources'
ARCHIVE = RESOURCES / 'app.asar'
STATE = Path(os.environ['LOCALAPPDATA']) / 'Codex/AntigravityRussian'
MARKER = '// Antigravity Russian UI 2.39.0'
SUPPORTED_VERSION = '2.39.0'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_archive(data):
    if len(data) < 16 or struct.unpack_from('<I', data)[0] != 4:
        raise ValueError('Некорректный архив приложения.')
    header_size = struct.unpack_from('<I', data, 4)[0]
    json_size = struct.unpack_from('<I', data, 12)[0]
    if not 8 <= header_size < len(data) or not 0 < json_size <= header_size - 8:
        raise ValueError('Некорректный заголовок архива приложения.')
    header = json.loads(data[16:16 + json_size])
    entries = {}

    def walk(files, prefix=''):
        for name, metadata in files.items():
            path = prefix + name
            if 'files' in metadata:
                walk(metadata['files'], path + '/')
            elif 'offset' in metadata:
                start = 8 + header_size + int(metadata['offset'])
                if start < 8 + header_size or start + metadata['size'] > len(data):
                    raise ValueError('Повреждены данные архива приложения.')
                entries[path] = data[start:start + metadata['size']]

    walk(header['files'])
    return header, entries


def make_archive(header, entries):
    offset = 0
    contents = []

    def walk(files, prefix=''):
        nonlocal offset
        for name, metadata in files.items():
            path = prefix + name
            if 'files' in metadata:
                walk(metadata['files'], path + '/')
            elif not metadata.get('unpacked') and 'link' not in metadata:
                value = entries[path]
                metadata.update(size=len(value), offset=str(offset))
                block_size = metadata.get('integrity', {}).get('blockSize', 4194304)
                metadata['integrity'] = {
                    'algorithm': 'SHA256', 'hash': sha(value), 'blockSize': block_size,
                    'blocks': [sha(value[i:i + block_size]) for i in range(0, len(value), block_size)]
                }
                offset += len(value)
                contents.append(value)

    walk(header['files'])
    encoded = json.dumps(header, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    payload = struct.pack('<I', len(encoded)) + encoded
    payload += b'\x00' * (-len(payload) % 4)
    pickle_header = struct.pack('<I', len(payload)) + payload
    return struct.pack('<II', 4, len(pickle_header)) + pickle_header + b''.join(contents)


def build(data):
    header, entries = read_archive(data)
    package = json.loads(entries['package.json'])
    if package['version'] != SUPPORTED_VERSION or package.get('name') != 'antigravity':
        raise RuntimeError(f"Поддерживается Antigravity Hub {SUPPORTED_VERSION}. "
                           f"Обнаружена версия {package.get('version', '?')}.")
    preload = entries['dist/preload.js'].decode('utf-8')
    if MARKER in preload:
        raise RuntimeError('Сначала необходимо восстановить исходный архив из резервной копии.')
    dictionary = json.loads((HERE / 'ru.json').read_text('utf-8'))
    dictionary.update(json.loads((HERE / 'overrides.json').read_text('utf-8')))
    rendered = (HERE / 'renderer.js').read_text('utf-8').replace(
        '__RU_DICTIONARY__', json.dumps(dictionary, ensure_ascii=False))
    entries['dist/preload.js'] = (preload + '\n' + MARKER + '\n' + rendered).encode('utf-8')
    native = (HERE / 'native.js').read_bytes()
    entries['dist/ru-native.js'] = native
    entries['dist/ru.json'] = json.dumps(dictionary, ensure_ascii=False).encode('utf-8')
    header['files']['dist']['files']['ru-native.js'] = {}
    header['files']['dist']['files']['ru.json'] = {}

    main = entries['dist/main.js'].decode('utf-8')
    anchor = 'const electron_1 = require("electron");'
    if main.count(anchor) != 1:
        raise RuntimeError('Структура приложения отличается от поддерживаемой сборки.')
    main = main.replace(anchor, anchor + '\nrequire("./ru-native");', 1)
    entries['dist/main.js'] = main.encode('utf-8')

    menu = entries['dist/menu.js'].decode('utf-8')
    menu = menu.replace(anchor, anchor + '\nconst ru = require("./ru-native");', 1)
    for label in ('Edit', 'View'):
        menu = menu.replace(f"item.label === '{label}'", f"ru.matches(item, '{label}')")
    menu = menu.replace('item.label === submenuLabel', 'ru.matches(item, submenuLabel)')
    anchor = 'void addWslConnectMenu(menu);'
    if menu.count(anchor) != 1:
        raise RuntimeError('Структура меню отличается от поддерживаемой сборки.')
    menu = menu.replace(anchor, 'void addWslConnectMenu(menu).finally(() => {\n'
                        '        ru.localizeMenu(menu);\n'
                        '        electron_1.Menu.setApplicationMenu(menu);\n    });')
    entries['dist/menu.js'] = menu.encode('utf-8')
    tray = entries['dist/tray.js'].decode('utf-8')
    tray = tray.replace('tray.setContextMenu(contextMenu);',
                        'require("./ru-native").localizeMenu(contextMenu);\n    tray.setContextMenu(contextMenu);')
    entries['dist/tray.js'] = tray.encode('utf-8')
    result = make_archive(header, entries)
    _, checked = read_archive(result)
    if checked != entries:
        raise RuntimeError('Ошибка проверки собранного архива.')
    return result


def ensure_closed():
    result = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq Antigravity.exe', '/FO', 'CSV', '/NH'],
                            capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, check=True)
    if b'Antigravity.exe' in result.stdout:
        raise RuntimeError('Закройте Antigravity, затем нажмите кнопку ещё раз.')


def atomic_write(path, data):
    descriptor, temporary = tempfile.mkstemp(prefix=path.name + '.', dir=path.parent)
    try:
        with os.fdopen(descriptor, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


@contextmanager
def installation_lock():
    import msvcrt

    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE / 'install.lock').open('a+b') as stream:
        stream.seek(0, os.SEEK_END)
        if stream.tell() == 0:
            stream.write(b'0')
            stream.flush()
        stream.seek(0)
        try:
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as error:
            raise RuntimeError('Другой экземпляр установщика уже выполняет операцию.') from error
        try:
            yield
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def get_info():
    if not ARCHIVE.is_file():
        raise RuntimeError('Antigravity Hub не найден. Установите его для текущего пользователя.')
    _, entries = read_archive(ARCHIVE.read_bytes())
    package = json.loads(entries['package.json'])
    if package.get('name') != 'antigravity' or package.get('version') != SUPPORTED_VERSION:
        raise RuntimeError(f"Поддерживается Hub {SUPPORTED_VERSION}. "
                           f"Обнаружена версия {package.get('version', '?')}.")
    return {'version': package['version'], 'installed': MARKER.encode() in entries['dist/preload.js']}


def saved_original(data):
    digest = sha(data)
    record = STATE / f'install-{digest}.json'
    if not record.is_file():
        record = STATE / 'manifest.json'
    if not record.is_file():
        raise RuntimeError('Не найдена резервная копия установленного перевода.')
    manifest = json.loads(record.read_text('utf-8'))
    backup = Path(manifest['backup']).resolve()
    if (digest != manifest['patched_sha256'] or backup.parent != STATE.resolve()
            or Path(manifest['archive']).resolve() != ARCHIVE.resolve()):
        raise RuntimeError('Архив изменился после установки. Резервная копия ему не соответствует.')
    original = backup.read_bytes()
    if sha(original) != manifest['original_sha256']:
        raise RuntimeError('Контрольная сумма резервной копии не совпадает.')
    return original


def install_patch():
    with installation_lock():
        data = ARCHIVE.read_bytes()
        _, entries = read_archive(data)
        original = saved_original(data) if MARKER.encode() in entries['dist/preload.js'] else data
        patched = build(original)
        if patched == data:
            return 'Актуальный русский интерфейс уже установлен. Откройте Antigravity.'
        ensure_closed()
        backup = STATE / f'app-{sha(original)}.asar'
        if not backup.exists():
            atomic_write(backup, original)
        if sha(backup.read_bytes()) != sha(original):
            raise RuntimeError('Ошибка проверки резервной копии.')
        manifest = {'version': SUPPORTED_VERSION, 'archive': str(ARCHIVE), 'backup': str(backup),
                    'original_sha256': sha(original), 'patched_sha256': sha(patched)}
        encoded = json.dumps(manifest, indent=2).encode('utf-8')
        # Save an immutable recovery record before replacing the application archive.
        atomic_write(STATE / f'install-{sha(patched)}.json', encoded)
        if ARCHIVE.read_bytes() != data:
            raise RuntimeError('Файл приложения изменился во время подготовки. Повторите попытку.')
        ensure_closed()
        atomic_write(ARCHIVE, patched)
        if ARCHIVE.read_bytes() != patched:
            raise RuntimeError('Ошибка проверки установленного архива.')
        atomic_write(STATE / 'manifest.json', encoded)
        return 'Готово! Русский интерфейс установлен. Откройте Antigravity обычным ярлыком.'


def restore_patch():
    with installation_lock():
        data = ARCHIVE.read_bytes()
        _, entries = read_archive(data)
        if MARKER.encode() not in entries['dist/preload.js']:
            return 'Русификация не установлена. Восстановление не требуется.'
        original = saved_original(data)
        ensure_closed()
        if ARCHIVE.read_bytes() != data:
            raise RuntimeError('Файл приложения изменился во время подготовки.')
        atomic_write(ARCHIVE, original)
        if ARCHIVE.read_bytes() != original:
            raise RuntimeError('Ошибка проверки восстановленного архива.')
        return 'Исходный интерфейс восстановлен. Откройте Antigravity.'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--restore', action='store_true')
    mode.add_argument('--prepare', type=Path, help='Build and verify a patched archive without installing it.')
    mode.add_argument('--status', action='store_true')
    args = parser.parse_args()
    data = ARCHIVE.read_bytes()
    if args.status:
        _, entries = read_archive(data)
        print('Russian UI installed' if MARKER.encode() in entries['dist/preload.js'] else 'Original UI')
        return
    if args.prepare:
        atomic_write(args.prepare.resolve(), build(data))
        print('Patched archive built and verified.')
        return
    if args.restore:
        print(restore_patch())
    else:
        print(install_patch())


if __name__ == '__main__':
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError) as error:
        raise SystemExit(str(error))
