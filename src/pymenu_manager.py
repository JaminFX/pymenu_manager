#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PyMenu Manager — Windows / macOS context actions and script library
===================
概念：JaminFX
开发：Claude (Anthropic)
"""

import os
import re
import sys
import json
import time
import ctypes
import shutil
import zipfile
import threading
import subprocess
import traceback
import tkinter as tk
from platform_bridge import UI_FONT,EMOJI_FONT
import tkinter.font as tkfont
from tkinter import ttk, filedialog, messagebox,colorchooser
from pathlib import Path
import tempfile
from xml.sax.saxutils import escape
from security_core import (validate_entry, validate_config, registry_key, make_key,
                           read_json, config_bytes, atomic_write, plain_path, backup_file, system_exe, checked_zip, read_member, script_path,read_script_source)
from script_library import ScriptLibrary, MigrationError
from script_actions import collect_scripts,register_batch,library_has_contents,recycle_library
from platform_bridge import (IS_MAC,IS_WINDOWS,FileDrop,recycle_folder,data_directory,
                             find_mac_python,valid_python,open_folder,refresh_services)
from mac_services import MacServices
from batch_dialog import BatchLoadDialog
from odt_fields import find_fields,text_blocks
from pt_years import scan_folder,year_plan,replace_years,PT_YEAR
from background_task import BackgroundTask
import appearance
try:ctypes.windll.shcore.SetProcessDpiAwareness(1)
except (OSError,AttributeError):pass
TARGET_COLORS={'文件':'#36ddff','文件夹':'#45ef8b','文件夹空白':'#d69cff','桌面空白':'#ffd04a','多类型':'#ff91ba'}
from pymenu_widgets import ActionButton, icon_label, icon_bytes, ASSETS
from pymenu_theme import (RoundedPanel, RoundedEntry, CheckButton, Scrollbar,
                          SegmentedNotebook, PopupMenu, install_scrolling, ico_photo, Tooltip, install_tooltips)
from pymenu_graphics import checkbox_png
from icon_catalog import ICON_CHOICES,ICON_GROUPS,ICON_NAMES,DEFAULT_ICON_COLOR,normalize_icon_color,colored_ico,icon_selection
from app_identity import install_app_icons,application_logo_label

try:
    import winreg
    WINREG_OK = True
except ImportError:
    WINREG_OK = False

VERSION = "v4.4.6"
MENU_TARGETS=('文件','文件夹') if IS_MAC else ('文件','文件夹','文件夹空白','桌面空白')
MAC_ICON_NOTE='图标仅用于软件列表。Mac 通过 Automator 快速操作注册菜单，无法像 Windows 右键菜单一样指定每项的自定义 ICO 图标。'

# ── 颜色 ─────────────────────────────────────────────────────────────────────
BG      = "#0f0f17"
BG2     = "#17171f"
BG3     = "#1e1e2a"
BG4     = "#252533"
BORDER  = "#2a2a3a"
BORDER2 = "#363752"
ACCENT  = "#7c5cfc"
ACCENT2 = "#5b3fd4"
ACCENT3 = "#9d7fff"
GREEN   = "#22c55e"
RED     = "#ef4444"
AMBER   = "#f59e0b"
TEAL    = "#00cfb4"
TEXT    = "#e2e0f0"
TEXT2   = "#b3aed8"
TEXT3   = "#8d89b8"
WHITE   = "#ffffff"

EMOJI_GROUPS = {
    "工具 & 开发": ["⚡","🔧","🛠","⚙️","🔨","🪛","🔩","💡","🖥","💻","🖱","⌨️","📟","🖨","📡","🔌","🔋","💾","💿","📀"],
    "文件 & 文档": ["📄","📃","📋","📁","📂","🗂","📑","📊","📈","📉","🗒","🗓","📌","📍","🖇","📎","✂️","🗃","🗄","🗑"],
    "音视频 & 媒体": ["🎬","🎵","🎶","🎤","🎧","🎸","🎹","🎺","🎻","🥁","📻","📷","📸","📹","🎥","📽","🎞","📺","📼","🔊"],
    "箭头 & 符号": ["▶️","⏩","⏭","🔁","🔄","↩️","↪️","⬆️","⬇️","➡️","⬅️","🔃","✅","❌","⭐","🌟","💫","✨","🔥","⚠️"],
    "其他常用": ["🚀","🎯","🏆","🥇","🎁","🔑","🗝","🔒","🔓","👁","🧠","💎","🌈","🧩","🎲","🃏","🪄","🔮","🧲","📡"],
}

def ui_text(text: str) -> str:
    """The pinned Python/Tk runtime supports full Unicode; no probe window."""
    return text

APP_DIR = data_directory()
ICON_DIR      = APP_DIR / "pymenu_icons"
CONFIG_FILE   = APP_DIR / "pymenu_config.json"
SETTINGS_FILE = APP_DIR / "pymenu_settings.json"
LIBRARY_DIR   = APP_DIR / "pymenu_scripts"


def persistent_lucide_icon(name,color=DEFAULT_ICON_COLOR):
    if name not in ICON_NAMES:
        raise ValueError('未知图标')
    color=normalize_icon_color(color)
    ICON_DIR.mkdir(exist_ok=True)
    suffix='' if color==DEFAULT_ICON_COLOR else '-'+color[1:]
    destination = ICON_DIR / ('lucide-' + name + suffix + '.ico')
    if not destination.exists():
        atomic_write(destination,colored_ico(name,color))
    return str(destination.resolve())

DEFAULT_SETTINGS = {
    "theme": "dark",
    "python_exe":"",
    "scripts_dir": "",     # 脚本存放位置（总文件夹）
    "prep_name":   "",     # 整理人姓名
    "review_name": "",     # 复查人姓名
    "pt_year":     "",     # 当前 PT 年份
}

def _is_real_python(path: str) -> bool:
    """排除 Windows 商店版占位符（WindowsApps 目录下的 shim）。"""
    if IS_MAC:return valid_python(path)
    p = Path(path)
    if not p.is_absolute() or not p.is_file() or p.suffix.lower() != ".exe":
        return False
    if "windowsapps" in str(p).lower():
        return False
    return True

def _find_python_exe():
    """
    打包成 EXE 后 sys.executable 指向 EXE 自身，需要找真正的 python.exe。
    优先级：sys.executable（未打包时）> 注册表 > PATH > 常见路径扫描
    """
    if IS_MAC:return find_mac_python()
    exe = sys.executable
    stem = Path(exe).stem.lower()
    # 直接跑 .py 脚本时 sys.executable 就是 python(w).exe，直接用
    if stem in ("python", "pythonw") and _is_real_python(exe):
        return exe

    # 打包后：优先从注册表找真实安装路径
    if WINREG_OK:
        for root_hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            for key_path in (
                r"SOFTWARE\Python\PythonCore",
                r"SOFTWARE\WOW6432Node\Python\PythonCore",
            ):
                try:
                    with winreg.OpenKey(root_hive, key_path) as k:
                        idx = 0
                        while True:
                            try:
                                ver = winreg.EnumKey(k, idx); idx += 1
                            except OSError:
                                break
                            try:
                                with winreg.OpenKey(k, rf"{ver}\InstallPath") as ik:
                                    path, _ = winreg.QueryValueEx(ik, "ExecutablePath")
                                    if _is_real_python(path):
                                        return path
                            except Exception:
                                pass
                except Exception:
                    pass

    # 从 PATH 里找，过滤掉占位符
    for name in ("python", "python3"):
        found = shutil.which(name)
        if found and _is_real_python(found):
            return found

    # 最后兜底：扫描用户目录下的常见安装位置
    local = Path.home() / "AppData" / "Local"
    for base in (
        local / "Programs" / "Python",   # 官方安装默认路径
        local / "Python",                 # 部分自定义安装
        Path(r"C:\Python"),               # 旧版常见路径
        Path(r"C:\Program Files\Python"), # 全局安装
    ):
        if not base.exists():
            continue
        # 找所有子目录下的 python.exe，取版本号最新的
        candidates = sorted(base.glob("Python*/python.exe"), reverse=True)
        candidates += sorted(base.glob("python.exe"))
        for p in candidates:
            if _is_real_python(str(p)):
                return str(p)

    return ""  # Fail closed: never register a relative interpreter path.

PYTHON_EXE = _find_python_exe()
REG_ROOTS   = {
    "文件":       r"*\shell",
    "文件夹":     r"Directory\shell",
    "文件夹空白": r"Directory\Background\shell",
    "桌面空白":   r"DesktopBackground\shell",
}

def open_regedit_at(sub_path, hive="HKEY_CLASSES_ROOT"):
    """
    打开注册表编辑器，并尝试用 regedit 自己的“记住上次位置”（LastKey）机制跳转过去。
    这个机制在不同 Windows 版本/环境下不一定生效（不是本软件能完全控制的），所以
    同时返回一份地址栏可直接粘贴的路径文本，作为跳转失败时的保底手动方式。
    返回 (ok, err, plain_path)：plain_path 形如 "HKEY_CLASSES_ROOT\\*\\shell"，
    可以直接粘贴进注册表编辑器顶部地址栏（Ctrl+L 或点一下地址栏）、回车跳转。
    """
    plain_path = f"{hive}\\{sub_path}"
    if not WINREG_OK:
        return False, "winreg 不可用（非 Windows 环境）", plain_path
    try:
        last_key_path = f"Computer\\{plain_path}"
        key = winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Applets\Regedit",
            0, winreg.KEY_WRITE)
        winreg.SetValueEx(key, "LastKey", 0, winreg.REG_SZ, last_key_path)
        winreg.CloseKey(key)
        subprocess.Popen([system_exe("regedit.exe")], cwd=str(Path(system_exe("regedit.exe")).parent))
        return True, "", plain_path
    except Exception as e:
        return False, str(e), plain_path

def auto_navigate_regedit(timeout=6.0):
    """
    尽力而为的界面自动化：等注册表编辑器窗口出现 → 把它切到前台 → 模拟按
    Ctrl+L 聚焦顶部地址栏 → Ctrl+V 粘贴（剪贴板需要提前放好目标路径）→ 回车跳转。
    这一步全靠 Windows 的窗口查找/前台切换/模拟按键，跟具体系统版本、窗口是否
    被其他程序抢占前台等因素有关，不保证一定成功；失败就静默放弃，不抛异常，
    调用方仍应该保留“剪贴板已经复制好路径，可以手动粘贴”这个兜底说明。
    """
    if not WINREG_OK:
        return False
    try:
        user32 = ctypes.windll.user32
        hwnd = 0
        end = time.time() + timeout
        while time.time() < end:
            hwnd = user32.FindWindowW("RegEdit_RegEdit", None)
            if hwnd:
                break
            time.sleep(0.15)
        if not hwnd:
            return False

        SW_RESTORE = 9
        user32.ShowWindow(hwnd, SW_RESTORE)
        user32.SetForegroundWindow(hwnd)
        time.sleep(0.35)

        VK_CONTROL, VK_L, VK_V, VK_RETURN = 0x11, 0x4C, 0x56, 0x0D
        KEYEVENTF_KEYUP = 0x0002

        def press(vk):
            user32.keybd_event(VK_CONTROL, 0, 0, 0)
            user32.keybd_event(vk, 0, 0, 0)
            user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)
            user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)

        press(VK_L)                       # Ctrl+L：聚焦地址栏
        time.sleep(0.25)
        press(VK_V)                       # Ctrl+V：粘贴剪贴板里的目标路径
        time.sleep(0.25)
        user32.keybd_event(VK_RETURN, 0, 0, 0)
        user32.keybd_event(VK_RETURN, 0, KEYEVENTF_KEYUP, 0)
        return True
    except Exception:
        return False

# ── 管理员 ────────────────────────────────────────────────────────────────────

def is_admin():
    if IS_MAC:return True  # Current-user Services require no elevation.
    try: return ctypes.windll.shell32.IsUserAnAdmin()
    except: return False

def rerun_as_admin():
    if IS_MAC:return
    args = [] if getattr(sys, "frozen", False) else [os.path.abspath(sys.argv[0])]
    result = ctypes.windll.shell32.ShellExecuteW(
        None, "runas", sys.executable, subprocess.list2cmdline(args), str(APP_DIR), 1)
    if result <= 32:
        raise OSError("管理员授权已取消或启动失败")

# ── 注册表 ────────────────────────────────────────────────────────────────────

def make_reg_key(path):
    return make_key(path)

def add_to_registry(entry):
    if IS_MAC:
        try:
            validated=validate_entry(entry,must_exist=True)
            if validated['storage']=='managed':ScriptLibrary(LIBRARY_DIR).managed_path(validated)
            interpreter=load_settings().get('python_exe') or PYTHON_EXE
            if not valid_python(interpreter):raise ValueError('请先在设置中选择已安装的 Python 3 解释器')
            entry.update(validated)
            result=MacServices().install(entry,interpreter)
            _queue_services_refresh()
            return result
        except (OSError,ValueError,TypeError,MigrationError) as error:return False,str(error)
    if not WINREG_OK: return False, "winreg 不可用"
    try:
        validated = validate_entry(entry, must_exist=True)
        if validated['storage'] == 'managed':
            ScriptLibrary(LIBRARY_DIR).managed_path(validated)
        if not PYTHON_EXE or not _is_real_python(PYTHON_EXE):
            raise ValueError("未找到真实 Python，请安装 Python 后重新启动")
        entry.update(validated)
    except (ValueError, TypeError, MigrationError) as e:
        return False, str(e)
    key_name = entry.get("reg_key") or make_reg_key(entry["path"])
    entry["reg_key"] = key_name
    targets = entry.get("targets", ["文件", "文件夹", "文件夹空白"])
    ico     = entry.get("ico_path", "")
    emoji   = entry.get("emoji", "")

    # 自定义 .ico 优先，否则用 python.exe 图标（emoji 只显示在菜单名文字里）
    icon_path = ico if ico and Path(ico).exists() else PYTHON_EXE

    try:
        for t in targets:
            mp = f"{REG_ROOTS[t]}\\{key_name}"
            with winreg.CreateKeyEx(winreg.HKEY_CLASSES_ROOT, mp, 0, winreg.KEY_WRITE) as k:
                l = entry.get("label", "")
                display = f"{emoji} {l}".strip() if emoji else l
                winreg.SetValueEx(k, "", 0, winreg.REG_SZ, display)
                winreg.SetValueEx(k, "Icon", 0, winreg.REG_SZ, icon_path)
            with winreg.CreateKeyEx(winreg.HKEY_CLASSES_ROOT,
                                    f"{mp}\\command", 0, winreg.KEY_WRITE) as k:
                arg = '"%V"' if t in ("桌面空白", "文件夹空白") else '"%1"'
                winreg.SetValueEx(k, "", 0, winreg.REG_SZ,
                                  f'"{PYTHON_EXE}" "{entry["path"]}" {arg}')
        return True, ""
    except PermissionError: return False, "权限不足，请以管理员身份运行"
    except Exception as e: return False, str(e)

def remove_from_registry(entry):
    if IS_MAC:
        try:
            result=MacServices().remove(entry);_queue_services_refresh();return result
        except (OSError,ValueError,TypeError) as error:return False,str(error)
    if not WINREG_OK: return False, "winreg 不可用"
    key_name = entry.get("reg_key", "")
    if not key_name: return True, ""
    try:
        registry_key(key_name)
        validate_entry(entry)
    except (ValueError, TypeError) as e:
        return False, str(e)
    def del_tree(hive, path):
        try:
            with winreg.OpenKey(hive, path, 0, winreg.KEY_READ | winreg.KEY_WRITE) as k:
                while True:
                    try:
                        child = winreg.EnumKey(k, 0)
                    except OSError as e:
                        if e.winerror == 259:  # ERROR_NO_MORE_ITEMS only
                            break
                        raise
                    del_tree(hive, f"{path}\\{child}")
            winreg.DeleteKey(hive, path)
        except FileNotFoundError: pass
    try:
        for t in entry.get("targets", ["文件", "文件夹", "文件夹空白"]):
            del_tree(winreg.HKEY_CLASSES_ROOT, f"{REG_ROOTS[t]}\\{key_name}")
        return True, ""
    except PermissionError: return False, "权限不足"
    except Exception as e: return False, str(e)

def check_registry_exists(entry):
    if IS_MAC:return MacServices().exists(entry)
    if not WINREG_OK: return False
    k = entry.get("reg_key", "")
    if not k: return False
    try:
        registry_key(k)
        validate_entry(entry)
    except (ValueError, TypeError):
        return False
    targets = entry.get("targets", ["文件", "文件夹", "文件夹空白"])
    for t in targets:
        root = REG_ROOTS.get(t)
        if not root: continue
        try:
            with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, f"{root}\\{k}"):
                return True
        except FileNotFoundError:
            continue
    return False

# ── 配置 ─────────────────────────────────────────────────────────────────────

_services_refresh_job=None
def _queue_services_refresh():
    global _services_refresh_job
    root=tk._default_root
    def refresh():
        global _services_refresh_job
        _services_refresh_job=None
        try:refresh_services()
        except (OSError,AttributeError):pass
    if root is None:refresh()
    elif _services_refresh_job is None:_services_refresh_job=root.after_idle(refresh)

def load_config():
    if CONFIG_FILE.exists():
        try:
            return validate_config(read_json(CONFIG_FILE))
        except Exception as e:
            raise ValueError("配置无效，已停止启动以保留原文件：" + str(e)) from e
    return []

def save_config(entries, strict=False):
    try:
        atomic_write(CONFIG_FILE,config_bytes(entries))
        return True
    except Exception as e:
        if strict:
            raise
        print(f"保存失败: {e}")
        return False

# ── 设置读写 ──────────────────────────────────────────────────────────────────

def load_settings():
    if SETTINGS_FILE.exists():
        try:
            data = read_json(SETTINGS_FILE)
            if not isinstance(data, dict) or any(not isinstance(data.get(k, ""), str) for k in DEFAULT_SETTINGS):
                raise ValueError("设置格式无效")
            s = dict(DEFAULT_SETTINGS)
            s.update({k: data[k] for k in DEFAULT_SETTINGS if k in data})
            if s["theme"] not in ("dark","light","system"):s["theme"]="dark"
            return s
        except Exception:
            pass
    return dict(DEFAULT_SETTINGS)

_settings_executor=None


def save_settings(settings,wait=True):
    global _settings_executor
    if _settings_executor is None:
        from concurrent.futures import ThreadPoolExecutor
        _settings_executor=ThreadPoolExecutor(max_workers=1,thread_name_prefix='pymenu-settings')
    # Capture path and serialized data now. One writer preserves ordering when
    # a later settings dialog saves while a theme preference is still pending.
    future=_settings_executor.submit(atomic_write,SETTINGS_FILE,json.dumps(settings,ensure_ascii=False,indent=2).encode('utf-8'))
    if wait:
        try:future.result()
        except Exception as error:print(f'设置保存失败: {error}')
    return future

# ── 扫描：template.odt 与内容包含 PT 年份的脚本 ────────────────────────────────────

# odt 里两种“整理人/复查人”字段的标签文本
ODT_LABELS = {
    "prep":   ["工程整理人：", "工程整理人:", "整理工程人员签字：", "整理工程人员签字:"],
    "review": ["工程复查人：", "工程复查人:", "复查工程人员签字：", "复查工程人员签字:"],
}
# 用来从“干净”字段（不带日期）里提取姓名的标签——只有这两个字段的姓名后面
# 干干净净没有日期，可以安全提取；提取出的姓名再拿去对签字字段做全局文本替换
ODT_CLEAN_LABELS = {
    "prep":   ["工程整理人：", "工程整理人:"],
    "review": ["工程复查人：", "工程复查人:"],
}

def scan_scripts_dir(folder,cancel=None,templates=True):
    return scan_folder(folder,cancel=cancel,templates=templates)


def _read_odt_content_xml(odt_path):
    """读出 odt（zip 包）里 content.xml 的文本内容。"""
    with zipfile.ZipFile(odt_path, "r") as z:
        checked_zip(z)
        return read_member(z, z.getinfo("content.xml")).decode("utf-8")

def _write_odt_content_xml(odt_path, new_xml_text):
    """
    把修改后的 content.xml 写回 odt：逐个拷贝原 zip 里的所有条目，
    只替换 content.xml 的内容，其余文件（含 mimetype 的存储方式）原样保留，
    避免破坏 ODF 压缩包结构。
    """
    odt_path = plain_path(odt_path)
    fd, tmp_path = tempfile.mkstemp(prefix=".pymenu-odt-", dir=odt_path.parent)
    try:
        with os.fdopen(fd, "w+b") as output:
            with zipfile.ZipFile(odt_path, "r") as zin, zipfile.ZipFile(output, "w") as zout:
                for info in checked_zip(zin):
                    data = new_xml_text.encode("utf-8") if info.filename == "content.xml" else read_member(zin, info)
                    if len(data) > 16 * 1024 * 1024:
                        raise ValueError("ODT 内容过大")
                    zout.writestr(info, data, compress_type=info.compress_type)
            output.flush()
            os.fsync(output.fileno())
        os.replace(tmp_path, odt_path)
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)


def extract_odt_names(odt_path):
    try:
        fields=find_fields(_read_odt_content_xml(odt_path),ODT_CLEAN_LABELS)
        return tuple(fields[role][1] if fields[role] else '' for role in ('prep','review'))
    except (OSError,ValueError,zipfile.BadZipFile):
        return '', ''
    except Exception:
        return '', ''


def extract_odt_display_info(odt_path):
    try:
        return find_fields(_read_odt_content_xml(odt_path),ODT_LABELS)
    except Exception:
        return {'prep':None,'review':None,'_text':'','_error':'模板内容读取失败或 XML 格式不受支持'}


def replace_odt_names(odt_path, name_map, backup=True):
    """
    对一个 odt 文件做姓名替换。name_map 形如 {"旧整理人姓名": "新整理人姓名", ...}
    仅对 content.xml 做「旧姓名文本 -> 新姓名文本」的全局精确替换，不改任何其他内容
    （日期等字段因为不在替换范围内，原样保留）。
    返回 (ok, msg, 替换次数)
    """
    name_map = {k: v for k, v in name_map.items() if k and v and k != v}
    if not name_map:
        return True, "无需修改（姓名未变化）", 0
    try:
        odt_path=plain_path(odt_path)
        xml_text = _read_odt_content_xml(odt_path)
        total = 0
        for old, new in name_map.items():
            cnt = xml_text.count(old)
            if cnt:
                xml_text = xml_text.replace(old, escape(new))
                total += cnt
        if total:
            if backup:backup_file(odt_path)
            _write_odt_content_xml(odt_path, xml_text)
        return True, "", total
    except Exception as e:
        return False, str(e), 0

def extract_pt_year(py_path):
    try:
        text,_=read_script_source(py_path)
        match=PT_YEAR.search(text)
        return match[1] if match else ''
    except (OSError,ValueError,UnicodeError):return ''


def replace_pt_year(py_path,old_year,new_year,backup=True):
    if not old_year or not new_year or old_year==new_year:return True,'无需修改',0
    return replace_years(py_path,new_year,old_year=old_year,backup=backup)


# ── 导出 / 导入 ───────────────────────────────────────────────────────────────

def export_config(entries, parent_win):
    """将当前所有菜单项导出为 JSON 文件，供跨版本迁移使用。"""
    path = filedialog.asksaveasfilename(
        parent=parent_win,
        title="导出配置",
        defaultextension=".json",
        initialfile="pymenu_backup.json",
        filetypes=[("JSON 备份", "*.json"), ("所有文件", "*.*")])
    if not path:
        return False, "已取消"
    try:
        atomic_write(path,config_bytes(entries))
        return True, path
    except Exception as e:
        return False, str(e)

def import_config(parent_win, existing_entries):
    """
    从 JSON 文件导入菜单项。
    - 路径存在：直接注册
    - 路径不存在：收集所有失效项，统一弹出批量修复窗口
    返回 (imported_list, skipped_list)
    """
    path = filedialog.askopenfilename(
        parent=parent_win,
        title="导入配置",
        filetypes=[("JSON 备份", "*.json"), ("所有文件", "*.*")])
    if not path:
        return None, None

    try:
        data = validate_config(read_json(path))
    except Exception as e:
        messagebox.showerror("导入失败", f"文件读取失败：\n{e}", parent=parent_win)
        return None, None

    remote=list(dict.fromkeys(value for item in data for field in ('path','ico_path','source_path')
                              if (value:=item.get(field,'')) and Path(value).drive.startswith('\\\\')))
    if remote and not messagebox.askyesno('配置包含网络路径',
            '此配置包含下列网络/设备路径。检查文件或预览图标可能连接远程共享，'
            '请确认路径及来源可信后再继续：\n\n'+'\n'.join(remote[:15]),
            parent=parent_win,default='no'):
        return None,None

    if not isinstance(data, list):
        messagebox.showerror("导入失败", "文件格式不正确，应为列表结构", parent=parent_win)
        return None, None

    existing_paths = {e["path"] for e in existing_entries}
    ok_items    = []   # 路径有效，直接导入
    broken_items = []  # 路径失效，需要修复

    for item in data:
        if not isinstance(item, dict) or "path" not in item:
            continue
        if item["path"] in existing_paths:
            continue
        if Path(item["path"]).exists():
            ok_items.append(item)
            existing_paths.add(item["path"])
        else:
            broken_items.append(item)

    # 有失效路径 → 统一弹出批量修复窗口
    if broken_items:
        dlg = _BatchPathFixDialog(parent_win, broken_items)
        parent_win.wait_window(dlg)
        # dlg.results: {idx: new_path or None(跳过)}
        for i, item in enumerate(broken_items):
            new_path = dlg.results.get(i)
            if new_path:
                item["path"] = new_path
                item["reg_key"] = ""
                ok_items.append(item)
                existing_paths.add(new_path)
            # else: 跳过，不加入

    skipped = [it.get("label", Path(it["path"]).name)
               for it in broken_items
               if dlg.results.get(broken_items.index(it)) is None] if broken_items else []

    for item in ok_items:
        item["reg_key"] = ""

    if ok_items and not messagebox.askyesno(
            "确认导入脚本菜单", "以下脚本将在你使用右键菜单时执行，请确认它们来自可信来源：\n\n" +
            "\n".join(item["path"] for item in ok_items), parent=parent_win):
        return None, None
    return ok_items, skipped


class _BatchPathFixDialog(tk.Toplevel):
    """
    批量路径修复窗口：一次显示所有失效脚本，支持：
      - 扫描文件夹：自动按文件名匹配
      - 每行手动浏览指定
      - 跳过单行 / 全部跳过
    """
    def __init__(self, parent, broken_items, context="import"):
        super().__init__(parent)
        self.title("路径修复")
        self.configure(bg=BG2)
        self.resizable(True, True)
        self.grab_set()
        self.broken = broken_items          # list of entry dicts
        self.results = {}                   # {idx: new_path or None}
        self.row_vars = []                  # list of (StringVar, Label_status)

        n = len(broken_items)
        w = 680; h = min(160 + n * 68 + 80, 680)
        self.update_idletasks()
        px = parent.winfo_x() + (parent.winfo_width()  - w) // 2
        py = parent.winfo_y() + (parent.winfo_height() - h) // 2
        self.geometry(f"{w}x{h}+{px}+{py}")
        self.minsize(580, 300)

        # ── 顶部色条 + 标题 ──
        tk.Frame(self, bg=AMBER, height=3).pack(fill="x")
        hdr = tk.Frame(self, bg=BG2); hdr.pack(fill="x", padx=20, pady=(14, 6))
        hdr_text = (f"发现 {n} 个脚本路径已失效" if context == "import" else
                    f"以下 {n} 个脚本的文件已找不到（可能被移动或改名）")
        tk.Label(hdr, text=hdr_text,
                 bg=BG2, fg=TEXT, font=(UI_FONT, 10, "bold")).pack(side="left")

        # ── 扫描文件夹区 ──
        scan_f = tk.Frame(self, bg=BG3); scan_f.pack(fill="x", padx=20, pady=(0, 10))
        tk.Label(scan_f, text="📂 扫描文件夹自动匹配同名脚本：",
                 bg=BG3, fg=TEXT2, font=(UI_FONT, 8)).pack(side="left", padx=(10, 6), pady=8)
        ActionButton(scan_f, text="选择文件夹扫描",
                  command=self._scan_folder,
                  bg=ACCENT2, fg=WHITE, relief="flat",
                  font=(UI_FONT, 8, "bold"),
                  padx=10, pady=4, cursor="hand2").pack(side="left")
        self.scan_lbl = tk.Label(scan_f, text="", bg=BG3, fg=GREEN,
                                 font=(UI_FONT, 8))
        self.scan_lbl.pack(side="left", padx=10)

        # ── 底部按钮（先 pack，确保始终可见）──
        bf = tk.Frame(self, bg=BG2); bf.pack(side="bottom", fill="x", padx=20, pady=(4, 14))
        tk.Frame(self, bg=BORDER, height=1).pack(side="bottom", fill="x")
        ActionButton(bf, text="全部跳过", command=self._skip_all,
                  bg=BG3, fg=TEXT2, relief="flat",
                  font=(UI_FONT, 9),
                  padx=14, pady=6, cursor="hand2").pack(side="left")
        confirm_text = "✅  确认导入" if context == "import" else "✅  确认重新定位"
        ActionButton(bf, text=confirm_text, command=self._confirm,
                  bg=ACCENT2, fg=WHITE, relief="flat",
                  font=(UI_FONT, 9, "bold"),
                  padx=20, pady=6, cursor="hand2").pack(side="right")

        # ── 滚动列表区（后 pack，fill+expand 占满剩余空间）──
        canvas_wrap = tk.Frame(self, bg=BG2)
        canvas_wrap.pack(fill="both", expand=True, padx=20, pady=(0, 4))

        canvas = tk.Canvas(canvas_wrap, bg=BG2, highlightthickness=0)
        scrollbar = Scrollbar(canvas_wrap, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        self.rows_frame = tk.Frame(canvas, bg=BG2)
        canvas_win = canvas.create_window((0, 0), window=self.rows_frame, anchor="nw")

        def _on_resize(e):
            canvas.itemconfig(canvas_win, width=e.width)
        canvas.bind("<Configure>", _on_resize)
        self.rows_frame.bind("<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all")))

        install_scrolling(self)

        # ── 每行构建 ──
        for i, item in enumerate(broken_items):
            self._build_row(i, item)

    def _build_row(self, i, item):
        label = item.get("label", "未命名")
        old_path = item["path"]

        row = tk.Frame(self.rows_frame, bg=BG3, pady=0)
        row.pack(fill="x", pady=(0, 4))
        tk.Frame(row, bg=BORDER, height=1).pack(fill="x") if i > 0 else None

        # 脚本名 + 原路径
        info = tk.Frame(row, bg=BG3); info.pack(fill="x", padx=10, pady=(8, 2))
        tk.Label(info, text=f"· {label}",
                 bg=BG3, fg=TEXT, font=(UI_FONT, 9, "bold")).pack(side="left")
        # 状态标签（匹配成功时变绿）
        status_lbl = tk.Label(info, text="❌ 路径失效",
                              bg=BG3, fg=RED, font=(UI_FONT, 8))
        status_lbl.pack(side="right")

        tk.Label(row, text=old_path,
                 bg=BG3, fg=TEXT3, font=("Consolas", 7),
                 anchor="w").pack(fill="x", padx=10, pady=(0, 4))

        # 输入框 + 浏览 + 跳过
        pf = tk.Frame(row, bg=BG3); pf.pack(fill="x", padx=10, pady=(0, 8))
        var = tk.StringVar()
        entry_w = RoundedEntry(pf, textvariable=var,
                           bg=BG4, fg=TEXT, insertbackground=TEXT,
                           relief="flat", font=("Consolas", 8),
                           highlightthickness=1, highlightbackground=BORDER,
                           highlightcolor=ACCENT)
        entry_w.pack(side="left", fill="x", expand=True)

        def _browse(v=var, lbl=status_lbl):
            p = filedialog.askopenfilename(
                title="重新选择脚本",
                filetypes=[("Python 脚本", "*.py"), ("所有文件", "*.*")])
            if p:
                v.set(p)
                lbl.config(text="✅ 已指定", fg=GREEN)

        def _skip_row(idx=i, lbl=status_lbl, v=var):
            v.set("")
            lbl.config(text="⏭ 已跳过", fg=TEXT3)

        ActionButton(pf, text="浏览", command=_browse,
                  bg=BG4, fg=TEXT2, relief="flat",
                  font=(UI_FONT, 8),
                  padx=8, pady=3, cursor="hand2").pack(side="left", padx=(6, 4))
        ActionButton(pf, text="跳过", command=_skip_row,
                  bg=BG4, fg=TEXT3, relief="flat",
                  font=(UI_FONT, 8),
                  padx=8, pady=3, cursor="hand2").pack(side="left")

        self.row_vars.append((var, status_lbl))

    def _scan_folder(self):
        folder = filedialog.askdirectory(title="选择要扫描的文件夹")
        if not folder:
            return
        # 递归扫描所有 .py 文件，建立 文件名→路径 映射
        py_map = {}
        for p in Path(folder).rglob("*.py"):
            py_map.setdefault(p.name.lower(), []).append(str(p))

        matched = 0
        for i, item in enumerate(self.broken):
            orig_name = Path(item["path"]).name.lower()
            if orig_name in py_map and len(py_map[orig_name]) == 1:
                var, lbl = self.row_vars[i]
                var.set(py_map[orig_name][0])
                lbl.config(text="✅ 自动匹配", fg=GREEN)
                matched += 1

        self.scan_lbl.config(
            text=f"匹配到 {matched} / {len(self.broken)} 个" if matched
            else "未找到同名脚本")

    def _skip_all(self):
        for var, lbl in self.row_vars:
            var.set("")
            lbl.config(text="⏭ 已跳过", fg=TEXT3)

    def _confirm(self):
        for i, (var, lbl) in enumerate(self.row_vars):
            p = var.get().strip()
            if p and Path(p).exists():
                self.results[i] = p
            else:
                self.results[i] = None   # 跳过
        self.destroy()



# ── 关于弹窗 ──────────────────────────────────────────────────────────────────

def show_about(parent):
    from about_dialog import AboutDialog
    return AboutDialog(parent,VERSION,PYTHON_EXE,APP_DIR,CONFIG_FILE,LIBRARY_DIR)

# ── 图标选择弹窗 ──────────────────────────────────────────────────────────────

class IconPickerDialog(tk.Toplevel):
    def __init__(self, parent, cur_emoji="", cur_ico=""):
        super().__init__(parent)
        self.withdraw()
        self.title("选择图标")
        self.configure(bg=BG2)
        self.resizable(True, True)
        self.result    = None
        self.sel_emoji = tk.StringVar(value=cur_emoji)
        self.ico_var   = tk.StringVar(value=cur_ico)
        self._selected_lucide,initial_color=icon_selection(cur_ico)
        self.icon_color=tk.StringVar(value=initial_color)
        self._wrapping_labels=[]
        self._build()
        self.bind('<Configure>',self._resize_content,add='+')
        install_scrolling(self)
        install_tooltips(self)
        self._upd_prev()
        self.update_idletasks()
        max_w=max(1,self.winfo_screenwidth()-48)
        max_h=max(1,self.winfo_screenheight()-100)
        w=min(640,max_w)
        h=min(570 if IS_MAC else 520,max_h)
        self.minsize(min(560,max_w),min(520 if IS_MAC else 480,max_h))
        self.geometry(f'{w}x{h}')
        from window_position import place_popup
        place_popup(self,parent.winfo_rootx()+(parent.winfo_width()-w)//2,
                    parent.winfo_rooty()+(parent.winfo_height()-h)//2)
        self.grab_set()

    def _resize_content(self,event):
        if event.widget!=self:return
        if IS_MAC:return  # Mac notices wrap against their own allocated width.
        for label in self._wrapping_labels:
            label.configure(wraplength=max(100,event.width-80))

    def _build(self):
        tk.Frame(self, bg=ACCENT, height=3).pack(fill="x")
        tk.Label(self, text="选择列表图标（Mac）" if IS_MAC else "选择右键菜单图标",
                 bg=BG2, fg=TEXT,
                 font=(UI_FONT, 13, "bold")).pack(anchor="w", padx=20, pady=(14, 6))
        if IS_MAC:
            note=tk.Label(self,text='所选图标仅用于软件内列表。\nFinder「快速操作」菜单由 Automator 注册，不支持为每一项设置图标。',bg=BG2,fg=TEXT2,font=(UI_FONT,9),
                          wraplength=540,justify='left',anchor='w')
            note.pack(fill='x',padx=20,pady=(0,10))
            def wrap_notice(event):
                width=max(120,event.width-4)
                if int(note.cget('wraplength'))!=width:note.configure(wraplength=width)
            note.bind('<Configure>',wrap_notice,add='+')
            self._wrapping_labels.append(note)

        # 预览区
        pf = RoundedPanel(self, bg=BG3)
        pf.pack(fill="x", padx=20, pady=(0, 10))
        tk.Label(pf, text="预览：", bg=BG3, fg=TEXT2,
                 font=(UI_FONT, 8)).pack(side="left", padx=(12, 6), pady=8)
        self.prev_lbl = tk.Label(pf, text=self._prev_txt(),
                                 bg=BG3, fg=TEXT,
                                 font=(UI_FONT, 11))
        ActionButton(pf, text="✕ 清除", command=self._clear,
                  bg=BG4, fg=TEXT3, relief="flat",
                  font=(UI_FONT, 8),
                  padx=8, pady=2, cursor="hand2").pack(side="right", padx=12)
        self.prev_lbl.pack(side='left',fill='x',expand=True,pady=8)

        # 底部按钮先 pack（防止被 Notebook expand 挤出去）
        bb = tk.Frame(self, bg=BG2)
        bb.pack(fill="x", side="bottom", padx=20, pady=14)
        tk.Frame(self, bg=BORDER, height=1).pack(fill="x", side="bottom")
        ActionButton(bb, text="取消", command=self.destroy,
                  bg=BG4, fg=TEXT2, relief="flat",
                  font=(UI_FONT, 9),
                  padx=18, pady=7, cursor="hand2").pack(side="right", padx=(6, 0))
        ActionButton(bb, text="✅  确认使用", command=self._confirm,
                  bg=ACCENT2, fg=WHITE, relief="flat",
                  font=(UI_FONT, 9, "bold"),
                  padx=18, pady=7, cursor="hand2").pack(side="right")

        # Notebook
        style = ttk.Style()
        style.configure("IP.TNotebook", background=BG2, borderwidth=0,bordercolor=BORDER,lightcolor=BG2,darkcolor=BG2)
        style.configure("IP.TNotebook.Tab", background=BG3, foreground=TEXT2,
                        padding=[16, 7], font=(UI_FONT, 9))
        style.map("IP.TNotebook.Tab",
                  background=[("selected", BG2)],
                  foreground=[("selected", TEXT)])
        style.configure('IP.TNotebook.Tab',bordercolor=BORDER,lightcolor=BG4,darkcolor=BG4)
        nb = SegmentedNotebook(self, style="IP.TNotebook")
        self.notebook=nb
        nb.pack(fill="both", expand=True, padx=20, pady=(0, 8))
        linear = tk.Frame(nb,bg=BG2);nb.add(linear,text='  Lucide 线性图标  ')
        self._build_lucide(linear)
        t1 = tk.Frame(nb, bg=BG2); nb.add(t1, text="  内置表情图标  ",builder=lambda:self._build_emoji(t1))
        t2 = tk.Frame(nb, bg=BG2); nb.add(t2, text="  自定义 .ico 文件  ",builder=lambda:self._build_ico(t2))
        if self.sel_emoji.get():nb.select(1)
        elif self.ico_var.get() and not Path(self.ico_var.get()).stem.startswith('lucide-'):nb.select(2)

    def _build_lucide(self,parent):
        if not IS_MAC:
            note=tk.Label(parent,text='统一的线性图标，右键菜单也可使用。',bg=BG2,fg=TEXT3,
                          font=(UI_FONT,9),wraplength=520,justify='left',anchor='w')
            note.pack(fill='x',padx=14,pady=12)
            self._wrapping_labels.append(note)
        filters=tk.Frame(parent,bg=BG2);filters.pack(fill='x',padx=12,pady=(0,6))
        self.icon_search=tk.StringVar()
        RoundedEntry(filters,textvariable=self.icon_search,placeholder='搜索名称…',bg=BG3,fg=TEXT,
                     insertbackground=TEXT,font=(UI_FONT,9),width=14).pack(side='left',fill='x',expand=True,padx=(0,8))
        self.icon_group=tk.StringVar(value='全部')
        self.group_picker=ttk.Combobox(filters,textvariable=self.icon_group,values=['全部',*ICON_GROUPS],state='readonly',width=14)
        self.group_picker.pack(side='right')
        self.group_picker.bind('<<ComboboxSelected>>',self._filter_icons)
        colors=tk.Frame(parent,bg=BG2);colors.pack(fill='x',padx=12,pady=(0,6))
        tk.Label(colors,text='图标颜色',bg=BG2,fg=TEXT2,font=(UI_FONT,9)).pack(side='left',padx=(0,6))
        self.color_swatch=tk.Label(colors,bg=self.icon_color.get(),width=2,relief='flat');self.color_swatch.pack(side='left',padx=(0,6))
        self.color_swatch.tk.call(self.color_swatch._w,'configure','-background',self.icon_color.get())
        RoundedEntry(colors,textvariable=self.icon_color,bg=BG3,fg=TEXT,insertbackground=TEXT,
                     width=8,font=(UI_FONT,9)).pack(side='left',padx=(0,6))
        ActionButton(colors,text='应用',command=self._apply_icon_color,bg=BG3,fg=TEXT2,minwidth=48,padx=8).pack(side='left',padx=(0,6))
        ActionButton(colors,text='选颜色…',command=self._choose_icon_color,bg=BG3,fg=TEXT2,minwidth=70,padx=8).pack(side='left')
        self.icon_count_label=tk.Label(parent,text='',bg=BG2,fg=TEXT3,font=(UI_FONT,8),anchor='w')
        self.icon_count_label.pack(fill='x',padx=14,pady=(0,3))
        wrap=tk.Frame(parent,bg=BG2);wrap.pack(fill='both',expand=True,padx=12)
        canvas=tk.Canvas(wrap,bg=BG2,highlightthickness=0,bd=0,yscrollincrement=18)
        scrollbar=Scrollbar(wrap,command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side='right',fill='y',padx=(4,0));canvas.pack(side='left',fill='both',expand=True)
        grid=tk.Frame(canvas,bg=BG2)
        slot=canvas.create_window(0,0,window=grid,anchor='nw')
        canvas.bind('<Configure>',lambda event:canvas.itemconfigure(slot,width=event.width))
        grid.bind('<Configure>',lambda event:canvas.configure(scrollregion=canvas.bbox('all')))
        self.lucide_canvas=canvas
        self._lucide_grid=grid
        self._lucide_photos=[]
        self._lucide_buttons={}
        for index,(name,label) in enumerate(ICON_CHOICES):
            photo=tk.PhotoImage(master=self,data=icon_bytes(name,28,self.icon_color.get(),literal=True),format='png')
            self._lucide_photos.append(photo)
            button=ActionButton(grid,text=label,image=photo,compound='top',bg=BG3,fg=TEXT2,relief='flat',
                      activebackground=BG4,padx=12,pady=5,font=(UI_FONT,9),
                      command=lambda n=name:self._select_lucide(n))
            button.grid(row=index//4,column=index%4,sticky='nsew',padx=4,pady=4)
            self._lucide_buttons[name]=button
        for column in range(4):grid.columnconfigure(column,weight=1)
        self._painted_icon_color=self.icon_color.get()
        self._search_icon_trace=self.icon_search.trace_add('write',self._filter_icons)
        self.bind('<Destroy>',self._dispose_icon_search,add='+')
        self._filter_icons()

    def _dispose_icon_search(self,event):
        if event.widget==self:self.icon_search.trace_remove('write',self._search_icon_trace)

    def _filter_icons(self,*args):
        query=self.icon_search.get().strip().lower()
        group=self.icon_group.get()
        allowed={name for name,label in ICON_GROUPS[group]} if group in ICON_GROUPS else ICON_NAMES
        visible=[name for name,label in ICON_CHOICES if name in allowed and (not query or query in name or query in label)]
        for button in self._lucide_buttons.values():button.grid_remove()
        for index,name in enumerate(visible):
            self._lucide_buttons[name].grid(row=index//4,column=index%4,sticky='nsew',padx=4,pady=4)
        self._visible_icons=visible
        self.icon_count_label.configure(text=f'{len(visible)} / {len(ICON_CHOICES)} 个图标' if visible else '没有匹配的图标，请换个关键词')
        self.lucide_canvas.yview_moveto(0)

    def _apply_icon_color(self):
        try:color=normalize_icon_color(self.icon_color.get().strip())
        except ValueError as error:
            messagebox.showerror('颜色格式错误',str(error),parent=self);return False
        self.icon_color.set(color)
        self.color_swatch.tk.call(self.color_swatch._w,'configure','-background',color)
        if color!=self._painted_icon_color:
            self._lucide_photos=[]
            for name,button in self._lucide_buttons.items():
                photo=tk.PhotoImage(master=self,data=icon_bytes(name,28,color,literal=True),format='png')
                self._lucide_photos.append(photo);button.configure(image=photo)
            self._painted_icon_color=color
        name,_=icon_selection(self.ico_var.get())
        if name:return self._select_lucide(name)
        return True

    def _choose_icon_color(self):
        try:initial=normalize_icon_color(self.icon_color.get().strip())
        except ValueError:initial=DEFAULT_ICON_COLOR
        result=colorchooser.askcolor(color=initial,parent=self,title='选择图标颜色')[1]
        if result:
            self.icon_color.set(result);self._apply_icon_color()

    def _select_lucide(self,name):
        for key,button in self._lucide_buttons.items():button.configure(bg='#4c368b' if key==name else BG3)
        try:
            color=normalize_icon_color(self.icon_color.get().strip())
            self.ico_var.set(persistent_lucide_icon(name,color));self.sel_emoji.set('');self._upd_prev()
            return True
        except Exception as error:
            messagebox.showerror('图标保存失败',str(error),parent=self)
            return False

    def _build_emoji(self, parent):
        self._ecells = []
        style = ttk.Style()
        style.configure("EG.TNotebook", background=BG2, borderwidth=0)
        style.configure("EG.TNotebook.Tab", background=BG3, foreground=TEXT3,
                        padding=[10, 5], font=(UI_FONT, 8))
        style.map("EG.TNotebook.Tab",
                  background=[("selected", BG4)],
                  foreground=[("selected", TEXT2)])
        gnb = SegmentedNotebook(parent, style="EG.TNotebook")
        gnb.pack(fill="both", expand=True, padx=8, pady=8)
        for gname, emojis in EMOJI_GROUPS.items():
            tab=tk.Frame(gnb,bg=BG2)
            gnb.add(tab,text=gname,builder=lambda t=tab,items=emojis:self._build_emoji_group(t,items))

    def _build_emoji_group(self,tab,emojis):
        cv=tk.Canvas(tab,bg=BG2,highlightthickness=0)
        sb=Scrollbar(tab,command=cv.yview);cv.configure(yscrollcommand=sb.set)
        cv.pack(side='left',fill='both',expand=True);sb.pack(side='right',fill='y')
        grid=tk.Frame(cv,bg=BG2);slot=cv.create_window((0,0),window=grid,anchor='n')
        def layout(event=None):
            cv.coords(slot,cv.winfo_width()/2,0)
            cv.configure(scrollregion=(0,0,cv.winfo_width(),grid.winfo_reqheight()))
        cv.bind('<Configure>',layout)
        self._emoji_grids=getattr(self,'_emoji_grids',[])+[(cv,grid)]
        for column in range(16):grid.columnconfigure(column,minsize=31,weight=1,uniform='emoji')
        grid.bind('<Configure>',layout)
        for index,emoji in enumerate(emojis):
            button=ActionButton(grid,text=emoji,literal=True,command=lambda e=emoji:self._pick(e),bg=BG3,fg=TEXT,
                                font=(EMOJI_FONT,17),minwidth=56,minheight=46,padx=7,pady=4)
            count=min(8,len(emojis)-(index//8)*8)
            button.grid(row=index//8,column=2*(index%8)+(8-count),columnspan=2,padx=3,pady=3,sticky='nsew')
            self._ecells.append((emoji,button,button))

    def _build_ico(self, parent):
        body=tk.Frame(parent,bg=BG2);body.pack(fill='both',expand=True,padx=16,pady=10)
        # Pin path and actions before the expandable list so neither can vanish.
        path_row=tk.Frame(body,bg=BG2);path_row.pack(side='bottom',fill='x',pady=(8,0))
        tk.Label(path_row,text='图标路径',bg=BG2,fg=TEXT3,font=(UI_FONT,9)).pack(side='left',padx=(0,8))
        self.ico_path_entry=RoundedEntry(path_row,textvariable=self.ico_var,state='readonly',readonlybackground=BG4,
                                        bg=BG4,fg=AMBER,font=(UI_FONT,9))
        self.ico_path_entry.pack(side='left',fill='x',expand=True)
        Tooltip(self.ico_path_entry.input,lambda e:self.ico_var.get())
        buttons=tk.Frame(body,bg=BG2);buttons.pack(side='bottom',fill='x',pady=(8,0))
        ActionButton(buttons,text='上传 .ico 文件',command=self._upload_ico,bg=BG4,fg=TEXT2).pack(side='left',padx=(0,6))
        ActionButton(buttons,text='删除所选',command=self._del_ico,bg=BG4,fg=RED).pack(side='left')
        tk.Label(body,text='选择保存的 ICO 图标；下方路径可选中并复制。',bg=BG2,fg=TEXT2,font=(UI_FONT,9)).pack(anchor='w',pady=(0,8))
        panel=RoundedPanel(body,bg=BG3);panel.pack(fill='both',expand=True)
        tk.Label(panel,text='已保存的图标',bg=BG3,fg=TEXT2,font=(UI_FONT,8,'bold')).pack(anchor='w',padx=12,pady=(8,4))
        wrap=tk.Frame(panel,bg=BG3);wrap.pack(fill='both',expand=True,padx=10,pady=(0,8))
        self.ico_lb=tk.Listbox(wrap,bg=BG4,fg=TEXT,selectbackground=ACCENT2,font=(UI_FONT,9),
                              relief='flat',highlightthickness=0,height=4,exportselection=False)
        scrollbar=Scrollbar(wrap,command=self.ico_lb.yview);self.ico_lb.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side='right',fill='y',padx=(4,0));self.ico_lb.pack(side='left',fill='both',expand=True)
        self.ico_lb.bind('<<ListboxSelect>>',self._ico_sel)
        self._reload_ico()

    def _reload_ico(self):
        self.ico_lb.delete(0, "end")
        ICON_DIR.mkdir(exist_ok=True)
        for f in sorted(ICON_DIR.glob("*.ico")):
            self.ico_lb.insert("end", f.name)

    def _ico_sel(self, event):
        sel = self.ico_lb.curselection()
        if not sel: return
        self.ico_var.set(str(ICON_DIR / self.ico_lb.get(sel[0])))
        self.sel_emoji.set(""); self._upd_prev()

    def _upload_ico(self):
        p = filedialog.askopenfilename(
            title="选择 .ico 图标文件",
            filetypes=[("图标文件", "*.ico"), ("所有文件", "*.*")])
        if not p: return
        ICON_DIR.mkdir(exist_ok=True)
        source = Path(p)
        if source.suffix.lower() != ".ico":
            messagebox.showerror("失败", "请选择不超过 4 MiB 的 ICO 文件"); return
        with source.open('rb') as stream:data=stream.read(4*1024*1024+1)
        if len(data)>4*1024*1024:
            messagebox.showerror('失败','图标超过 4 MiB，已停止读取');return
        if data[:4] != b"\x00\x00\x01\x00":
            messagebox.showerror("失败", "无效的 ICO 文件"); return
        dest = ICON_DIR / source.name
        atomic_write(dest, data)
        self._reload_ico()
        self.ico_var.set(str(dest)); self.sel_emoji.set(""); self._upd_prev()
        for i in range(self.ico_lb.size()):
            if self.ico_lb.get(i) == dest.name:
                self.ico_lb.selection_clear(0, "end")
                self.ico_lb.selection_set(i); break

    def _del_ico(self):
        sel = self.ico_lb.curselection()
        if not sel: return
        name = self.ico_lb.get(sel[0]); path = ICON_DIR / name
        if messagebox.askyesno("确认删除", f"删除图标「{name}」？"):
            try: path.unlink()
            except Exception as e: messagebox.showerror("失败", str(e)); return
            if self.ico_var.get() == str(path):
                self.ico_var.set(""); self._upd_prev()
            self._reload_ico()

    def _pick(self, em):
        self.sel_emoji.set(em); self.ico_var.set(""); self._upd_prev()
        for e, cell, lbl in self._ecells:
            if e == em:
                cell.config(bg=ACCENT2)
            else:
                cell.config(bg=BG3)

    def _clear(self):
        self.sel_emoji.set(""); self.ico_var.set(""); self._upd_prev()

    def _prev_txt(self):
        e = self.sel_emoji.get() if hasattr(self, "sel_emoji") else ""
        if self.ico_var.get():return '打开脚本（'+Path(self.ico_var.get()).name+'）'
        return f"{e}  打开脚本" if e else "  打开脚本（无图标）"

    def _upd_prev(self):
        e, i = self.sel_emoji.get(), self.ico_var.get()
        if e:   txt = f"{e}  打开脚本"
        elif i: txt = f"  打开脚本（{Path(i).name}）"
        else:   txt = "  打开脚本（无自定义图标）"
        self.prev_lbl.config(text=txt)
        self._preview_photo=None
        if i:
            try:self._preview_photo=ico_photo(self,i,24)
            except (OSError,ValueError):pass
        self.prev_lbl.config(image=self._preview_photo or '',compound='left')
        for name,button in getattr(self,'_lucide_buttons',{}).items():
            selected,_=icon_selection(i)
            button.configure(bg='#4c368b' if name==selected else BG3)

    def _confirm(self):
        e, i = self.sel_emoji.get(), self.ico_var.get()
        if icon_selection(i)[0]:
            if not self._apply_icon_color():return
            i=self.ico_var.get()
        if e:   self.result = {"type": "emoji", "value": e}
        elif i: self.result = {"type": "ico",   "value": i}
        else:   self.result = {"type": "none",  "value": ""}
        self.destroy()

# ── 通用「确认替换」弹窗（带备份选项）────────────────────────────────────────────

class ConfirmReplaceDialog(tk.Toplevel):
    """
    列出即将发生的改动（文件 + 旧值→新值），并提供“先备份原文件”选项。
    self.confirmed / self.do_backup 在关闭后可读取。
    """
    def __init__(self, parent, title, changes, warn_text):
        """changes: [(文件路径或说明, 旧值, 新值), ...]"""
        super().__init__(parent)
        self.title(title)
        self.configure(bg=BG2)
        self.resizable(True, True)
        self.grab_set()
        self.confirmed = False
        self.do_backup = tk.BooleanVar(value=True)
        install_scrolling(self)

        n = len(changes)
        w, h = 560, min(200 + n * 46 + 120, 620)
        self.update_idletasks()
        px = parent.winfo_x() + (parent.winfo_width()  - w) // 2
        py = parent.winfo_y() + (parent.winfo_height() - h) // 2
        self.geometry(f"{w}x{h}+{px}+{py}")
        self.minsize(480, 260)

        tk.Frame(self, bg=AMBER, height=3).pack(fill="x")
        tk.Label(self, text=ui_text(f"⚠  {title}"),
                 bg=BG2, fg=TEXT, font=(UI_FONT, 12, "bold")
                 ).pack(anchor="w", padx=20, pady=(14, 4))
        tk.Label(self, text=warn_text,
                 bg=BG2, fg=AMBER, font=(UI_FONT, 9),
                 justify="left", wraplength=520
                 ).pack(anchor="w", padx=20, pady=(0, 10))

        # 备份选项 + 按钮 —— 先 pack（side="bottom"），确保不管改动列表多长、
        # 不管系统字体/DPI 把内容撑到多高，这一排按钮都始终保留在窗口最下方、始终可见
        bb = tk.Frame(self, bg=BG2); bb.pack(fill="x", side="bottom", padx=20, pady=(10, 14))
        tk.Frame(self, bg=BORDER, height=1).pack(fill="x", side="bottom")
        CheckButton(bb, text="修改前先备份原文件（.bak）", variable=self.do_backup,
                       bg=BG2, fg=TEXT2, selectcolor=BG4,
                       activebackground=BG2, activeforeground=TEXT,
                       font=(UI_FONT, 9), cursor="hand2").pack(side="left")
        ActionButton(bb, text="取消", command=self.destroy,
                  bg=BG4, fg=TEXT2, relief="flat",
                  font=(UI_FONT, 9), padx=16, pady=6,
                  cursor="hand2").pack(side="right", padx=(6, 0))
        ActionButton(bb, text="✅  确认替换", command=self._confirm,
                  bg="#b45309", fg=WHITE, relief="flat",
                  font=(UI_FONT, 9, "bold"), padx=16, pady=6,
                  cursor="hand2").pack(side="right")

        # 改动列表（后 pack，占满剩余空间；内容过多时靠滚动条查看，不会挤走上面的按钮）
        wrap = tk.Frame(self, bg=BG3, highlightthickness=1, highlightbackground=BORDER)
        wrap.pack(fill="both", expand=True, padx=20)
        canvas = tk.Canvas(wrap, bg=BG3, highlightthickness=0)
        sb = Scrollbar(wrap, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        inner = tk.Frame(canvas, bg=BG3)
        canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))

        if not changes:
            tk.Label(inner, text="没有需要修改的内容", bg=BG3, fg=TEXT3,
                     font=(UI_FONT, 9)).pack(padx=12, pady=12)
        for path, old, new in changes:
            row = tk.Frame(inner, bg=BG3); row.pack(fill="x", padx=12, pady=6)
            tk.Label(row, text=f"· {path}", bg=BG3, fg=TEXT,
                     font=("Consolas", 8), anchor="w", wraplength=500,
                     justify="left").pack(anchor="w")
            tk.Label(row, text=f"   {old}  →  {new}", bg=BG3, fg=GREEN,
                     font=(UI_FONT, 9, "bold"), anchor="w").pack(anchor="w")

    def _confirm(self):
        self.confirmed = True
        self.destroy()

# ── 编辑脚本弹窗（菜单名称 / 图标 / 显示在）──────────────────────────────────────

class EditEntryDialog(tk.Toplevel):
    """
    编辑已注册脚本：菜单名称、图标（沿用 IconPickerDialog）、显示在（可重新勾选）。
    self.result = None（取消）或 {"label":..., "emoji":..., "ico_path":..., "targets":[...]}
    """
    def __init__(self, parent, entry):
        super().__init__(parent)
        self.title("编辑脚本")
        self.configure(bg=BG2)
        self.resizable(True, True)
        self.grab_set()
        self.result = None
        self.entry = entry
        self.emoji_var = tk.StringVar(value=entry.get("emoji", ""))
        self.ico_val   = entry.get("ico_path", "")

        tk.Frame(self, bg=ACCENT, height=3).pack(fill="x")
        body = tk.Frame(self, bg=BG2); body.pack(fill="x", padx=22, pady=18)

        tk.Label(body, text=ui_text("✏️  编辑脚本"), bg=BG2, fg=TEXT,
                 font=(UI_FONT, 12, "bold")).pack(anchor="w")
        tk.Label(body, text=entry.get("path", ""), bg=BG2, fg=TEXT3,
                 font=("Consolas", 8), anchor="w").pack(anchor="w", pady=(2, 14))

        # 菜单名称
        r1 = tk.Frame(body, bg=BG2); r1.pack(fill="x", pady=(0, 10))
        tk.Label(r1, text="菜单名称", bg=BG2, fg=TEXT2,
                 font=(UI_FONT, 9), width=8, anchor="w").pack(side="left")
        self.label_var = tk.StringVar(value=entry.get("label", ""))
        RoundedEntry(r1, textvariable=self.label_var,
                 bg=BG4, fg=TEXT, insertbackground=TEXT, relief="flat",
                 font=(UI_FONT, 10),
                 highlightthickness=1, highlightbackground=BORDER,
                 highlightcolor=ACCENT).pack(side="left", fill="x", expand=True)

        # 图标
        r2 = tk.Frame(body, bg=BG2); r2.pack(fill="x", pady=(0, 10))
        tk.Label(r2, text="图标", bg=BG2, fg=TEXT2,
                 font=(UI_FONT, 9), width=8, anchor="w").pack(side="left")
        self.icon_prev = tk.Label(r2, text=self._icon_txt(), bg=BG2, fg=TEXT,
                                  font=(UI_FONT, 10))
        self.icon_prev.pack(side="left", padx=(0, 10))
        ActionButton(r2, text="更改图标", command=self._pick_icon,
                  bg=BG4, fg=TEXT2, relief="flat", font=(UI_FONT, 8),
                  padx=10, pady=3, cursor="hand2").pack(side="left")

        # 显示在（可重新勾选）
        r3 = tk.Frame(body, bg=BG2); r3.pack(fill="x", pady=(4, 0))
        tk.Label(r3, text="显示在", bg=BG2, fg=TEXT2,
                 font=(UI_FONT, 9), width=8, anchor="nw").pack(side="left")
        chk_col = tk.Frame(r3, bg=BG2); chk_col.pack(side="left", fill="x", expand=True)
        cur_targets = set(entry.get("targets", []))
        self.chk_file   = tk.BooleanVar(value="文件" in cur_targets)
        self.chk_folder = tk.BooleanVar(value="文件夹" in cur_targets)
        self.chk_bg     = tk.BooleanVar(value=not IS_MAC and "文件夹空白" in cur_targets)
        self.chk_desk   = tk.BooleanVar(value=not IS_MAC and "桌面空白" in cur_targets)
        for var, lbl in ([(self.chk_file,"文件"),(self.chk_folder,"文件夹")] if IS_MAC else [(self.chk_file,"右键文件"),(self.chk_folder,"右键文件夹"),(self.chk_bg,"文件夹空白处"),(self.chk_desk,"桌面空白")]):
            CheckButton(chk_col, text=lbl, variable=var,
                           bg=BG2, fg=TEXT2, selectcolor=BG4,
                           activebackground=BG2, activeforeground=TEXT,
                           font=(UI_FONT, 9), cursor="hand2"
                           ).pack(anchor="w", pady=1)

        tk.Label(body, text="提示：修改「显示在」会先移除旧的右键菜单项，\n再按新的勾选重新注册。",
                 bg=BG2, fg=TEXT3, font=(UI_FONT, 8),
                 justify="left").pack(anchor="w", pady=(12, 0))

        bb = tk.Frame(self, bg=BG2); bb.pack(fill="x", side="bottom", padx=22, pady=16)
        tk.Frame(self, bg=BORDER, height=1).pack(fill="x", side="bottom")
        ActionButton(bb, text="取消", command=self.destroy,
                  bg=BG4, fg=TEXT2, relief="flat", font=(UI_FONT, 9),
                  padx=16, pady=6, cursor="hand2").pack(side="right", padx=(6, 0))
        ActionButton(bb, text="✅  保存", command=self._save,
                  bg=ACCENT2, fg=WHITE, relief="flat", font=(UI_FONT, 9, "bold"),
                  padx=16, pady=6, cursor="hand2").pack(side="right")

        # 所有控件都建好之后，再按真实需要的尺寸设置窗口大小——而不是用猜测的固定
        # 像素值，避免系统字体渲染得比预想的大时，保存按钮被挤到窗口可见范围外
        self.update_idletasks()
        w = max(self.winfo_reqwidth(), 480)
        h = self.winfo_reqheight()
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w = min(w, sw - 60); h = min(h, sh - 80)
        px = parent.winfo_x() + (parent.winfo_width()  - w) // 2
        py = parent.winfo_y() + (parent.winfo_height() - h) // 2
        px = max(0, px); py = max(0, py)
        self.geometry(f"{w}x{h}+{px}+{py}")
        self.minsize(420, h)
        # 按内容量好尺寸、开窗之后，就把这个尺寸“锁住”：Tk 默认会在子控件内容变化
        # 时（比如换图标后左边预览文字变长变短）自动跟着重新调整整个窗口大小，
        # 这就是窗口会自己莫名其妙变长变短的原因。锁住之后，窗口只会在用户自己
        # 手动拖动边框时才会变化。
        self.pack_propagate(False)

    def _icon_txt(self):
        if self.emoji_var.get(): return self.emoji_var.get()
        if self.ico_val: return ui_text("🖼") + f" {Path(self.ico_val).name}"
        return "（无图标）"

    def _pick_icon(self):
        dlg = IconPickerDialog(self, self.emoji_var.get(), self.ico_val)
        self.wait_window(dlg)
        if dlg.result is None: return
        r = dlg.result
        if r["type"] == "emoji": self.emoji_var.set(r["value"]); self.ico_val = ""
        elif r["type"] == "ico": self.ico_val = r["value"]; self.emoji_var.set("")
        else: self.emoji_var.set(""); self.ico_val = ""
        self.icon_prev.config(text=self._icon_txt())

    def _save(self):
        label = self.label_var.get().strip()
        if not label:
            messagebox.showwarning("提示", "菜单名称不能为空", parent=self); return
        targets = [t for t, v in [("文件",     self.chk_file),
                                   ("文件夹",   self.chk_folder),
                                   ("文件夹空白", self.chk_bg),
                                   ("桌面空白", self.chk_desk)] if v.get()]
        if not targets:
            messagebox.showwarning("提示", "请至少勾选一个应用目标", parent=self); return
        self.result = {"label": label, "emoji": self.emoji_var.get(),
                        "ico_path": self.ico_val, "targets": targets}
        self.destroy()

# ── 设置面板 ─────────────────────────────────────────────────────────────────

class SettingsDialog(tk.Toplevel):
    """
    设置：脚本存放位置 + 签字姓名管理 + PT 年份管理。
    每次打开会自动用 settings["scripts_dir"] 重新扫描一次。
    """
    def __init__(self, parent, settings, on_change):
        super().__init__(parent)
        self.withdraw()
        self.transient(parent)
        self.title("设置")
        self.configure(bg=BG2)
        self.resizable(True, True)
        self.settings  = dict(settings)
        self.on_change = on_change   # 保存成功后回调，用于刷新主界面

        w, h = 720, 740
        self.update_idletasks()
        px = parent.winfo_x() + (parent.winfo_width()  - w) // 2
        py = parent.winfo_y() + (parent.winfo_height() - h) // 2
        self.geometry(f"{w}x{h}+{px}+{py}")
        self.minsize(660, 520)

        self.scan_result = {"odt_files": [], "pt_scripts": []}
        self._odt_cache={}
        self._scan_task=BackgroundTask(self)
        self.detected_prep   = ""   # 从 template.odt 中实际检测到的“整理人”当前姓名
        self.detected_review = ""   # 从 template.odt 中实际检测到的“复查人”当前姓名
        self._build()
        install_tooltips(self)
        if self.settings.get("scripts_dir"):
            self._do_scan(silent=True)
        else:
            self._render_odt_list()
        # Finish geometry and child layout while hidden; never map the default
        # 200x200 Toplevel during update_idletasks above.
        from window_position import place_popup
        place_popup(self,px,py)
        self.grab_set()

    def _build(self):
        header=tk.Frame(self,bg=BG2);header.pack(fill='x',padx=22,pady=(18,14))
        icon_label(header,'settings-2',ACCENT3,BG2,size=24).pack(side='left',padx=(0,10))
        tk.Label(header,text='设置',bg=BG2,fg=TEXT,font=(UI_FONT,14,'bold')).pack(side='left')
        ActionButton(header,text='关闭',command=self.destroy,bg=BG4,fg=TEXT2).pack(side='right')
        wrap=tk.Frame(self,bg=BG2);wrap.pack(fill='both',expand=True,padx=(18,10),pady=(0,16))
        canvas=tk.Canvas(wrap,bg=BG2,highlightthickness=0,yscrollincrement=18)
        scrollbar=Scrollbar(wrap,command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side='right',fill='y',padx=(6,0));canvas.pack(side='left',fill='both',expand=True)
        body=tk.Frame(canvas,bg=BG2)
        slot=canvas.create_window((0,0),window=body,anchor='nw')
        body.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>',lambda e:canvas.itemconfigure(slot,width=e.width))
        self.body_canvas=canvas
        install_scrolling(self)

        def section(title,description=''):
            panel=RoundedPanel(body,bg=BG3);panel.pack(fill='x',pady=(0,12))
            tk.Label(panel,text=title,bg=BG3,fg=TEXT,font=(UI_FONT,10,'bold')).pack(anchor='w',padx=16,pady=(14,8))
            content=tk.Frame(panel,bg=BG3);content.pack(fill='x',padx=16,pady=(0,16))
            if description:
                tk.Label(content,text=description,bg=BG3,fg=TEXT3,font=(UI_FONT,9),justify='left',wraplength=590).pack(anchor='w',pady=(0,10))
            return content

        content=section('界面外观','亮色或暗色会记住上次选择；跟随系统使用系统的应用配色。')
        choices=tk.Frame(content,bg=BG3);choices.pack(fill='x')
        self.theme_choice=tk.StringVar(value=self.settings.get('theme','dark'))
        self.theme_buttons={}
        def choose(mode):
            self.theme_choice.set(mode)
            for key,button in self.theme_buttons.items():button.configure(bg=ACCENT2 if key==mode else BG4,fg=WHITE if key==mode else TEXT2)
        for mode,label in [('light','亮色'),('dark','暗色'),('system','跟随系统')]:
            button=ActionButton(choices,text=label,command=lambda m=mode:choose(m),bg=BG4,fg=TEXT2,minwidth=92)
            button.pack(side='left',padx=(0,8));self.theme_buttons[mode]=button
        choose(self.theme_choice.get())
        def apply_appearance():
            self.settings['theme']=self.theme_choice.get();save_settings(self.settings)
            callback=self.on_change;self.destroy()
            if callback:callback()
        self.apply_theme_button=ActionButton(choices,text='应用并关闭',command=apply_appearance,bg=ACCENT2,fg=WHITE)
        self.apply_theme_button.pack(side='right')

        if IS_MAC:
            content=section('脚本 Python 解释器','运行你的 .py / .pyw 脚本需要外部 Python 3 及其依赖；打包程序自带的运行库仅用于管理器。')
            self.python_var=tk.StringVar(self,value=self.settings.get('python_exe') or PYTHON_EXE)
            row=tk.Frame(content,bg=BG3);row.pack(fill='x')
            RoundedEntry(row,textvariable=self.python_var,bg=BG4,fg=TEXT,insertbackground=TEXT,font=(UI_FONT,9)).pack(side='left',fill='x',expand=True)
            def choose_python():
                value=filedialog.askopenfilename(parent=self,title='选择 Python 3 可执行文件')
                if value:self.python_var.set(value)
            def save_python():
                value=self.python_var.get().strip()
                if value and not valid_python(value):
                    messagebox.showerror('解释器无效','请选择实际安装的 Python 3 可执行文件；不使用 /usr/bin/python3 开发工具占位入口。',parent=self);return
                self.settings['python_exe']=value;save_settings(self.settings)
                if self.on_change:self.on_change()
                self._toast('解释器已保存；请点击主界面的“修复”更新已有快速操作',GREEN)
            ActionButton(row,text='浏览',command=choose_python,bg=BG4,fg=TEXT2,minwidth=65).pack(side='left',padx=6)
            ActionButton(row,text='保存',command=save_python,bg=ACCENT2,fg=WHITE,minwidth=65).pack(side='left')

        content=section('脚本存放位置','设置批量扫描的根文件夹，用于识别模板姓名和脚本年份。')
        row=tk.Frame(content,bg=BG3);row.pack(fill='x')
        self.dir_var=tk.StringVar(value=self.settings.get('scripts_dir',''))
        RoundedEntry(row,textvariable=self.dir_var,bg=BG4,fg=TEXT,insertbackground=TEXT,font=(UI_FONT,9)).pack(side='left',fill='x',expand=True)
        ActionButton(row,text='浏览',command=self._browse_dir,bg=BG4,fg=TEXT,minwidth=76).pack(side='left',padx=(7,0))
        self.scan_button=ActionButton(row,text='扫描',command=self._do_scan,bg=ACCENT2,fg=TEXT,minwidth=76)
        self.scan_button.pack(side='left',padx=(7,0))
        self.scan_lbl=tk.Label(content,text='尚未扫描',bg=BG3,fg=TEXT3,font=(UI_FONT,9),anchor='w');self.scan_lbl.pack(fill='x',pady=(8,0))

        content=section('签字姓名管理 · template.odt','从模板中识别整理人、复查人姓名。批量替换前会显示变更预览，并可备份原文件。日期等其他内容保持不变。')
        self.prep_var=tk.StringVar(value=self.settings.get('prep_name',''))
        self.review_var=tk.StringVar(value=self.settings.get('review_name',''))
        for label,variable in [('整理人姓名',self.prep_var),('复查人姓名',self.review_var)]:
            row=tk.Frame(content,bg=BG3);row.pack(fill='x',pady=(0,8))
            tk.Label(row,text=label,bg=BG3,fg=TEXT2,width=10,anchor='w',font=(UI_FONT,9)).pack(side='left')
            RoundedEntry(row,textvariable=variable,bg=BG4,fg=TEXT,insertbackground=TEXT,font=(UI_FONT,10)).pack(side='left',fill='x',expand=True)
        tk.Label(content,text='识别到的模板',bg=BG3,fg=TEXT2,font=(UI_FONT,9)).pack(anchor='w',pady=(2,6))
        odt_wrap=RoundedPanel(content,bg=BG3);odt_wrap.pack(fill='x',pady=(0,10))
        odt_canvas=tk.Canvas(odt_wrap,bg=BG3,highlightthickness=0,height=96,yscrollincrement=16)
        odt_sb=Scrollbar(odt_wrap,command=odt_canvas.yview);odt_canvas.configure(yscrollcommand=odt_sb.set)
        odt_sb.pack(side='right',fill='y',padx=5,pady=6);odt_canvas.pack(side='left',fill='both',expand=True,padx=(6,0),pady=6)
        self.odt_list_inner=tk.Frame(odt_canvas,bg=BG3)
        odt_slot=odt_canvas.create_window((0,0),window=self.odt_list_inner,anchor='nw')
        self.odt_list_inner.bind('<Configure>',lambda e:odt_canvas.configure(scrollregion=odt_canvas.bbox('all')))
        odt_canvas.bind('<Configure>',lambda e:odt_canvas.itemconfigure(odt_slot,width=e.width))
        self.names_button=ActionButton(content,text='保存并批量替换姓名',command=self._apply_names,bg=ACCENT2,fg=WHITE,minheight=38)
        self.names_button.pack(anchor='e')

        content=section('命名规则年份 · _PT年份','检查所选目录下所有 .py / .pyw 内容，统一修改 _PT四位年份；无需先点扫描，修改前可预览和备份。')
        row=tk.Frame(content,bg=BG3);row.pack(fill='x')
        tk.Label(row,text='目标年份',bg=BG3,fg=TEXT2,font=(UI_FONT,9)).pack(side='left',padx=(0,12))
        self.pt_year_var=tk.StringVar(value=self.settings.get('pt_year',''))
        RoundedEntry(row,textvariable=self.pt_year_var,bg=BG4,fg=TEXT,insertbackground=TEXT,width=10,font=(UI_FONT,10)).pack(side='left')
        self.pt_year_button=ActionButton(row,text='保存并批量替换年份',command=self._apply_pt_year,bg=ACCENT2,fg=WHITE,minheight=38)
        self.pt_year_button.pack(side='right')

        if IS_MAC:
            content=section('Finder 快速操作','注册到当前用户 ~/Library/Services；启用情况也可在系统设置的键盘快捷键“服务”中检查。')
            ActionButton(content,text='打开快速操作目录',command=lambda:open_folder(MacServices().root),bg=BG4,fg=TEXT2).pack(anchor='w')
            tk.Label(content,text='只支持选中文件或文件夹；文件夹/桌面空白处菜单不适用。拖拽脚本请拖到应用或 Dock 图标。',bg=BG3,fg=TEXT3,font=(UI_FONT,9),wraplength=590,justify='left').pack(anchor='w',pady=(8,0))
        else:
            content=section('注册表维护','跳转到对应的全局右键菜单注册位置，可手动检查不在本软件列表中的历史项目。')
            row=tk.Frame(content,bg=BG3);row.pack(fill='x')
            for index,(label,target) in enumerate([('右键文件','文件'),('右键文件夹','文件夹'),('文件夹空白','文件夹空白'),('桌面空白','桌面空白')]):
                ActionButton(row,text=label,command=lambda t=target:self._open_registry(t),bg=BG4,fg=TEXT2,padx=8).grid(row=0,column=index,sticky='ew',padx=3)
                row.columnconfigure(index,weight=1,uniform='registry')
            tk.Label(content,text='目标路径同时复制到剪贴板；自动跳转失败时，可在注册表编辑器地址栏粘贴。',bg=BG3,fg=TEXT3,font=(UI_FONT,8),wraplength=590,justify='left').pack(anchor='w',pady=(10,0))
        self.status_lbl=tk.Label(body,text='',bg=BG2,fg=TEXT2,anchor='w',font=(UI_FONT,9));self.status_lbl.pack(fill='x',padx=4,pady=(0,8))

    def _open_registry(self, target_key):
        plain_path = f"HKEY_CLASSES_ROOT\\{REG_ROOTS[target_key]}"
        try:
            self.clipboard_clear()
            self.clipboard_append(plain_path)
            self.update()   # 确保剪贴板内容立刻生效
        except Exception:
            pass

        ok, err, _ = open_regedit_at(REG_ROOTS[target_key])
        if not ok:
            messagebox.showwarning(
                "打开失败",
                f"{err}\n\n目标路径已复制到剪贴板，可手动打开注册表编辑器后粘贴：\n{plain_path}",
                parent=self)
            return

        self._toast(f"正在尝试自动跳转到「{target_key}」对应位置…", TEXT2)

        # 后台线程只负责跑自动化、把结果写进一个普通变量，绝不直接调用任何 Tk
        # 方法——跨线程直接调用 self.after()/更新控件在某些情况下会报
        # "main thread is not in main loop"，所以改用主线程自己排的 after 轮询
        # 这个变量，全程只有主线程在碰 Tk。
        result = {"done": False, "ok": False}
        def worker():
            result["ok"] = auto_navigate_regedit()
            result["done"] = True
        threading.Thread(target=worker, daemon=True).start()

        def poll():
            if not result["done"]:
                self.after(150, poll)
                return
            if result["ok"]:
                self._toast(
                    f"✅ 已自动跳转到「{target_key}」对应位置；如果没跳对，"
                    f"路径也复制好了，可手动 Ctrl+V 粘贴到地址栏：{plain_path}", GREEN)
            else:
                self._toast(
                    f"⚠ 自动跳转没成功（不是每台电脑都支持），路径已复制到剪贴板，"
                    f"打开注册表编辑器后点地址栏 Ctrl+V 粘贴、回车即可：{plain_path}", AMBER)
        self.after(150, poll)

    def _browse_dir(self):
        d = filedialog.askdirectory(title="选择脚本存放位置（总文件夹）")
        if d:
            self.dir_var.set(d)
            self._save_dir_only()
            self._do_scan()

    def _save_dir_only(self):
        self.settings["scripts_dir"] = self.dir_var.get().strip()
        save_settings(self.settings)

    def _toast(self, msg, color=TEXT2):
        self.status_lbl.config(text=msg, fg=color)

    def _set_scan_busy(self,busy):
        for button in (self.scan_button,self.pt_year_button,self.names_button):
            button.configure(state='disabled' if busy else 'normal')

    def _scan_failure(self,error):
        self._set_scan_busy(False)
        self._toast('检查失败：'+str(error),RED)

    def _do_scan(self,silent=False):
        folder=self.dir_var.get().strip()
        if not folder or not Path(folder).is_dir():
            if not silent:self._toast('请先选择有效的脚本存放位置',AMBER)
            return
        self.settings['scripts_dir']=folder;save_settings(self.settings)
        self._set_scan_busy(True);self.scan_lbl.configure(text='正在检查目录…',fg=TEXT2)
        def read(cancel):
            result=scan_scripts_dir(folder,cancel=cancel)
            cache={};clean={}
            for path in result['odt_files']:
                if cancel.is_set():return result,cache,clean
                try:
                    xml=_read_odt_content_xml(path);blocks=text_blocks(xml)
                    cache[path]=find_fields(xml,ODT_LABELS,blocks=blocks)
                    clean[path]=find_fields(xml,ODT_CLEAN_LABELS,blocks=blocks)
                except Exception:
                    cache[path]={'prep':None,'review':None,'_text':'','_error':'模板内容读取失败或 XML 格式不受支持'}
            return result,cache,clean
        def done(payload):
            self._set_scan_busy(False)
            self.scan_result,self._odt_cache,clean=payload
            result=self.scan_result
            self.scan_lbl.configure(text=f"找到 {len(result['odt_files'])} 个模板 · 检查 {result['scripts_checked']} 个脚本 · {len(result['pt_scripts'])} 个含 PT 年份"+
                                    (f" · {result['error_count']} 项跳过" if result['error_count'] else ''),fg=TEXT2)
            prep=review=''
            for fields in clean.values():
                if not prep and fields['prep']:prep=fields['prep'][1]
                if not review and fields['review']:review=fields['review'][1]
            self.detected_prep,self.detected_review=prep,review
            if prep and not self.prep_var.get():self.prep_var.set(prep)
            if review and not self.review_var.get():self.review_var.set(review)
            if result['pt_scripts'] and not self.pt_year_var.get():
                self.pt_year_var.set(result['pt_years'][result['pt_scripts'][0]][0])
            self._render_odt_list()
        self._scan_task.start(read,done,self._scan_failure)

    def _render_odt_list(self):
        """
        把每一个扫描到的 template.odt 实际识别到的签字信息逐条列出来——不是只给一句笼统的
        “匹配/未匹配”，而是直接显示这个文件里写的姓名是什么，并跟当前设置的姓名做对比，
        这样即使不同文件签字人本来就不是同一个人，也能一眼看清楚每个文件现在到底是谁。
        """
        for w in self.odt_list_inner.winfo_children():
            w.destroy()
        odts = self.scan_result.get("odt_files", [])
        if not odts:
            tk.Label(self.odt_list_inner, text="（尚未扫描到 template.odt）",
                     bg=BG3, fg=TEXT3, font=(UI_FONT, 8)
                     ).pack(anchor="w", padx=8, pady=6)
            return
        cur_prep, cur_review = self.detected_prep, self.detected_review
        for odt in odts:
            info = self._odt_cache.get(odt) or extract_odt_display_info(odt)
            if info.get('_error'):
                tk.Label(self.odt_list_inner,text=str(odt)+'\n'+info['_error'],bg=BG3,fg=AMBER,font=(UI_FONT,8),wraplength=540,justify='left').pack(anchor='w',padx=8,pady=6)
                continue
            lines, all_ok, any_mismatch = [], True, False
            for role, role_name, cur_name in [("prep", "整理人", cur_prep),
                                               ("review", "复查人", cur_review)]:
                hit = info[role]
                if not hit:
                    if cur_name and cur_name in info.get('_text',''):
                        lines.append((f'{role_name}：未识别字段标签，但检测到当前姓名“{cur_name}”，可按姓名替换',AMBER))
                    else:
                        lines.append((f'{role_name}：此模板未识别到对应字段或当前姓名',TEXT3))
                    all_ok = False
                    continue
                label, text = hit
                is_clean = label in ODT_CLEAN_LABELS[role]
                if is_clean:
                    # 干净格式：能直接拿到姓名，可以精确比对
                    if cur_name and text == cur_name:
                        lines.append((f"{role_name} = {text}  ✓ 与当前设置一致", GREEN))
                    elif cur_name and text != cur_name:
                        lines.append((f"{role_name} = {text}  ⚠ 与当前设置的「{cur_name}」不同",
                                       AMBER))
                        any_mismatch = True; all_ok = False
                    else:
                        lines.append((f"{role_name} = {text}", TEXT))
                else:
                    # 签字格式：姓名和日期贴在一起没法安全拆开，只能整段原文展示 + 核对是否包含当前姓名
                    if cur_name and cur_name in text:
                        lines.append(
                            (f"{role_name}签字原文 = “{text}”（含当前姓名「{cur_name}」）", GREEN))
                    elif cur_name:
                        lines.append(
                            (f"{role_name}签字原文 = “{text}”（未包含当前姓名「{cur_name}」，"
                             f"请核对是否为其他人）", AMBER))
                        any_mismatch = True; all_ok = False
                    else:
                        lines.append((f"{role_name}签字原文 = “{text}”", TEXT))
            row = tk.Frame(self.odt_list_inner, bg=BG3); row.pack(fill="x", padx=8, pady=4)
            tk.Label(row, text=odt, bg=BG3, fg=TEXT2, font=("Consolas", 7),
                     anchor="w", wraplength=520, justify="left").pack(anchor="w")
            for text, color in lines:
                tk.Label(row, text="  " + text, bg=BG3, fg=color,
                         font=(UI_FONT, 8), anchor="w",
                         wraplength=500, justify="left").pack(anchor="w")

    def _apply_names(self):
        if self._scan_task.job is not None:
            self._toast('目录仍在检查，请稍候',AMBER);return
        try:same_folder=self.scan_result.get('root')==str(plain_path(self.dir_var.get().strip()))
        except (OSError,ValueError):same_folder=False
        if not same_folder:
            self._toast('脚本目录已变化，请先扫描新目录再修改模板姓名',AMBER);return
        if not self.scan_result["odt_files"]:
            self._toast("还没有扫描到 template.odt，请先设置并扫描脚本存放位置", AMBER)
            return
        new_prep   = self.prep_var.get().strip()
        new_review = self.review_var.get().strip()
        old_prep, old_review = self.detected_prep, self.detected_review
        if not old_prep and not old_review:
            self._toast("尚未从任何 template.odt 中识别到当前姓名，请先点「扫描」", AMBER)
            return
        name_map = {}
        if old_prep and new_prep and old_prep != new_prep:
            name_map[old_prep] = new_prep
        if old_review and new_review and old_review != new_review:
            name_map[old_review] = new_review
        if not name_map:
            self._toast("姓名未变化", AMBER)
            return
        # 逐个 odt 文件检查它实际包含 name_map 里的哪个旧姓名（不同文件用的字段
        # 措辞不同，但只要旧姓名文本本身出现在文件里，就会被同样替换掉），
        # 这样「工程整理人：」和「整理工程人员签字：」两种格式的文件都能被覆盖到
        changes = []
        per_file_map = {}
        for odt in self.scan_result["odt_files"]:
            try:
                xml_text = _read_odt_content_xml(odt)
            except Exception:
                continue
            m = {k: v for k, v in name_map.items() if k in xml_text}
            if m:
                per_file_map[odt] = m
                desc = "，".join(m.keys())
                new_desc = "，".join(m.values())
                changes.append((odt, desc, new_desc))
        if not changes:
            self._toast("在已扫描到的 template.odt 中未找到旧姓名文本，可能文档格式有变化", AMBER)
            return
        dlg = ConfirmReplaceDialog(
            self, "确认批量替换签字姓名", changes,
            "此操作会直接修改上述 template.odt 文件内容，替换后不可撤销\n"
            "（勾选备份可在同目录生成 .bak 备份文件）。")
        self.wait_window(dlg)
        if not dlg.confirmed:
            return
        ok_c = err_c = total_repl = 0
        for odt, m in per_file_map.items():
            ok, msg, cnt = replace_odt_names(odt, m, backup=dlg.do_backup.get())
            if ok: ok_c += 1; total_repl += cnt
            else:  err_c += 1
        self.settings["prep_name"]   = new_prep
        self.settings["review_name"] = new_review
        save_settings(self.settings)
        self.detected_prep   = new_prep   if old_prep   and old_prep   in name_map else old_prep
        self.detected_review = new_review if old_review and old_review in name_map else old_review
        self._odt_cache={}
        self._render_odt_list()
        if err_c == 0:
            self._toast(f"✅ 已替换 {ok_c} 个文件，共 {total_repl} 处", GREEN)
        else:
            self._toast(f"⚠ 成功 {ok_c} 个，失败 {err_c} 个", AMBER)
        if self.on_change: self.on_change()

    def _apply_pt_year(self):
        folder=self.dir_var.get().strip();new_year=self.pt_year_var.get().strip()
        if not re.fullmatch('[0-9]{4}',new_year):
            self._toast('请输入四位数字目标年份，例如 2027',RED);return
        if not folder or not Path(folder).is_dir():
            self._toast('请先选择有效的脚本存放位置',AMBER);return
        self._set_scan_busy(True);self._toast('正在检查目录中的 PT 年份…',TEXT2)
        def read(cancel):
            scan=scan_scripts_dir(folder,cancel=cancel,templates=False)
            return scan,year_plan(scan,new_year)
        def done(payload):
            self._set_scan_busy(False)
            scan,plan=payload
            if not plan:
                self._toast('未发现需要修改的 _PT年份'+(f"；{scan['error_count']} 项无法读取" if scan['error_count'] else ''),AMBER);return
            changes=[(item['path'],'、'.join('_PT'+year for year in item['years']),f"_PT{new_year}（{item['count']} 处）") for item in plan]
            warning='将统一修改上述脚本中的 PT 年份；普通日期和不含 _PT四位年份 的文件不会修改。\n可勾选备份，取消则不修改任何脚本。'
            if scan['error_count']:warning+=f"\n另有 {scan['error_count']} 项无法读取，已跳过：\n"+'\n'.join(scan['errors'][:5])
            dialog=ConfirmReplaceDialog(self,'确认批量替换 PT 年份',changes,warning)
            self.wait_window(dialog)
            if not dialog.confirmed:return
            ok_count=failures=total=0;errors=[]
            for item in plan:
                ok,message,count=replace_years(item['path'],new_year,backup=dialog.do_backup.get(),expected_digest=item['fingerprint'])
                if ok:ok_count+=1;total+=count
                else:failures+=1;errors.append(Path(item['path']).name+'：'+message)
            self.settings['scripts_dir']=folder;self.settings['pt_year']=new_year;save_settings(self.settings)
            self._toast(f'已修改 {ok_count} 个脚本，共 {total} 处'+(f'；{failures} 个失败' if failures else ''),AMBER if failures else GREEN)
            if errors:messagebox.showwarning('部分脚本未修改','\n'.join(errors[:10]),parent=self)
            if self.on_change:self.on_change()
        self._scan_task.start(read,done,self._scan_failure)

# ── 主应用 ────────────────────────────────────────────────────────────────────

class LibraryImportDialog(tk.Toplevel):
    def __init__(self,parent,entries):
        super().__init__(parent)
        self.withdraw();self.title('迁入内部脚本库');self.configure(bg=BG2)
        self.resizable(False,False);self.transient(parent);self.result=None
        self.move=tk.BooleanVar(self,True);self.resources=tk.BooleanVar(self,False)
        body=tk.Frame(self,bg=BG2);body.pack(fill='both',expand=True,padx=24,pady=22)
        icon_label(body,'package',ACCENT3,BG2,size=32).pack(anchor='w')
        tk.Label(body,text=f'迁入 {len(entries)} 个脚本',bg=BG2,fg=TEXT,font=(UI_FONT,15,'bold')).pack(anchor='w',pady=(12,6))
        tk.Label(body,text='\n'.join(e['path'] for e in entries[:3]),bg=BG2,fg=TEXT3,wraplength=520,
                 justify='left',font=('Consolas',9)).pack(anchor='w',pady=(0,14))
        CheckButton(body,text='完成后移除外部主脚本（移动）',variable=self.move,bg=BG2,fg=TEXT,
                       activebackground=BG2,selectcolor=BG4,font=(UI_FONT,10)).pack(anchor='w')
        tk.Label(body,text='取消勾选则只复制，原文件继续保留。先复制校验，菜单和配置保存成功后才移除原主脚本。',
                 bg=BG2,fg=TEXT3,wraplength=520,justify='left',font=(UI_FONT,9)).pack(anchor='w',pady=(3,14))
        CheckButton(body,text='同时复制脚本所在文件夹的资源和配置',variable=self.resources,bg=BG2,fg=TEXT,
                       activebackground=BG2,selectcolor=BG4,font=(UI_FONT,10)).pack(anchor='w')
        tk.Label(body,text='适合包含 template.odt、同目录模块等依赖的脚本。资源只复制，原资源不删除；最多 4000 个文件、256 MiB。',
                 bg=BG2,fg=TEXT3,wraplength=520,justify='left',font=(UI_FONT,9)).pack(anchor='w',pady=(3,14))
        tk.Label(body,text='禁用只关闭右键菜单入口，内部文件会保留。脚本仍使用本机 Python 和已安装的第三方依赖。',
                 bg=BG3,fg=TEXT2,wraplength=500,justify='left',padx=10,pady=10,font=(UI_FONT,9)).pack(fill='x',pady=(0,16))
        buttons=tk.Frame(body,bg=BG2);buttons.pack(fill='x')
        ActionButton(buttons,text='确认迁入',command=self._confirm,bg=ACCENT2,fg=WHITE,padx=18).pack(side='left')
        ActionButton(buttons,text='取消',command=self.destroy,bg=BG4,fg=TEXT2).pack(side='left',padx=10)
        self.update_idletasks();w=max(580,self.winfo_reqwidth());h=self.winfo_reqheight()
        x=max(0,parent.winfo_x()+(parent.winfo_width()-w)//2);y=max(20,parent.winfo_y()+(parent.winfo_height()-h)//2)
        self.geometry(f'{w}x{h}+{x}+{y}');self.deiconify();self.grab_set()

    def _confirm(self):
        self.result={'move':self.move.get(),'include_folder':self.resources.get()};self.destroy()


class PyMenuManager(tk.Tk):
    def __init__(self):
        super().__init__()
        self.withdraw()
        if IS_MAC:self._file_drop=FileDrop(self,self._on_dropped,lambda text:self._toast(text,AMBER))
        try:
            self.title(f"PyMenu Manager  {VERSION}")
            install_app_icons(self)
            self.configure(bg=BG)
            self.minsize(min(1080,self.winfo_screenwidth()-40),min(660,self.winfo_screenheight()-80))
            self.library = ScriptLibrary(LIBRARY_DIR)
            CONFIG_FILE.parent.mkdir(parents=True,exist_ok=True)
            self.entries   = load_config()
            self.settings  = load_settings()
            appearance.set_mode(appearance.resolve_mode(self.settings.get("theme","dark")))
            self.configure(bg=BG)
            self.cur_emoji = tk.StringVar(value="")
            self.cur_ico   = ""
            self.search_var   = tk.StringVar(value="")
            self.filter_target = "全部"   # 侧边栏当前分类
            self._build_ui()
            self._refresh_list()
            install_tooltips(self)
            self._table_tooltip=Tooltip(self.tree,self._table_tip)
            w=min(1180,self.winfo_screenwidth()-60);h=min(760,self.winfo_screenheight()-100)
            self.geometry(f'{w}x{h}+{max(0,(self.winfo_screenwidth()-w)//2)}+{max(20,(self.winfo_screenheight()-h)//2)}')
            self.deiconify()
            self.update_idletasks()
            if not IS_MAC:self._file_drop=FileDrop(self,self._on_dropped,lambda text:self._toast(text,AMBER))
            else:self._file_drop.enable_window()
            self.after(2000,self._watch_theme)
        except Exception:
            self.destroy()
            raise

    def _toggle_theme(self):
        self._apply_theme('light' if appearance.MODE=='dark' else 'dark')

    def _apply_theme(self,preference,persist=True):
        mode=appearance.resolve_mode(preference)
        changed=self.settings.get('theme')!=preference
        self.settings['theme']=preference
        if persist and changed:
            self._settings_future=save_settings(self.settings,wait=False)
            if getattr(self,'_settings_check_job',None):self.after_cancel(self._settings_check_job)
            self._settings_check_job=self.after(100,self._check_settings_save)
        if mode==appearance.MODE:return
        # All controls remain in place: no destroy/rebuild, registry scan or
        # config rewrite, and no loss of entry selection, focus or scroll.
        appearance.repaint(self,mode)
        self.theme_button.configure(text='亮色' if mode=='dark' else '暗色')
        self._configure_table_style()
        for row in self.tree.get_children():
            entry=self.entries[int(self.tree.item(row,'values')[5])]
            targets=entry.get('targets',[])
            category=targets[0] if len(targets)==1 else '多类型'
            photos,_=self._entry_visual(entry,self.target_colors.get(category,TEXT2),check_files=False)
            self._visuals[row]=photos
        self._selection_changed()

    def _check_settings_save(self):
        self._settings_check_job=None
        future=getattr(self,'_settings_future',None)
        if future is None:return
        if not future.done():self._settings_check_job=self.after(100,self._check_settings_save);return
        try:future.result()
        except Exception:self._toast('主题已切换，但设置保存失败；请检查软件目录的写入权限',AMBER)
        self._settings_future=None

    def destroy(self):
        future=getattr(self,'_settings_future',None)
        if future is not None:
            try:future.result()
            except Exception:pass
        super().destroy()

    def _watch_theme(self):
        if self.settings.get('theme')=='system' and self.grab_current() is None:
            if appearance.resolve_mode('system')!=appearance.MODE:self._apply_theme('system',persist=False)
        self.after(2000,self._watch_theme)

    def _persist_replacement(self, index, candidate):
        updated = list(self.entries)
        updated[index] = dict(candidate)
        save_config(updated, strict=True)
        self.entries[index] = dict(candidate)

    def _open_library_folder(self):
        try:
            self.library.root.mkdir(parents=True,exist_ok=True)
            open_folder(self.library.root)
        except Exception as error:
            messagebox.showerror('打开失败',str(error),parent=self)

    def _embed_selected(self):
        indices = [i for i in self._get_idxs() if self.entries[i].get('storage','external') != 'managed']
        if not indices:
            self._toast('请选择需要迁入的外部脚本',AMBER);return
        if not is_admin() and any(self.entries[i].get('enabled') for i in indices):
            self._toast('更新已启用的全局菜单需要管理员权限',RED);return
        dialog = LibraryImportDialog(self,[self.entries[i] for i in indices])
        self.wait_window(dialog)
        if dialog.result is None:return
        done,issues=0,[]
        for index in indices:
            entry=self.entries[index]
            try:
                candidate,warning=self.library.embed(entry,add_to_registry,
                    lambda new,i=index:self._persist_replacement(i,new),**dialog.result)
                done+=1
                if warning:issues.append(warning)
            except Exception as error:
                issues.append(f'{entry["label"]}：{error}')
        self._set_filter('内部')
        self._toast(f'已迁入 {done} 个脚本，启用/禁用状态保持不变',GREEN if not issues else AMBER)
        if issues:messagebox.showwarning('迁入结果','\n\n'.join(issues[:8]),parent=self)

    def _externalize_selected(self):
        indices=[i for i in self._get_idxs() if self.entries[i].get('storage')=='managed']
        if not indices:
            self._toast('请选择内部脚本',AMBER);return
        if not is_admin() and any(self.entries[i].get('enabled') for i in indices):
            self._toast('更新已启用的全局菜单需要管理员权限',RED);return
        folder=filedialog.askdirectory(title='选择移出位置（每个脚本单独建立资源文件夹）',parent=self)
        if not folder:return
        if not messagebox.askyesno('确认移出',f'将 {len(indices)} 个脚本与资源移出到：\n{folder}\n\n菜单启用状态保持不变，不会覆盖已有文件。',parent=self):return
        done,issues=0,[]
        for index in indices:
            try:
                candidate,warning=self.library.externalize(self.entries[index],folder,add_to_registry,
                    lambda new,i=index:self._persist_replacement(i,new))
                done+=1
                if warning:issues.append(warning)
            except Exception as error:issues.append(str(error))
        self._set_filter('外部');self._toast(f'已移出 {done} 个脚本',GREEN if not issues else AMBER)
        if issues:messagebox.showwarning('移出结果','\n\n'.join(issues[:8]),parent=self)

    def _context_menu(self, event):
        row = self.tree.identify_row(event.y)
        if not row: return
        if row not in self.tree.selection(): self.tree.selection_set(row)
        selected = [self.entries[int(self.tree.item(r, 'values')[5])] for r in self.tree.selection()]
        if getattr(self, '_popup', None) and self._popup.winfo_exists(): self._popup.destroy()
        self._popup = PopupMenu(self, [
            ('迁入内部脚本库', 'folder-input', self._embed_selected, any(e.get('storage') != 'managed' for e in selected), False),
            ('移出内部脚本库', 'folder-output', self._externalize_selected, any(e.get('storage') == 'managed' for e in selected), False),
            ('启用菜单', 'play', self._enable, True, False),
            ('禁用菜单 · 保留文件', 'ban', self._disable, True, False),
            ('编辑菜单', 'pencil', self._edit_entry, len(selected) == 1, False),
            ('打开脚本位置', 'folder-open', self._open_script_location, len(selected) == 1, False),
            ('清空整个内部脚本库…','trash-2',self._clear_managed,True,True),
            ('移除管理记录', 'trash-2', self._remove, True, True),
        ], event.x_root, event.y_root)

    def _build_ui(self):
        self._row_images = {}
        self._icon_cache = {}
        self._icon_stamps = {}
        self._visuals = {}
        self._row_keys = {}
        install_scrolling(self)
        header = tk.Frame(self, bg=BG2)
        header.pack(fill='x')
        brand = tk.Frame(header, bg=BG2); brand.pack(side='left', padx=16, pady=14)
        application_logo_label(brand,bg=BG2).pack(side='left',padx=(0,8))
        tk.Label(brand, text='PyMenu Manager', bg=BG2, fg=TEXT, font=(UI_FONT,14,'bold')).pack(side='left')
        tk.Label(brand, text=VERSION, bg=BG2, fg=ACCENT3, font=(UI_FONT,9,'bold')).pack(side='left',padx=(8,10))
        self.subtitle=tk.Label(brand,text='· Finder 快速操作与脚本库' if IS_MAC else '· Python 脚本右键菜单集成工具',bg=BG2,fg=TEXT2,font=(UI_FONT,9));self.subtitle.pack(side='left')
        actions = tk.Frame(header,bg=BG2); actions.pack(side='right',padx=14)
        self.theme_button=ActionButton(actions,text='亮色' if appearance.MODE=='dark' else '暗色',icon='monitor',command=self._toggle_theme,bg=BG4,fg=TEXT2,minwidth=60,minheight=32,padx=8,pady=3,font=(UI_FONT,9))
        self.theme_button.pack(side='left',padx=(6,0))
        for text,command in [('设置',self._open_settings),('关于',lambda:show_about(self))]:
            ActionButton(actions,text=text,command=command,bg=BG4,fg=TEXT2,minwidth=64,minheight=32,padx=9,pady=3,font=(UI_FONT,9)).pack(side='left',padx=(6,0))
        stats=tk.Frame(header,bg=BG2);stats.pack(side='right',padx=4)
        for field,icon,label,color in [('stat_total','file-code-2','脚本',ACCENT3),('stat_enabled','play','启用',GREEN),('stat_menus','layout-grid','菜单',AMBER)]:
            item=RoundedPanel(stats,bg=BG3);item.pack(side='left',padx=3)
            inner=tk.Frame(item,bg=BG3);inner.pack(padx=8,pady=8)
            icon_label(inner,icon,color,BG3,size=16).pack(side='left',padx=(0,5))
            number=tk.Label(inner,text='0',bg=BG3,fg=color,font=(UI_FONT,11,'bold'));number.pack(side='left');setattr(self,field,number)
            tk.Label(inner,text=label,bg=BG3,fg=TEXT2,font=(UI_FONT,8)).pack(side='left',padx=(4,0))
        tk.Frame(self,bg=BORDER,height=1).pack(fill='x')
        container=tk.Frame(self,bg=BG);container.pack(fill='both',expand=True)
        sidebar=tk.Frame(container,bg=BG2,width=152);sidebar.pack(side='left',fill='y');sidebar.pack_propagate(False)
        tk.Label(sidebar,text='脚本分类',bg=BG2,fg=TEXT3,font=(UI_FONT,9,'bold')).pack(anchor='w',padx=18,pady=(18,10))
        self.cat_buttons={}
        for key,label in ([('全部','全部脚本'),('内部','内部脚本'),('外部','外部脚本'),('文件','右键文件'),('文件夹','右键文件夹')] if IS_MAC else [('全部','全部脚本'),('内部','内部脚本'),('外部','外部脚本'),('文件','右键文件'),('文件夹','右键文件夹'),('文件夹空白','文件夹空白处'),('桌面空白','桌面空白处')]):
            button=ActionButton(sidebar,text=label,command=lambda k=key:self._set_filter(k),bg=BG2,fg=TEXT2,minheight=36,padx=8,font=(UI_FONT,9))
            button.pack(fill='x',padx=10,pady=3);self.cat_buttons[key]=button
        foot=RoundedPanel(sidebar,bg=BG3);foot.pack(side='bottom',fill='x',padx=10,pady=14)
        icon_label(foot,'package',ACCENT3,BG3,size=24).pack(anchor='w',padx=12,pady=(12,0))
        tk.Label(foot,text='内部脚本库',bg=BG3,fg=TEXT,anchor='w',font=(UI_FONT,9,'bold')).pack(fill='x',padx=12,pady=(8,6))
        description=tk.Label(foot,text='禁用仅关闭菜单。\n脚本与资源均保留。',bg=BG3,fg=TEXT3,justify='left',anchor='w',wraplength=100,font=(UI_FONT,9))
        description.pack(fill='x',padx=12)
        foot.bind('<Configure>',lambda e:description.configure(wraplength=max(60,e.width-24)),add='+')
        self.library_description=description
        ActionButton(foot,text='清除内部脚本',command=self._clear_managed,bg=BG4,fg=RED,padx=6,minheight=32).pack(fill='x',padx=10,pady=(10,0))
        ActionButton(foot,text='打开脚本库',command=self._open_library_folder,bg=BG4,fg=TEXT2,padx=8,minheight=34).pack(fill='x',padx=10,pady=12)
        self._paint_sidebar()
        main=tk.Frame(container,bg=BG);main.pack(side='left',fill='both',expand=True);self.main_area=main
        bottom=tk.Frame(main,bg=BG2);bottom.pack(side='bottom',fill='x')
        bar=tk.Frame(bottom,bg=BG2);bar.pack(fill='x',padx=14,pady=(10,5))
        self.bottom_buttons=[]
        operations=[('启用',self._enable,'#19533f'),('禁用',self._disable,'#65431d'),('编辑',self._edit_entry,ACCENT2),
                    ('移除',self._remove,'#713447'),('修复',self._repair_all,'#185a6c'),('打开位置',self._open_script_location,BG4),
                    ('上移',self._move_up,BG4),('下移',self._move_down,BG4),('刷新',self._refresh_list,BG4)]
        for index,(text,cmd,color) in enumerate(operations):
            button=ActionButton(bar,text=text,command=cmd,bg=color,fg=TEXT,minheight=34,minwidth=64,padx=4,pady=4,font=(UI_FONT,9))
            button.grid(row=0,column=index,sticky='ew',padx=2)
            bar.columnconfigure(index,weight=0,uniform='actions');self.bottom_buttons.append(button)
        bar.columnconfigure(9,weight=1)
        self.admin_badge=RoundedPanel(bar,bg='#17392e' if is_admin() else BG3)
        self.admin_badge.grid(row=0,column=10,sticky='e',padx=(8,0))
        icon_label(self.admin_badge,'shield-check',GREEN if is_admin() else AMBER,self.admin_badge.cget('bg'),size=16).pack(side='left',padx=(9,5),pady=8)
        tk.Label(self.admin_badge,text='当前用户' if IS_MAC else ('管理员模式' if is_admin() else '需要提权'),bg=self.admin_badge.cget('bg'),fg=GREEN if is_admin() else AMBER,font=(UI_FONT,9)).pack(side='left',padx=(0,9))
        status=tk.Frame(bottom,bg=BG2);status.pack(fill='x',padx=20,pady=(0,9))
        self.status_lbl=tk.Label(status,text='',bg=BG2,fg=TEXT2,anchor='w',font=(UI_FONT,9));self.status_lbl.pack(side='left',fill='x',expand=True)
        add=RoundedPanel(main,bg=BG3);add.pack(fill='x',padx=16,pady=(14,10))
        heading=tk.Frame(add,bg=BG3);heading.pack(fill='x',padx=16,pady=(12,8))
        tk.Label(heading,text='添加脚本到 Finder 快速操作' if IS_MAC else '添加脚本到右键菜单',bg=BG3,fg=TEXT,font=(UI_FONT,11,'bold')).pack(side='left')
        self.register_now=tk.BooleanVar(value=True)
        CheckButton(heading,text='添加后启用菜单',variable=self.register_now,bg=BG3,fg=TEXT2,font=(UI_FONT,9)).pack(side='right')
        ActionButton(heading,text='批量加载',command=self._batch_load,bg=BG4,fg=TEXT2,minheight=30,pady=3).pack(side='right',padx=(0,12))
        row=tk.Frame(add,bg=BG3);row.pack(fill='x',padx=16,pady=(0,10))
        self.path_var=tk.StringVar();self.label_var=tk.StringVar()
        tk.Label(row,text='脚本路径',bg=BG3,fg=TEXT2,font=(UI_FONT,9)).pack(side='left',padx=(0,10))
        RoundedEntry(row,textvariable=self.path_var,placeholder='选择或拖入 .py / .pyw 脚本…',bg=BG4,fg=TEXT,insertbackground=TEXT,font=(UI_FONT,10)).pack(side='left',fill='x',expand=True)
        ActionButton(row,text='浏览',command=self._browse,bg=BG4,fg=TEXT2).pack(side='left',padx=(8,14))
        tk.Label(row,text='菜单名称',bg=BG3,fg=TEXT2,font=(UI_FONT,9)).pack(side='left',padx=(0,8))
        RoundedEntry(row,textvariable=self.label_var,placeholder='自定义名称（可选）',bg=BG4,fg=TEXT,insertbackground=TEXT,width=17,font=(UI_FONT,10)).pack(side='left')
        row=tk.Frame(add,bg=BG3);row.pack(fill='x',padx=16,pady=(0,12))
        self.icon_pick_btn=ActionButton(row,text='列表图标' if IS_MAC else '选择图标',command=self._open_icon_picker,bg=BG4,fg=TEXT2)
        self.icon_pick_btn.pack(side='left')
        self.icon_prev_lbl=tk.Label(row,text='未选图标',bg=BG3,fg=TEXT3,font=(UI_FONT,9));self.icon_prev_lbl.pack(side='left',padx=(8,10))
        if IS_MAC:Tooltip(self.icon_pick_btn,MAC_ICON_NOTE)
        tk.Frame(row,bg=BORDER2,width=1,height=22).pack(side='left',padx=(0,10))
        tk.Label(row,text='显示在：',bg=BG3,fg=TEXT2,font=(UI_FONT,9)).pack(side='left',padx=(0,8))
        self.chk_file=tk.BooleanVar(value=True);self.chk_folder=tk.BooleanVar(value=True);self.chk_bg=tk.BooleanVar(value=not IS_MAC);self.chk_desk=tk.BooleanVar(value=False)
        for var,label in ([(self.chk_file,'文件'),(self.chk_folder,'文件夹')] if IS_MAC else [(self.chk_file,'文件'),(self.chk_folder,'文件夹'),(self.chk_bg,'文件夹空白'),(self.chk_desk,'桌面空白')]):
            CheckButton(row,text=label,variable=var,bg=BG3,fg=TEXT2,font=(UI_FONT,9)).pack(side='left',padx=(0,12))
        ActionButton(row,text='注册快速操作' if IS_MAC else '注册到右键菜单',command=self._add_entry,bg=ACCENT2,fg=WHITE,minwidth=126,font=(UI_FONT,10,'bold')).pack(side='right')
        if IS_MAC:
            tk.Label(add,text='Finder 仅支持选中文件 / 文件夹；桌面脚本建议迁入内部库。图标仅用于软件列表。',bg=BG3,fg=TEXT3,font=(UI_FONT,8)).pack(anchor='w',padx=16,pady=(0,8))
        toolbar=tk.Frame(main,bg=BG);toolbar.pack(fill='x',padx=16,pady=(0,8))
        tk.Label(toolbar,text='已注册脚本',bg=BG,fg=TEXT,font=(UI_FONT,11,'bold')).pack(side='left')
        self.count_lbl=tk.Label(toolbar,text='',bg=BG,fg=TEXT3,font=(UI_FONT,9));self.count_lbl.pack(side='left',padx=(8,12))
        self._search_trace=self.search_var.trace_add('write',lambda *args:self._queue_search())
        RoundedEntry(toolbar,textvariable=self.search_var,placeholder='搜索脚本名称或路径…',bg=BG3,fg=TEXT,insertbackground=TEXT,width=13,font=(UI_FONT,9)).pack(side='left',fill='x',expand=True,padx=(0,10))
        for text,command in [('导入配置',self._import),('导出配置',self._export)]:
            ActionButton(toolbar,text=text,command=command,bg=BG3,fg=TEAL if '配置' in text else TEXT2,minwidth=70,padx=10).pack(side='left',padx=(0,5))
        row=tk.Frame(main,bg=BG);row.pack(fill='x',padx=16,pady=(0,8))
        ActionButton(row,text='迁入内部',command=self._embed_selected,bg=BG4,fg=ACCENT3,minheight=32).pack(side='left',padx=(0,6))
        ActionButton(row,text='移出内部',command=self._externalize_selected,bg=BG4,fg=TEXT2,minheight=32).pack(side='left')
        self.selected_lbl=tk.Label(row,text='已选 0',bg=BG,fg=TEXT3,font=(UI_FONT,9));self.selected_lbl.pack(side='left',padx=12)
        for text,command in [('全选',self._select_all),('取消选择',self._deselect_all)]:
            ActionButton(row,text=text,command=command,bg=BG3,fg=TEXT2,minwidth=62,minheight=32,padx=8,pady=4,font=(UI_FONT,9)).pack(side='left',padx=(0,5))
        self.target_colors={name:appearance.color(value) for name,value in TARGET_COLORS.items() if not IS_MAC or name in (*MENU_TARGETS,'多类型')}
        for label,color in reversed(list(self.target_colors.items())):
            tk.Label(row,text='● '+label,bg=BG,fg=TARGET_COLORS[label],font=(UI_FONT,8)).pack(side='right',padx=5)
        panel=RoundedPanel(main,bg=BG2);panel.pack(fill='both',expand=True,padx=16,pady=(0,12))
        tree_wrap=tk.Frame(panel,bg=BG2);tree_wrap.pack(fill='both',expand=True,padx=8,pady=8)
        ttk.Style(self).theme_use('clam')
        self._configure_table_style(initial=True)
        cols=('状态','图标','菜单名称','脚本路径','显示在','_idx','存储','操作')
        self.tree=ttk.Treeview(tree_wrap,columns=cols,show='tree headings',style='PM.Treeview',selectmode='extended',displaycolumns=('状态','存储','菜单名称','脚本路径','显示在','操作'))
        self.tree.heading('#0',text='□  图标',anchor='w',command=self._toggle_all);self.tree.column('#0',width=78,minwidth=78,stretch=False)
        for col,width,minimum in [('状态',72,64),('存储',70,64),('菜单名称',185,110),('脚本路径',290,120),('显示在',200,110),('操作',48,48)]:
            anchor='center' if col in ('状态','存储','操作') else 'w'
            self.tree.heading(col,text=col,anchor=anchor);self.tree.column(col,width=width,minwidth=minimum,anchor=anchor,stretch=col in ('菜单名称','脚本路径','显示在'))
        for key,color in self.target_colors.items(): self.tree.tag_configure(key,foreground=color)
        self.tree.tag_configure('off',foreground=appearance.color(TEXT3));self.tree.tag_configure('broken',foreground=appearance.color(AMBER))
        sb=Scrollbar(tree_wrap,command=self.tree.yview);self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side='right',fill='y',padx=(4,0));self.tree.pack(side='left',fill='both',expand=True)
        self.tree.bind('<Button-3>',self._context_menu)
        if IS_MAC:
            self.tree.bind('<Button-2>',self._context_menu)
            self.tree.bind('<Control-Button-1>',self._context_menu)
            self.tree.bind('<Command-a>',lambda e:(self._select_all(),'break')[-1])
        self.tree.bind('<Button-1>',self._table_click)
        self.tree.bind('<Double-1>',self._table_double)
        self.tree.bind('<<TreeviewSelect>>',self._selection_changed)
        self.tree.bind('<Configure>',self._queue_table_fit)
        self.tree.bind('<ButtonRelease-1>',self._fit_table)
        self.tree.bind('<Control-a>',lambda e:(self._select_all(),'break')[-1])

    def _configure_table_style(self,initial=False):
        self.target_colors={name:appearance.color(value) for name,value in TARGET_COLORS.items() if not IS_MAC or name in (*MENU_TARGETS,'多类型')}
        style=ttk.Style(self)
        if initial:
            style.configure('PM.Treeview',rowheight=38,borderwidth=0,font=(UI_FONT,10))
            style.layout('PM.Treeview',[('Treeview.treearea',{'sticky':'nswe'})])
            style.configure('PM.Treeview.Heading',font=(UI_FONT,9,'bold'),padding=(2,10),borderwidth=0,relief='flat')
        style.configure('PM.Treeview',background=appearance.color(BG2),foreground=appearance.color(TEXT),fieldbackground=appearance.color(BG2))
        style.configure('PM.Treeview.Heading',background=appearance.color(BG3),foreground=appearance.color(TEXT2))
        style.map('PM.Treeview.Heading',background=[('active',appearance.color(BG4))],foreground=[('active',appearance.color(TEXT))])
        style.map('Treeview',foreground=[('disabled',appearance.color(TEXT3))])
        style.map('PM.Treeview',background=[('selected',appearance.color('#363052'))],foreground=[])
        if hasattr(self,'tree'):
            for key,stroke in self.target_colors.items():self.tree.tag_configure(key,foreground=stroke)
            self.tree.tag_configure('off',foreground=appearance.color(TEXT3))
            self.tree.tag_configure('broken',foreground=appearance.color(AMBER))

    def _queue_search(self):
        if getattr(self,'_search_job',None):self.after_cancel(self._search_job)
        self._search_job=self.after(100,self._run_search)

    def _run_search(self):
        self._search_job=None
        self._refresh_list()

    def _table_tip(self,event):
        row=self.tree.identify_row(event.y)
        if not row:return ''
        values=self.tree.item(row,'values');entry=self.entries[int(values[5])]
        column=self.tree.identify_column(event.x)
        if column=='#0':return '勾选脚本以批量操作；Shift / Ctrl 也可多选。'
        if column=='#6':return '打开这个脚本的操作菜单。'
        return entry['label']+'\n'+entry['path']+'\n显示在：'+'、'.join(entry.get('targets',[]))

    def _table_click(self,event):
        row=self.tree.identify_row(event.y);column=self.tree.identify_column(event.x)
        if row and column=='#0' and event.x < 33:
            if row in self.tree.selection():self.tree.selection_remove(row)
            else:self.tree.selection_add(row)
            self.tree.focus(row);return 'break'
        if row and column=='#6':
            self._context_menu(event);return 'break'

    def _fit_table(self,event=None):
        if not hasattr(self,'_table_font'):self._table_font=tkfont.Font(self,font=(UI_FONT,10))
        font=self._table_font
        def shorten(text,width):
            if font.measure(text)<=width:return text
            # Preserve the filename end, which usually identifies the script.
            low,high=1,len(text)-1;best='…'
            while low<=high:
                count=(low+high)//2;left=max(1,count//3)
                candidate=text[:left]+'…'+text[-(count-left):] if count>1 else '…'
                if font.measure(candidate)<=width:best=candidate;low=count+1
                else:high=count-1
            return best
        for row in self.tree.get_children():
            values=list(self.tree.item(row,'values'));entry=self.entries[int(values[5])]
            path=('内部库 / '+Path(entry['path']).name) if entry.get('storage')=='managed' else entry['path']
            for position,column,text in [(2,'菜单名称',entry['label']),(3,'脚本路径',path),(4,'显示在',' | '.join(entry.get('targets',[])))]:
                values[position]=shorten(text,max(20,self.tree.column(column,'width')-14))
            if tuple(values)!=self.tree.item(row,'values'):self.tree.item(row,values=values)

    def _queue_table_fit(self,event=None):
        if event is not None:
            if getattr(self,'_last_table_width',None)==event.width:return
            self._last_table_width=event.width
        if getattr(self,'_fit_job',None):self.after_cancel(self._fit_job)
        self._fit_job=self.after_idle(self._finish_table_fit)

    def _finish_table_fit(self):
        self._fit_job=None
        self._fit_table()

    def _table_double(self,event):
        if self.tree.identify_row(event.y) and self.tree.identify_column(event.x) not in ('#0','#6'):self._edit_entry()
        return 'break'

    def _toggle_all(self):
        if len(self.tree.selection()) == len(self.tree.get_children()):self._deselect_all()
        else:self._select_all()

    def _selection_changed(self,event=None):
        selected=set(self.tree.selection())
        for row,images in self._visuals.items():
            if self.tree.exists(row): self.tree.item(row,image=images[row in selected])
        text=f'已选 {len(selected)}'
        if self.selected_lbl.cget('text')!=text:self.selected_lbl.config(text=text)
        heading=('☑' if selected and len(selected)==len(self.tree.get_children()) else '□')+'  图标'
        if self.tree.heading('#0','text')!=heading:self.tree.heading('#0',text=heading)

    def _entry_visual(self,entry,color,check_files=True):
        ico=entry.get('ico_path','');emoji=entry.get('emoji','')
        if check_files:
            try:self._icon_stamps[ico]=Path(ico).stat().st_mtime_ns if ico else None
            except OSError:self._icon_stamps[ico]=None
        stamp=self._icon_stamps.get(ico)
        visual_key=(ico,stamp,color,emoji,appearance.MODE)
        if visual_key in self._row_images:return self._row_images[visual_key]
        key=(ico,stamp)
        icon=None
        if ico:
            if key not in self._icon_cache:
                try:self._icon_cache[key]=ico_photo(self,ico,20)
                except (OSError,ValueError):self._icon_cache[key]=None
            icon=self._icon_cache[key]
        if icon is None and not emoji:
            target=entry.get('targets',[])
            name='file-text' if target==['文件'] else 'folder' if target==['文件夹'] else 'folder-open' if target==['文件夹空白'] else 'monitor' if target==['桌面空白'] else 'file-code-2'
            fallback=(name,color)
            if fallback not in self._icon_cache:self._icon_cache[fallback]=tk.PhotoImage(master=self,data=icon_bytes(name,20,color),format='png')
            icon=self._icon_cache[fallback]
        photos=[]
        for checked in (False,True):
            photo=tk.PhotoImage(master=self,width=58 if icon else 28,height=24)
            check=tk.PhotoImage(master=self,data=checkbox_png(18,appearance.color(ACCENT if checked else '#66617e'),appearance.color('#363052' if checked else BG2),checked),format='png')
            photo.tk.call(str(photo),'copy',str(check),'-to',4,3)
            if icon:photo.tk.call(str(photo),'copy',str(icon),'-to',34,2)
            photos.append(photo)
        visual=(photos,' '+emoji if emoji else '')
        if len(self._row_images)>=256:self._row_images.clear()
        self._row_images[visual_key]=visual
        return visual


    # ── 图标选择 ─────────────────────────────────────────────────────────────

    def _open_icon_picker(self, _=None):
        dlg = IconPickerDialog(self, self.cur_emoji.get(), self.cur_ico)
        self.wait_window(dlg)
        if dlg.result is None: return None
        r = dlg.result
        if r["type"] == "emoji":
            self.cur_emoji.set(r["value"]); self.cur_ico = ""
            self.icon_pick_btn.config(text="已选表情")
            self.icon_prev_lbl.config(text=f"{r['value']}  表情图标", fg=TEXT)
        elif r["type"] == "ico":
            self.cur_ico = r["value"]; self.cur_emoji.set("")
            self.icon_pick_btn.config(text="已选图标")
            self.icon_prev_lbl.config(text=ui_text("🖼") + f" {Path(r['value']).name}", fg=AMBER)
        else:
            self.cur_emoji.set(""); self.cur_ico = ""
            self.icon_pick_btn.config(text="列表图标" if IS_MAC else "选择图标")
            self.icon_prev_lbl.config(text="未选图标", fg=TEXT3)
        return r

    def _edit_entry(self):
        index=self._get_idx()
        if index is None:return
        old=dict(self.entries[index])
        dialog=EditEntryDialog(self,old);self.wait_window(dialog)
        if dialog.result is None:return
        candidate=dict(old,**dialog.result)
        if old.get('enabled') and not is_admin():
            self._toast('修改已启用菜单需要管理员权限',RED);return
        try:
            if old.get('enabled'):
                ok,error=remove_from_registry(old)
                if not ok:raise ValueError(error)
                ok,error=add_to_registry(candidate)
                if not ok:raise ValueError(error)
            self._persist_replacement(index,candidate)
        except Exception as error:
            if old.get('enabled'):
                remove_from_registry(candidate)
                restored,recovery=add_to_registry(old)
                if not restored:error=RuntimeError(str(error)+'；恢复菜单失败：'+recovery)
            messagebox.showerror('更新失败',str(error),parent=self);return
        self._refresh_list();self._toast('已保存，启用/禁用状态保持不变',GREEN)

    def _open_script_location(self):
        """在资源管理器中定位并选中该脚本文件，方便快速找到对应文件。"""
        idx = self._get_idx()
        if idx is None: return
        path = self.entries[idx].get("path", "")
        p = Path(path)
        if not p.exists():
            self._toast("脚本文件不存在，无法定位", RED); return
        try:
            open_folder(p.resolve(),reveal=True)
        except Exception as e:
            self._toast(f"打开失败：{e}", RED)

    # ── 设置 / 侧边栏筛选 ────────────────────────────────────────────────────

    def _open_settings(self):
        dlg = SettingsDialog(self, self.settings, on_change=self._on_settings_changed)
        self.wait_window(dlg)
        self.settings = load_settings()

    def _on_settings_changed(self):
        old_theme=self.settings.get('theme','dark')
        self.settings=load_settings()
        if self.settings.get('theme','dark')!=old_theme:self._apply_theme(self.settings['theme'],persist=False)
        self._toast('设置已应用',GREEN)

    def _set_filter(self, key):
        self.filter_target = key
        self._paint_sidebar()
        self._refresh_list()

    def _paint_sidebar(self):
        for key, btn in self.cat_buttons.items():
            if key == self.filter_target:
                btn.config(bg=ACCENT2, fg=WHITE)
            else:
                btn.config(bg=BG2, fg=TEXT2)

    # ── 事件 ─────────────────────────────────────────────────────────────────

    def _on_dropped(self,paths):
        if self.grab_current() is not None:
            self._toast('请先完成或关闭当前编辑窗口，再拖入脚本',AMBER);return
        if len(paths)!=1:
            self._batch_load(paths);return
        accepted,issues=collect_scripts(paths,self.entries)
        if accepted:
            self.path_var.set(accepted[0]);self.label_var.set(Path(accepted[0]).stem)
            self._toast('已载入拖入的脚本，请确认名称和显示位置后注册',GREEN)
        elif issues:self._toast(issues[0],AMBER)

    def _batch_load(self,paths=None):
        if paths is None:
            paths=filedialog.askopenfilenames(parent=self,title='批量加载 Python 脚本',filetypes=[('Python 脚本',('*.py','*.pyw'))])
        if not paths:return
        try:accepted,issues=collect_scripts(list(paths),self.entries)
        except Exception as error:
            messagebox.showwarning('无法加载',str(error),parent=self);return
        if issues:messagebox.showwarning('部分脚本未加载','\n'.join(issues[:12]),parent=self)
        if not accepted:return
        targets=[name for name,var in [('文件',self.chk_file),('文件夹',self.chk_folder),('文件夹空白',self.chk_bg),('桌面空白',self.chk_desk)] if var.get()]
        dialog=BatchLoadDialog(self,accepted,targets or ['文件'],self.register_now.get(),IconPickerDialog,self._commit_batch)
        self.wait_window(dialog)

    def _commit_batch(self,drafts):
        def write(entry):
            if not is_admin():return False,'启用全局菜单需要管理员权限'
            return add_to_registry(entry)
        self.entries,results=register_batch(self.entries,drafts,write,remove_from_registry,lambda entries:save_config(entries,strict=True))
        self._refresh_list();self._toast(f'批量完成 {sum(ok for ok,_ in results)} / {len(results)} 项',GREEN)
        return results

    def _clear_managed(self):
        try:has_contents=library_has_contents(self.library)
        except Exception as error:
            messagebox.showerror('无法清除内部脚本库',str(error),parent=self);return
        if not has_contents:
            messagebox.showinfo('内部脚本库为空','没有内嵌脚本或残留文件，无需清除。',parent=self);return
        if not is_admin():self._toast('清除全局菜单与内部脚本需要管理员权限',RED);return
        if not messagebox.askyesno('确认清空内部脚本库',
            '将清空整个内部脚本库，包括所有内嵌脚本、资源和残留文件，不受列表选择影响。\n\n'+
            ('整个 pymenu_scripts 文件夹将移到废纸篓，对应快速操作和管理记录会移除。' if IS_MAC else '整个 pymenu_scripts 文件夹将移到 Windows 回收站，对应菜单和管理记录会移除。')+
            '外部脚本不处理，操作前自动备份配置。\n\n确定清空？',parent=self):return
        try:
            backup_dir=APP_DIR/'pymenu_backups'
            if backup_dir.is_symlink() or backup_dir.is_junction():raise ValueError('配置备份目录不能是链接')
            backup_dir.mkdir(exist_ok=True)
            backup=backup_dir/f'clear-config-{time.time_ns()}.json'
            atomic_write(backup,json.dumps(self.entries,ensure_ascii=False,indent=2).encode('utf-8'))
        except Exception as error:
            messagebox.showerror('备份失败，已取消清除',str(error),parent=self);return
        try:
            self.entries,warning=recycle_library(self.entries,self.library,remove_from_registry,add_to_registry,
                lambda entries:save_config(entries,strict=True),recycle_folder,check_registry_exists)
        except Exception as error:
            messagebox.showerror('清空内部脚本库失败',str(error),parent=self);return
        self._refresh_list();self._toast('内部脚本库已移到回收站，配置备份在 pymenu_backups',AMBER if warning else GREEN)
        if warning:messagebox.showwarning('请检查回收站',warning,parent=self)

    def _browse(self):
        p = filedialog.askopenfilename(
            title="选择 Python 脚本",
            filetypes=[("Python 脚本", "*.py"), ("所有文件", "*.*")])
        if p:
            self.path_var.set(p)
            if not self.label_var.get():
                self.label_var.set(Path(p).stem)

    def _add_entry(self):
        path=self.path_var.get().strip();label=self.label_var.get().strip()
        try:
            path=script_path(path,must_exist=True)
            if any(os.path.normcase(e['path'])==os.path.normcase(path) for e in self.entries):
                self._toast('该脚本已添加过了',AMBER);return
            enabled=self.register_now.get()
            if enabled and not is_admin():
                self._toast('启用全局菜单需要管理员权限',RED);return
            entry=validate_entry({'path':path,'label':label or Path(path).stem,'emoji':self.cur_emoji.get(),
                                  'ico_path':self.cur_ico,
                                  'targets':[name for name,var in [('文件',self.chk_file),('文件夹',self.chk_folder),('文件夹空白',self.chk_bg),('桌面空白',self.chk_desk)] if var.get()],
                                  'enabled':enabled,'reg_key':''},must_exist=True)
            if enabled:
                ok,error=add_to_registry(entry)
                if not ok: raise ValueError(error)
            try:
                save_config(self.entries+[entry],strict=True)
            except Exception:
                if enabled: remove_from_registry(entry)
                raise
            self.entries.append(entry)
            self.path_var.set('');self.label_var.set('');self.cur_emoji.set('');self.cur_ico=''
            self.icon_pick_btn.config(text='选择图标');self.icon_prev_lbl.config(text='未选图标',fg=TEXT3)
            self._refresh_list()
            self._toast('已添加脚本；可选中后迁入内部库'+('，右键菜单已启用' if enabled else '，当前未启用菜单'),GREEN)
        except Exception as error:
            messagebox.showerror('添加失败',str(error),parent=self)

    def _refresh_list(self):
        selected_keys={self._row_keys.get(r) for r in self.tree.selection()}
        old_scroll=self.tree.yview()[0]
        self.tree.delete(*self.tree.get_children())
        self._visuals.clear()
        self._row_keys.clear()
        restore=[]
        total = len(self.entries)
        enabled_count = 0
        menu_count = 0
        broken_count = 0
        keyword = self.search_var.get().strip().lower() if hasattr(self, "search_var") else ""
        cat = getattr(self, "filter_target", "全部")
        shown = 0
        for idx, e in enumerate(self.entries):
            exists  = check_registry_exists(e)
            enabled = e.get("enabled", True) and exists
            file_missing = not Path(e["path"]).exists()
            if file_missing: broken_count += 1
            if enabled:
                enabled_count += 1
                menu_count += len(e.get("targets", []))

            if (cat == "内部" and e.get("storage", "external") != "managed") or (cat == "外部" and e.get("storage", "external") == "managed"):
                continue
            if cat not in ("全部", "内部", "外部") and cat not in e.get("targets", []):
                continue
            if keyword and keyword not in e["label"].lower() and keyword not in e["path"].lower():
                continue
            shown += 1

            emoji = e.get("emoji", ""); ico = e.get("ico_path", "")
            if file_missing:
                status_txt, tag = ui_text("⚠ 路径失效"), "broken"
            elif e.get('enabled',True) and not exists:
                status_txt, tag = '待修复', 'broken'
            else:
                status_txt, tag = ("● 启用" if enabled else "○ 禁用"), ("on" if enabled else "off")
            targets=e.get('targets',[])
            category=targets[0] if len(targets)==1 else '多类型'
            color=self.target_colors.get(category,TEXT2)
            tag='broken' if tag=='broken' else ('off' if not enabled else category)
            photos,glyph=self._entry_visual(e,color)
            row=self.tree.insert('', 'end', image=photos[0],text=glyph,
                             values=(status_txt,emoji if emoji else ('ICO' if ico else '—'),e['label'],
                                     ('内部库 / '+Path(e['path']).name) if e.get('storage')=='managed' else e['path'],
                                     ' | '.join(targets),idx,'内部库' if e.get('storage')=='managed' else '外部引用','•••'),tags=(tag,))
            self._visuals[row]=photos
            self._row_keys[row]=e.get('reg_key')
            if e.get('reg_key') in selected_keys:restore.append(row)
        self.tree.selection_set(restore)
        self.tree.yview_moveto(old_scroll)
        self._selection_changed()
        self._fit_table()
        if shown != total:
            self.count_lbl.config(text=f"显示 {shown} / {total} 个脚本")
        else:
            self.count_lbl.config(text=f"{total} 个脚本")
        if broken_count:
            self.count_lbl.config(text=self.count_lbl.cget('text')+f' · {broken_count} 失效')
        if hasattr(self, "stat_total"):
            self.stat_total.config(text=str(total))
            self.stat_enabled.config(text=str(enabled_count))
            self.stat_menus.config(text=str(menu_count))

    def _select_all(self):
        self.tree.selection_set(self.tree.get_children())
        self._selection_changed()

    def _deselect_all(self):
        self.tree.selection_remove(self.tree.get_children())
        self._selection_changed()

    def _get_idxs(self):
        """返回当前所有选中行对应的 entries 下标列表，未选则提示。"""
        sel = self.tree.selection()
        if not sel:
            self._toast("请先选择至少一个脚本（支持 Shift/Ctrl 多选）", AMBER)
            return []
        return [int(self.tree.item(s, "values")[5]) for s in sel]

    def _get_idx(self):
        """兼容单选场景（换图标用），只允许选一个。"""
        idxs = self._get_idxs()
        if not idxs: return None
        if len(idxs) > 1:
            self._toast("换图标只能选一个脚本", AMBER); return None
        return idxs[0]

    def _move_entry(self, direction):
        """
        在完整列表（self.entries，决定配置文件里的保存顺序）里上移/下移选中的脚本。
        为避免"筛选/搜索时看到的顺序"和"实际列表顺序"对不上导致移错，筛选或搜索
        状态下不允许调整顺序，需要先清空搜索框、切回"全部脚本"分类。
        """
        if getattr(self, "filter_target", "全部") != "全部" or self.search_var.get().strip():
            self._toast("筛选/搜索状态下无法调整顺序，请先清空搜索框并切换到「全部脚本」", AMBER)
            return
        idx = self._get_idx()
        if idx is None: return
        new_idx = idx + direction
        if new_idx < 0 or new_idx >= len(self.entries):
            return
        self.entries[idx], self.entries[new_idx] = self.entries[new_idx], self.entries[idx]
        save_config(self.entries)
        self._refresh_list()
        for item in self.tree.get_children():
            if int(self.tree.item(item, "values")[5]) == new_idx:
                self.tree.selection_set(item)
                self.tree.see(item)
                break

    def _move_up(self):   self._move_entry(-1)
    def _move_down(self): self._move_entry(1)

    def _enable(self):
        idxs = self._get_idxs()
        if not idxs: return
        if not is_admin(): self._toast("需要管理员权限", RED); return
        ok_c = skip_c = err_c = 0
        for idx in idxs:
            e = self.entries[idx]
            if e.get("enabled") and check_registry_exists(e):
                skip_c += 1; continue
            e["enabled"] = True
            ok, err = add_to_registry(e)
            if ok: ok_c += 1
            else:
                remove_from_registry(e)  # Clear any targets written before a partial failure.
                e["enabled"] = False; err_c += 1
        save_config(self.entries); self._refresh_list()
        parts = []
        if ok_c:   parts.append(f"✅ 启用 {ok_c} 个")
        if skip_c: parts.append(f"已是启用 {skip_c} 个")
        if err_c:  parts.append(f"失败 {err_c} 个")
        self._toast("  ".join(parts), GREEN if not err_c else AMBER)

    def _disable(self):
        idxs = self._get_idxs()
        if not idxs: return
        if not is_admin(): self._toast("需要管理员权限", RED); return
        ok_c = skip_c = err_c = 0
        for idx in idxs:
            e = self.entries[idx]
            if not e.get("enabled") and not check_registry_exists(e):
                skip_c += 1; continue
            ok, _ = remove_from_registry(e)
            if ok: e["enabled"] = False; ok_c += 1
            else: err_c += 1
        save_config(self.entries); self._refresh_list()
        parts = []
        if ok_c:   parts.append(f"⏸ 禁用 {ok_c} 个")
        if skip_c: parts.append(f"已是禁用 {skip_c} 个")
        if err_c:  parts.append(f"失败 {err_c} 个")
        self._toast("  ".join(parts), AMBER if not err_c else RED)

    def _remove(self):
        idxs = self._get_idxs()
        if not idxs: return
        labels = [self.entries[i]["label"] for i in idxs]
        tip = f"确定移除以下 {len(idxs)} 个菜单项？\n\n" + "\n".join(f"· {l}" for l in labels[:8])
        if len(labels) > 8: tip += f"\n... 等共 {len(labels)} 个"
        tip += '\n\n只移除管理记录和菜单，不删除脚本文件。内部脚本如需带出，建议先使用“移出内部”。'
        if not messagebox.askyesno("确认移除", tip): return
        if not is_admin(): self._toast("需要管理员权限", RED); return
        for idx in sorted(idxs, reverse=True):
            ok, err = remove_from_registry(self.entries[idx])
            if not ok:
                self._toast(f"移除失败，已保留配置：{err}", RED)
                return
            self.entries.pop(idx)
        save_config(self.entries); self._refresh_list()
        self._toast(f"已移除 {len(idxs)} 个菜单项", TEXT2)

    def _repair_all(self):
        """
        修复：
        1）路径已失效的脚本（文件被移动/改名） → 弹出批量修复窗口，
           支持"选择文件夹自动按文件名匹配"或逐行手动重新指定新路径；
        2）路径仍有效、但可能是注册表项丢失/异常的脚本 → 直接重新写入注册表。
        """
        if not is_admin(): self._toast("需要管理员权限", RED); return
        idxs = self._get_idxs()
        targets = [self.entries[i] for i in idxs] if idxs else \
                  [e for e in self.entries if e.get("enabled", True)]
        if not targets:
            self._toast("没有可修复的菜单项", AMBER); return

        for entry in targets:
            if entry.get('storage')=='managed':
                relocated=LIBRARY_DIR / entry['managed_id'] / Path(entry['path']).name
                if relocated.is_file():
                    entry['path']=str(relocated)

        broken  = [e for e in targets if not Path(e["path"]).exists()]
        healthy = [e for e in targets if Path(e["path"]).exists()]

        if broken:
            dlg = _BatchPathFixDialog(self, broken, context="repair")
            self.wait_window(dlg)
            for i, e in enumerate(broken):
                new_path = dlg.results.get(i)
                if new_path:
                    ok,error=remove_from_registry(e)
                    if not ok:
                        self._toast('旧菜单移除失败：'+error,RED);continue
                    if e.get('storage')=='managed':
                        folder=LIBRARY_DIR/e['managed_id']
                        if Path(new_path).absolute().parent != folder.absolute():
                            e['storage']='external';e.pop('managed_id',None);e.pop('source_path',None)
                    e["path"]    = new_path
                    e["reg_key"] = ""                # 清空，按新文件名重新生成 key
                    healthy.append(e)                # 重新定位成功，纳入下面统一重新注册
                # 未指定新路径（跳过）的，维持原样，不做处理

        ok_c = err_c = 0
        for e in healthy:
            if not e.get('enabled',True):
                ok_c+=1;continue
            ok,error=remove_from_registry(e)
            if ok:ok, _ = add_to_registry(e)
            if ok: ok_c += 1
            else:  err_c += 1
        save_config(self.entries); self._refresh_list()
        scope = f"选中 {len(targets)} 个" if idxs else f"全部 {len(targets)} 个"
        if err_c == 0:
            self._toast(f"✅ 修复完成（{scope}）", GREEN)
        else:
            self._toast(f"⚠ 修复完成：{ok_c} 成功 / {err_c} 失败", AMBER)

    # ── 导出 / 导入 ──────────────────────────────────────────────────────────

    def _export(self):
        ok, result = export_config(self.entries, self)
        if ok:
            self._toast(f"✅ 已导出到：{Path(result).name}", GREEN)
        elif result != "已取消":
            self._toast(f"导出失败：{result}", RED)

    def _import(self):
        if not is_admin(): self._toast("需要管理员权限", RED); return
        imported, skipped = import_config(self, self.entries)
        if imported is None: return          # 用户取消选文件

        if not imported and not skipped:
            self._toast("没有新的条目可导入（全部已存在或文件为空）", AMBER); return

        ok_c = err_c = 0
        for item in imported:
            if item.get("storage") == "managed":
                item = {k:v for k,v in item.items() if k not in ("managed_id", "source_path")}
                item["storage"] = "external"
            ok, _ = add_to_registry(item) if item.get("enabled", True) else (True, "")
            if ok:
                self.entries.append(item); ok_c += 1
            else:
                err_c += 1

        save_config(self.entries); self._refresh_list()

        msg_parts = []
        if ok_c:      msg_parts.append(f"✅ 成功导入 {ok_c} 个")
        if err_c:     msg_parts.append(f"注册失败 {err_c} 个")
        if skipped:   msg_parts.append(f"跳过 {len(skipped)} 个")
        self._toast("  ".join(msg_parts), GREEN if not err_c else AMBER)

        if skipped:
            messagebox.showinfo("跳过的条目",
                                "以下条目因路径无效被跳过：\n\n" +
                                "\n".join(f"· {s}" for s in skipped),
                                parent=self)

    def _toast(self, msg, color=TEXT2):
        self.status_lbl.config(text=msg, fg=color)
        self.after(3500, lambda: self.status_lbl.config(text="", fg=TEXT2))

# ── 入口 ─────────────────────────────────────────────────────────────────────

def main():
    if sys.argv[1:]==['--smoke-test']:
        # Exercise the packaged GUI without UAC or changing real config/registry.
        global CONFIG_FILE, SETTINGS_FILE, ICON_DIR, LIBRARY_DIR
        # macOS /var is a symlink; use the canonical temp parent for path checks.
        temp_parent = Path(tempfile.gettempdir()).resolve() if IS_MAC else None
        with tempfile.TemporaryDirectory(prefix="pymenu-smoke-", dir=temp_parent) as directory:
            CONFIG_FILE = Path(directory) / "config.json"
            SETTINGS_FILE = Path(directory) / "settings.json"
            ICON_DIR = Path(directory) / "icons"
            LIBRARY_DIR = Path(directory) / 'pymenu_scripts'
            window = PyMenuManager()
            if IS_MAC and not window._file_drop.window_enabled:
                window.destroy()
                raise RuntimeError('Mac 窗口拖拽组件未加载')
            window.after(1200, window.destroy)
            window.mainloop()
        return
    if not is_admin():
        rerun_as_admin()
        sys.exit()
    PyMenuManager().mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log = APP_DIR / "pymenu_error.log"
        log.write_text(traceback.format_exc(), encoding="utf-8")
        tk.Tk().withdraw()
        messagebox.showerror("启动失败", f"程序出错，详情见：\n{log}")
