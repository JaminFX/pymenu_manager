"""A filesystem script library with verified copies and reversible registration."""
from pathlib import Path
import hashlib
import os
import shutil
import stat
import uuid

from security_core import script_path, validate_entry, make_key, plain_path

MAX_FILES = 4000
MAX_BYTES = 256 * 1024 * 1024
SKIP_DIRS = {'.git', '.svn', '.venv', 'venv', '__pycache__', 'node_modules', 'build', 'dist'}


class MigrationError(RuntimeError):
    pass


def _plain_path(path):
    try:return plain_path(path)
    except ValueError as error:raise MigrationError(str(error)) from error


def _digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def _copy_files(source_root, files, destination):
    total = 0
    if len(files) > MAX_FILES:
        raise MigrationError('资源文件超过 4000 个，请缩小脚本目录')
    for source in files:
        _plain_path(source)
        if not source.is_file():
            raise MigrationError(f'仅允许普通文件：{source}')
        total += source.stat().st_size
        if total > MAX_BYTES:
            raise MigrationError('脚本和资源总大小超过 256 MiB')
    total = 0
    for source in files:
        target = destination / source.relative_to(source_root)
        target.parent.mkdir(parents=True, exist_ok=True)
        flags = os.O_RDONLY | getattr(os, 'O_BINARY', 0) | getattr(os, 'O_NONBLOCK', 0)
        with os.fdopen(os.open(source, flags), 'rb') as incoming, open(target, 'xb') as outgoing:
            if not stat.S_ISREG(os.fstat(incoming.fileno()).st_mode):
                raise MigrationError(f'仅允许普通文件：{source}')
            while block := incoming.read(min(1024*1024, MAX_BYTES-total+1)):
                total += len(block)
                if total > MAX_BYTES:
                    raise MigrationError('实际复制大小超过 256 MiB')
                outgoing.write(block)
        shutil.copystat(source, target, follow_symlinks=False)
        if _digest(source) != _digest(target):
            raise MigrationError(f'复制后校验不一致：{source.name}')


class ScriptLibrary:
    def __init__(self, root):
        self.root = _plain_path(root)

    def managed_path(self, entry):
        entry = validate_entry(entry)
        if entry['storage'] != 'managed':
            raise MigrationError('该脚本尚未迁入软件内部')
        folder = _plain_path(self.root / entry['managed_id'])
        path = _plain_path(entry['path'])
        if not path.is_relative_to(folder) or path.parent != folder:
            raise MigrationError('内部脚本路径与脚本库编号不匹配')
        return folder, path

    def _discard_owned_copy(self, folder):
        # Only freshly created / explicitly owned UUID folders can be removed.
        folder = _plain_path(folder)
        if folder.parent != self.root or len(folder.name) != 32 or any(c not in '0123456789abcdef' for c in folder.name):
            raise MigrationError('拒绝清理脚本库以外的目录')
        for item in folder.rglob('*'):
            _plain_path(item)
        shutil.rmtree(folder)

    def _switch(self, old, candidate, write_registry, persist):
        """Retain the existing registry key; roll back on either commit failure."""
        if old['enabled']:
            ok, error = write_registry(candidate)
            if not ok:
                restored, recovery = write_registry(dict(old))
                raise MigrationError(f'更新菜单失败：{error}' + (f'；恢复菜单也失败：{recovery}' if not restored else '；原菜单已恢复'))
        try:
            persist(candidate)
        except Exception as error:
            recovery = []
            if old['enabled']:
                ok, msg = write_registry(dict(old))
                if not ok:
                    recovery.append('菜单恢复失败：' + msg)
            try:
                persist(dict(old))
            except Exception as restore_error:
                recovery.append('配置恢复失败：' + str(restore_error))
            raise MigrationError('保存配置失败：' + str(error) + ('；' + '；'.join(recovery) if recovery else '；原配置与菜单已恢复')) from error

    def embed(self, entry, write_registry, persist, *, move=True, include_folder=False):
        old = validate_entry(entry, must_exist=True)
        if old['storage'] == 'managed':
            raise MigrationError('该脚本已经在内部脚本库中')
        source = _plain_path(script_path(old['path'], must_exist=True))
        if source.is_relative_to(self.root):
            raise MigrationError('请使用外部脚本作为迁入来源')
        if include_folder and self.root.is_relative_to(source.parent):
            raise MigrationError('软件目录包含在脚本资源目录中，请选择仅迁入脚本文件')
        files, empty_directories = [source], []
        if include_folder:
            files = []
            for base, directories, names in os.walk(source.parent, followlinks=False):
                _plain_path(base)
                directories[:] = [d for d in directories if d.lower() not in SKIP_DIRS]
                for d in directories:
                    _plain_path(Path(base) / d)
                    empty_directories.append(Path(base) / d)
                files.extend(Path(base) / name for name in names)
                if len(files)+len(empty_directories) > MAX_FILES:
                    raise MigrationError('资源文件超过 4000 个，请缩小脚本目录')
        self.root.mkdir(parents=True, exist_ok=True)
        identifier = uuid.uuid4().hex
        folder = self.root / identifier
        folder.mkdir()
        target = folder / source.name
        try:
            for directory in empty_directories:
                (folder / directory.relative_to(source.parent)).mkdir(parents=True,exist_ok=True)
            _copy_files(source.parent, files, folder)
        except Exception:
            self._discard_owned_copy(folder)
            raise
        candidate = dict(old, path=str(target), storage='managed', managed_id=identifier,
                         source_path=str(source), reg_key=old['reg_key'] or make_key(source))
        # Keep the verified copy on a commit/rollback failure: a partially
        # updated registry must never point at a file that cleanup just deleted.
        try:
            self._switch(old, candidate, write_registry, persist)
        except Exception as error:
            raise MigrationError(f'{error}\n安全副本保留在：{folder}') from error
        warning = ''
        if move:
            try:
                _plain_path(source)
                if _digest(source) != _digest(target):
                    raise MigrationError('原脚本在迁入过程中发生变化')
                source.unlink()
            except OSError as error:
                warning = f'已导入内部副本；原文件未移除：{error}'
            except MigrationError as error:
                warning = f'已导入内部副本；{error}，原文件未移除'
        return candidate, warning

    def externalize(self, entry, destination, write_registry, persist):
        old = validate_entry(entry, must_exist=True)
        folder, source = self.managed_path(old)
        destination = _plain_path(destination)
        if not destination.is_dir() or destination.is_relative_to(self.root):
            raise MigrationError('请选择脚本库以外的现存文件夹')
        # Export into a unique subfolder, never overwrite the user's files.
        target_folder = destination / (source.stem + '_' + uuid.uuid4().hex[:12])
        target_folder.mkdir()
        files = [p for p in folder.rglob('*') if p.is_file()]
        for path in folder.rglob('*'):
            _plain_path(path)
            if path.is_dir():
                (target_folder / path.relative_to(folder)).mkdir(parents=True,exist_ok=True)
        _copy_files(folder, files, target_folder)
        candidate = {k: v for k, v in old.items() if k not in ('managed_id', 'source_path')}
        candidate.update(path=str(target_folder / source.name), storage='external')
        try:
            self._switch(old, candidate, write_registry, persist)
        except Exception as error:
            raise MigrationError(f'{error}\n导出的安全副本保留在：{target_folder}') from error
        warning = ''
        try:
            current_files=[p for p in folder.rglob('*') if p.is_file()]
            if set(current_files)!=set(files) or any(_digest(p)!=_digest(target_folder/p.relative_to(folder)) for p in current_files):
                raise MigrationError('内部资源在移出过程中发生变化')
            self._discard_owned_copy(folder)
        except OSError as error:
            warning = f'已移出；内部旧副本未清理：{error}'
        except MigrationError as error:
            warning = f'已移出；{error}，内部旧副本未清理'
        return candidate, warning
