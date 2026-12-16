"""Validation and bounded I/O shared by the GUI and security regression tests."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import zipfile
import shutil
import datetime
import stat

TARGETS = ("文件", "文件夹", "文件夹空白", "桌面空白")
MAX_JSON = 4 * 1024 * 1024
MAX_MEMBER = 16 * 1024 * 1024
MAX_ARCHIVE = 64 * 1024 * 1024


def read_script_source(path):
    """Read script text without executing it or allocating unbounded input."""
    flags=os.O_RDONLY|getattr(os,'O_BINARY',0)|getattr(os,'O_NONBLOCK',0)
    with os.fdopen(os.open(path,flags),'rb') as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError('脚本必须是普通文件')
        data=stream.read(MAX_MEMBER+1)
    if len(data)>MAX_MEMBER:raise ValueError('脚本源码超过 16 MiB，已停止读取')
    try:return data.decode('utf-8'),'utf-8'
    except UnicodeDecodeError:return data.decode('gbk'),'gbk'


def text(value, name, limit=32768):
    if not isinstance(value, str) or len(value) > limit or any(ord(c) < 32 for c in value):
        raise ValueError(f"{name} 格式无效")
    return value


def script_path(value, must_exist=False):
    value = text(value, "脚本路径")
    p = Path(value)
    if not value or not p.is_absolute() or p.suffix.lower() not in (".py", ".pyw") or '"' in value:
        raise ValueError("脚本必须是绝对路径的 .py / .pyw 文件")
    if must_exist and not p.is_file():
        raise ValueError("脚本文件不存在")
    return str(p)


def registry_key(value):
    if not isinstance(value, str) or not re.fullmatch(r"PyMenu_[A-Za-z0-9_]{1,240}", value):
        raise ValueError("拒绝操作非 PyMenu 注册表键或含路径分隔符的键")
    return value


def make_key(path):
    stem = re.sub(r"[^A-Za-z0-9_]", "_", Path(path).stem)[:100]
    digest = hashlib.sha256(os.path.normcase(os.path.abspath(path)).encode()).hexdigest()[:16]
    return f"PyMenu_{stem}_{digest}"


def validate_entry(entry, must_exist=False):
    if not isinstance(entry, dict):
        raise ValueError("菜单项必须是对象")
    result = {"path": script_path(entry.get("path"), must_exist)}
    for field, default in (("label", Path(result["path"]).stem), ("emoji", ""), ("ico_path", ""), ("reg_key", "")):
        result[field] = text(entry.get(field, default), field)
    if result["ico_path"]:
        ico = Path(result["ico_path"])
        if not ico.is_absolute() or ico.suffix.lower() != ".ico" or '"' in str(ico):
            raise ValueError("图标必须是绝对路径的 .ico 文件")
    if result["reg_key"]:
        registry_key(result["reg_key"])
    targets = entry.get("targets", list(TARGETS[:3]))
    if not isinstance(targets, list) or not targets or any(t not in TARGETS for t in targets):
        raise ValueError("菜单目标无效")
    result["targets"] = list(dict.fromkeys(targets))
    if not isinstance(entry.get("enabled", True), bool):
        raise ValueError("enabled 必须是布尔值")
    result["enabled"] = entry.get("enabled", True)
    storage = entry.get("storage", "external")
    if storage not in ("external", "managed"):
        raise ValueError("无效的脚本存储方式")
    result["storage"] = storage
    if storage == "managed":
        managed_id = entry.get("managed_id", "")
        if not isinstance(managed_id, str) or not re.fullmatch(r"[0-9a-f]{32}", managed_id):
            raise ValueError("内部脚本编号无效")
        result["managed_id"] = managed_id
        result["source_path"] = script_path(entry.get("source_path"))
    return result


def read_json(path):
    with open(path, "rb") as stream:
        data = stream.read(MAX_JSON + 1)
    if len(data) > MAX_JSON:
        raise ValueError("配置超过 4 MiB 限制")
    return json.loads(data.decode("utf-8"))


def validate_config(data):
    if not isinstance(data, list) or len(data) > 5000:
        raise ValueError("配置必须是列表且不超过 5000 项")
    return [validate_entry(item) for item in data]


def config_bytes(entries):
    payload=json.dumps(validate_config(entries),ensure_ascii=False,indent=2).encode('utf-8')
    if len(payload)>MAX_JSON:raise ValueError('配置超过 4 MiB，已取消保存以保留可读取的原配置')
    return payload


def plain_path(path):
    path=Path(path).absolute()
    for item in (path,*path.parents):
        if item.is_symlink() or item.is_junction():raise ValueError('拒绝操作链接或目录链接目标：'+str(item))
    return Path(os.path.abspath(path))


def backup_file(path):
    """Unique, exclusively created backup; never follow a pre-planted .bak link."""
    source=plain_path(path)
    fd,name=tempfile.mkstemp(prefix=source.name+datetime.datetime.now().strftime('.bak_%Y%m%d_%H%M%S_'),dir=source.parent)
    try:
        with os.fdopen(fd,'wb') as output,open(source,'rb') as incoming:
            shutil.copyfileobj(incoming,output);output.flush();os.fsync(output.fileno())
        shutil.copystat(source,name,follow_symlinks=False)
    except Exception:
        os.unlink(name)
        raise
    return Path(name)


def atomic_write(path, data):
    path = plain_path(path)
    fd, temp = tempfile.mkstemp(prefix=".pymenu-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def system_exe(name):
    if name not in ("explorer.exe", "regedit.exe"):
        raise ValueError("不允许的系统程序")
    buf = ctypes.create_unicode_buffer(32768)
    size = ctypes.windll.kernel32.GetWindowsDirectoryW(buf, len(buf))
    if not size or size >= len(buf):
        raise OSError("无法定位 Windows 目录")
    path = Path(buf.value) / name
    if not path.is_file():
        raise FileNotFoundError(path)
    return str(path)


def checked_zip(archive):
    infos = archive.infolist()
    if len(infos) > 2048 or len({i.filename for i in infos}) != len(infos):
        raise ValueError("ODT 条目过多或有重名条目")
    if sum(i.file_size for i in infos) > MAX_ARCHIVE:
        raise ValueError("ODT 解压大小超过 64 MiB")
    for info in infos:
        # ODT uses stored/deflated members. Reject memory-intensive codecs.
        if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
            raise ValueError("ODT 压缩算法不受支持")
        if info.file_size > MAX_MEMBER or info.flag_bits & 1:
            raise ValueError("ODT 条目过大或已加密")
    return infos


def read_member(archive, info):
    with archive.open(info) as stream:
        data = stream.read(MAX_MEMBER + 1)
    if len(data) > MAX_MEMBER:
        raise ValueError("ODT 条目超过解压限制")
    return data
