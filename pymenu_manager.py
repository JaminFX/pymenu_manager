# ====================================================================
# [修改日志 / Modification Log]
# 修改时间: 2026-06-02 16:16:51
# 修复项目:
#   1. 开启 Windows 进程级高 DPI 适配（解决高分屏窗口发虚、边缘毛刺问题）
#   2. 升级安全级组件拦截重绘器 -> 统一重写并净化字族为【Microsoft YaHei UI】
#   3. 完美剥离并清洗 CustomTkinter 底层向原生 Tkinter 传递的显式字族设定
# 
# 🛠️ 本工具由 Gemin 倾力开发 | 💡 创意概念来自 JaminFX
# ====================================================================

import os
import sys
import ctypes

# 🛡️ 注入1：Windows 高分屏抗锯齿清晰化开启
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "1"
os.environ["QT_ENABLE_HIGHDPI_SCALING"] = "1"

# 🛡️ 注入2：解耦级组件字族剥离与动态重绘机制
try:
    import tkinter as _vfr_tk
    
    def _vfr_smart_patch_font(font_attr, target_family="Microsoft YaHei UI"):
        if not font_attr:
            return (target_family, 10)
        if isinstance(font_attr, (tuple, list)):
            font_list = list(font_attr)
            if len(font_list) > 0:
                font_list[0] = target_family
            return tuple(font_list)
        if isinstance(font_attr, str):
            parts = font_attr.split()
            if parts:
                parts[0] = target_family
                return " ".join(parts)
        return font_attr

    _vfr_intercept_widgets = ['Label', 'Button', 'Entry', 'Text', 'Checkbutton', 'Radiobutton', 'Listbox', 'Spinbox']
    for _vfr_w_name in _vfr_intercept_widgets:
        if hasattr(_vfr_tk, _vfr_w_name):
            _vfr_orig_widget = getattr(_vfr_tk, _vfr_w_name)
            class _VFR_PatchedWidget(_vfr_orig_widget):
                def __init__(self, master=None, cnf=None, **kw):
                    if cnf is None: cnf = {}
                    for k in list(cnf.keys()): kw[k] = cnf[k]
                    if 'font' in kw:
                        kw['font'] = _vfr_smart_patch_font(kw['font'])
                    super().__init__(master, cnf={}, **kw)
                
                def configure(self, cnf=None, **kw):
                    if cnf is None: cnf = {}
                    for k in list(cnf.keys()): kw[k] = cnf[k]
                    if 'font' in kw:
                        kw['font'] = _vfr_smart_patch_font(kw['font'])
                    return super().configure(cnf={}, **kw)
                config = configure
            setattr(_vfr_tk, _vfr_w_name, _VFR_PatchedWidget)

    _vfr_orig_Tk = _vfr_tk.Tk
    class _VFR_PatchedTk(_vfr_orig_Tk):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.option_add("*Font", ("Microsoft YaHei UI", 10))
    _vfr_tk.Tk = _VFR_PatchedTk
except Exception:
    pass

# ==================== 以下为原作者脚本正文（未改动任何逻辑） ===================
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PyMenu Manager v3.6
===================
概念：JaminFX
开发：Claude (Anthropic)
"""

import os
import re
import sys
import json
import ctypes
import shutil
import traceback
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path

try:
    import winreg
    WINREG_OK = True
except ImportError:
    WINREG_OK = False

VERSION = "v3.6"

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
TEXT2   = "#8884aa"
TEXT3   = "#4a4768"
WHITE   = "#ffffff"

EMOJI_GROUPS = {
    "工具 & 开发": ["⚡","🔧","🛠","⚙️","🔨","🪛","🔩","💡","🖥","💻","🖱","⌨️","📟","🖨","📡","🔌","🔋","💾","💿","📀"],
    "文件 & 文档": ["📄","📃","📋","📁","📂","🗂","📑","📊","📈","📉","🗒","🗓","📌","📍","🖇","📎","✂️","🗃","🗄","🗑"],
    "音视频 & 媒体": ["🎬","🎵","🎶","🎤","🎧","🎸","🎹","🎺","🎻","🥁","📻","📷","📸","📹","🎥","📽","🎞","📺","📼","🔊"],
    "箭头 & 符号": ["▶️","⏩","⏭","🔁","🔄","↩️","↪️","⬆️","⬇️","➡️","⬅️","🔃","✅","❌","⭐","🌟","💫","✨","🔥","⚠️"],
    "其他常用": ["🚀","🎯","🏆","🥇","🎁","🔑","🗝","🔒","🔓","👁","🧠","💎","🌈","🧩","🎲","🃏","🪄","🔮","🧲","📡"],
}

def safe_text(text: str) -> str:
    """
    过滤掉 Tcl/Tk 不支持的 Unicode 代理对字符（U+10000 以上的 emoji）。
    用于注册表菜单名称写入，防止 TclError: character U+1fXXX above range。
    """
    return "".join(c for c in text if ord(c) <= 0xFFFF)

def _tcl_supports_emoji() -> bool:
    """
    检测当前 Tcl/Tk 是否支持 U+FFFF 以上的 emoji（需要 Tk >= 8.6.6）。
    Python 3.6 自带 Tk 8.5/8.6 早期版本通常不支持。
    """
    try:
        import tkinter as _tk
        r = _tk.Tk(); r.withdraw()
        ver = r.tk.eval("info patchlevel")
        r.destroy()
        parts = [int(x) for x in ver.split(".")]
        # 8.6.6+ 才稳定支持 U+10000 以上字符
        return parts >= [8, 6, 6]
    except Exception:
        return False

TCL_EMOJI_OK = _tcl_supports_emoji()

def ui_text(text: str) -> str:
    """
    用于 UI 控件文字：老版本 Tk 不支持高位 emoji 时自动过滤，避免启动崩溃。
    高位 emoji（如 🔒🔓🚀🎯 等 U+1F000+）在不支持的环境下会被去掉。
    """
    if TCL_EMOJI_OK:
        return text
    return safe_text(text)

ICON_DIR    = Path(__file__).parent / "pymenu_icons"
CONFIG_FILE = Path(__file__).parent / "pymenu_config.json"

def _is_real_python(path: str) -> bool:
    """排除 Windows 商店版占位符（WindowsApps 目录下的 shim）。"""
    p = Path(path)
    if not p.exists():
        return False
    if "windowsapps" in str(p).lower():
        return False
    return True

def _find_python_exe():
    """
    打包成 EXE 后 sys.executable 指向 EXE 自身，需要找真正的 python.exe。
    优先级：sys.executable（未打包时）> 注册表 > PATH > 常见路径扫描
    """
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

    return "python.exe"

PYTHON_EXE = _find_python_exe()
REG_ROOTS   = {
    "文件":       r"*\shell",
    "文件夹":     r"Directory\shell",
    "文件夹空白": r"Directory\Background\shell",
    "桌面空白":   r"DesktopBackground\shell",
}

# ── 管理员 ────────────────────────────────────────────────────────────────────

def is_admin():
    try: return ctypes.windll.shell32.IsUserAnAdmin()
    except: return False

def rerun_as_admin():
    ctypes.windll.shell32.ShellExecuteW(
        None, "runas", sys.executable,
        f'"{os.path.abspath(sys.argv[0])}"', None, 1)

# ── 注册表 ────────────────────────────────────────────────────────────────────

def make_reg_key(path):
    return "PyMenu_" + re.sub(r"[^a-zA-Z0-9_]", "_", Path(path).stem)

def add_to_registry(entry):
    if not WINREG_OK: return False, "winreg 不可用"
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
    if not WINREG_OK: return False, "winreg 不可用"
    key_name = entry.get("reg_key", "")
    if not key_name: return True, ""
    def del_tree(hive, path):
        try:
            with winreg.OpenKey(hive, path, 0, winreg.KEY_READ | winreg.KEY_WRITE) as k:
                while True:
                    try: del_tree(hive, f"{path}\\{winreg.EnumKey(k, 0)}")
                    except OSError: break
            winreg.DeleteKey(hive, path)
        except FileNotFoundError: pass
    try:
        for t in entry.get("targets", ["文件", "文件夹", "文件夹空白"]):
            del_tree(winreg.HKEY_CLASSES_ROOT, f"{REG_ROOTS[t]}\\{key_name}")
        return True, ""
    except PermissionError: return False, "权限不足"
    except Exception as e: return False, str(e)

def check_registry_exists(entry):
    if not WINREG_OK: return False
    k = entry.get("reg_key", "")
    if not k: return False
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

def load_config():
    if CONFIG_FILE.exists():
        try: return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except: pass
    return []

def save_config(entries):
    try:
        CONFIG_FILE.write_text(
            json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e: print(f"保存失败: {e}")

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
        Path(path).write_text(
            json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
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
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception as e:
        messagebox.showerror("导入失败", f"文件读取失败：\n{e}", parent=parent_win)
        return None, None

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

    return ok_items, skipped


class _BatchPathFixDialog(tk.Toplevel):
    """
    批量路径修复窗口：一次显示所有失效脚本，支持：
      - 扫描文件夹：自动按文件名匹配
      - 每行手动浏览指定
      - 跳过单行 / 全部跳过
    """
    def __init__(self, parent, broken_items):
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
        tk.Label(hdr, text=f"发现 {n} 个脚本路径已失效",
                 bg=BG2, fg=TEXT, font=("Microsoft YaHei", 10, "bold")).pack(side="left")

        # ── 扫描文件夹区 ──
        scan_f = tk.Frame(self, bg=BG3); scan_f.pack(fill="x", padx=20, pady=(0, 10))
        tk.Label(scan_f, text="📂 扫描文件夹自动匹配同名脚本：",
                 bg=BG3, fg=TEXT2, font=("Microsoft YaHei", 8)).pack(side="left", padx=(10, 6), pady=8)
        tk.Button(scan_f, text="选择文件夹扫描",
                  command=self._scan_folder,
                  bg=ACCENT2, fg=WHITE, relief="flat",
                  font=("Microsoft YaHei", 8, "bold"),
                  padx=10, pady=4, cursor="hand2").pack(side="left")
        self.scan_lbl = tk.Label(scan_f, text="", bg=BG3, fg=GREEN,
                                 font=("Microsoft YaHei", 8))
        self.scan_lbl.pack(side="left", padx=10)

        # ── 底部按钮（先 pack，确保始终可见）──
        bf = tk.Frame(self, bg=BG2); bf.pack(side="bottom", fill="x", padx=20, pady=(4, 14))
        tk.Frame(self, bg=BORDER, height=1).pack(side="bottom", fill="x")
        tk.Button(bf, text="全部跳过", command=self._skip_all,
                  bg=BG3, fg=TEXT2, relief="flat",
                  font=("Microsoft YaHei", 9),
                  padx=14, pady=6, cursor="hand2").pack(side="left")
        tk.Button(bf, text="✅  确认导入", command=self._confirm,
                  bg=ACCENT2, fg=WHITE, relief="flat",
                  font=("Microsoft YaHei", 9, "bold"),
                  padx=20, pady=6, cursor="hand2").pack(side="right")

        # ── 滚动列表区（后 pack，fill+expand 占满剩余空间）──
        canvas_wrap = tk.Frame(self, bg=BG2)
        canvas_wrap.pack(fill="both", expand=True, padx=20, pady=(0, 4))

        canvas = tk.Canvas(canvas_wrap, bg=BG2, highlightthickness=0)
        scrollbar = tk.Scrollbar(canvas_wrap, orient="vertical", command=canvas.yview)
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

        # 鼠标滚轮
        def _scroll(e):
            canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")
        canvas.bind_all("<MouseWheel>", _scroll)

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
                 bg=BG3, fg=TEXT, font=("Microsoft YaHei", 9, "bold")).pack(side="left")
        # 状态标签（匹配成功时变绿）
        status_lbl = tk.Label(info, text="❌ 路径失效",
                              bg=BG3, fg=RED, font=("Microsoft YaHei", 8))
        status_lbl.pack(side="right")

        tk.Label(row, text=old_path,
                 bg=BG3, fg=TEXT3, font=("Consolas", 7),
                 anchor="w").pack(fill="x", padx=10, pady=(0, 4))

        # 输入框 + 浏览 + 跳过
        pf = tk.Frame(row, bg=BG3); pf.pack(fill="x", padx=10, pady=(0, 8))
        var = tk.StringVar()
        entry_w = tk.Entry(pf, textvariable=var,
                           bg=BG4, fg=TEXT, insertbackground=TEXT,
                           relief="flat", font=("Consolas", 8),
                           highlightthickness=1, highlightbackground=BORDER,
                           highlightcolor=ACCENT)
        entry_w.pack(side="left", fill="x", expand=True, ipady=3)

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

        tk.Button(pf, text="浏览", command=_browse,
                  bg=BG4, fg=TEXT2, relief="flat",
                  font=("Microsoft YaHei", 8),
                  padx=8, pady=3, cursor="hand2").pack(side="left", padx=(6, 4))
        tk.Button(pf, text="跳过", command=_skip_row,
                  bg=BG4, fg=TEXT3, relief="flat",
                  font=("Microsoft YaHei", 8),
                  padx=8, pady=3, cursor="hand2").pack(side="left")

        self.row_vars.append((var, status_lbl))

    def _scan_folder(self):
        folder = filedialog.askdirectory(title="选择要扫描的文件夹")
        if not folder:
            return
        # 递归扫描所有 .py 文件，建立 文件名→路径 映射
        py_map = {}
        for p in Path(folder).rglob("*.py"):
            py_map[p.name.lower()] = str(p)

        matched = 0
        for i, item in enumerate(self.broken):
            orig_name = Path(item["path"]).name.lower()
            if orig_name in py_map:
                var, lbl = self.row_vars[i]
                var.set(py_map[orig_name])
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
    win = tk.Toplevel(parent)
    win.title("关于 PyMenu Manager")
    win.configure(bg=BG2)
    win.resizable(False, False)
    win.grab_set()

    w, h = 440, 540
    win.update_idletasks()
    px = parent.winfo_x() + (parent.winfo_width()  - w) // 2
    py = parent.winfo_y() + (parent.winfo_height() - h) // 2
    win.geometry(f"{w}x{h}+{px}+{py}")

    tk.Frame(win, bg=ACCENT, height=3).pack(fill="x")

    body = tk.Frame(win, bg=BG2)
    body.pack(fill="both", expand=True, padx=30, pady=22)

    # 图标
    ib = tk.Frame(body, bg=ACCENT2, width=56, height=56)
    ib.pack(); ib.pack_propagate(False)
    tk.Label(ib, text="⚡", bg=ACCENT2, fg=WHITE,
             font=("Segoe UI Emoji", 26)).pack(expand=True)

    tk.Label(body, text="PyMenu Manager",
             bg=BG2, fg=TEXT,
             font=("Microsoft YaHei", 18, "bold")).pack(pady=(10, 0))
    tk.Label(body, text=VERSION,
             bg=BG2, fg=ACCENT3,
             font=("Consolas", 11)).pack(pady=(2, 14))

    tk.Frame(body, bg=BORDER, height=1).pack(fill="x", pady=(0, 14))

    # 信息行
    for label, value, color in [
        ("概念 / 出品", "JaminFX",                          AMBER),
        ("开发",        "Claude · Anthropic",                TEXT2),
        ("系统",        "Windows 10 / 11",                   TEXT2),
        ("用途",        "Python 脚本右键菜单集成管理",        TEXT2),
        ("协议",        "MIT License · 免费开源",            GREEN),
        ("Python",      PYTHON_EXE,                          TEXT3),
        ("注册表",      r"HKEY_CLASSES_ROOT\*\shell 等",      TEXT3),
        ("配置文件",    str(CONFIG_FILE),                    TEXT3),
    ]:
        row = tk.Frame(body, bg=BG2)
        row.pack(fill="x", pady=3)
        tk.Label(row, text=label,
                 bg=BG2, fg=TEXT3,
                 font=("Microsoft YaHei", 9),
                 width=9, anchor="e").pack(side="left")
        # 长路径截断显示
        disp = value if len(value) <= 42 else "..." + value[-39:]
        tk.Label(row, text=disp,
                 bg=BG2, fg=color,
                 font=("Microsoft YaHei", 9, "bold") if color != TEXT3 else ("Consolas", 8),
                 anchor="w").pack(side="left", padx=(12, 0))

    tk.Frame(body, bg=BORDER, height=1).pack(fill="x", pady=(14, 12))

    tk.Label(body,
             text="将 Python 脚本一键集成到 Windows 右键菜单\n支持文件、文件夹、文件夹空白处、桌面空白\n支持 Emoji 图标和自定义 .ico 文件\n\nMIT License  ·  概念出品 JaminFX  ·  开发 Claude · Anthropic",
             bg=BG2, fg=TEXT3,
             font=("Microsoft YaHei", 8),
             justify="center").pack()

    tk.Button(body, text="关闭",
              command=win.destroy,
              bg=ACCENT2, fg=WHITE, relief="flat",
              font=("Microsoft YaHei", 9, "bold"),
              padx=24, pady=6, cursor="hand2").pack(pady=(14, 0))

    tk.Frame(win, bg=ACCENT2, height=3).pack(fill="x", side="bottom")

# ── 图标选择弹窗 ──────────────────────────────────────────────────────────────

class IconPickerDialog(tk.Toplevel):
    def __init__(self, parent, cur_emoji="", cur_ico=""):
        super().__init__(parent)
        self.title("选择图标")
        self.configure(bg=BG2)
        self.resizable(False, False)
        self.grab_set()
        self.result    = None
        self.sel_emoji = tk.StringVar(value=cur_emoji)
        self.ico_var   = tk.StringVar(value=cur_ico)
        w, h = 620, 540
        self.update_idletasks()
        px = parent.winfo_x() + (parent.winfo_width()  - w) // 2
        py = parent.winfo_y() + (parent.winfo_height() - h) // 2
        self.geometry(f"{w}x{h}+{px}+{py}")
        self._build()

    def _build(self):
        tk.Frame(self, bg=ACCENT, height=3).pack(fill="x")
        tk.Label(self, text=ui_text("🎨  选择右键菜单图标"),
                 bg=BG2, fg=TEXT,
                 font=("Microsoft YaHei", 13, "bold")).pack(anchor="w", padx=20, pady=(14, 6))

        # 预览区
        pf = tk.Frame(self, bg=BG3, highlightthickness=1, highlightbackground=BORDER)
        pf.pack(fill="x", padx=20, pady=(0, 10))
        tk.Label(pf, text="预览：", bg=BG3, fg=TEXT2,
                 font=("Microsoft YaHei", 8)).pack(side="left", padx=(12, 6), pady=8)
        self.prev_lbl = tk.Label(pf, text=self._prev_txt(),
                                 bg=BG3, fg=TEXT,
                                 font=("Microsoft YaHei", 11))
        self.prev_lbl.pack(side="left", pady=8)
        tk.Button(pf, text="✕ 清除", command=self._clear,
                  bg=BG4, fg=TEXT3, relief="flat",
                  font=("Microsoft YaHei", 8),
                  padx=8, pady=2, cursor="hand2").pack(side="right", padx=12)

        # 底部按钮先 pack（防止被 Notebook expand 挤出去）
        bb = tk.Frame(self, bg=BG2)
        bb.pack(fill="x", side="bottom", padx=20, pady=14)
        tk.Frame(self, bg=BORDER, height=1).pack(fill="x", side="bottom")
        tk.Button(bb, text="取消", command=self.destroy,
                  bg=BG4, fg=TEXT2, relief="flat",
                  font=("Microsoft YaHei", 9),
                  padx=18, pady=7, cursor="hand2").pack(side="right", padx=(6, 0))
        tk.Button(bb, text="✅  确认使用", command=self._confirm,
                  bg=ACCENT2, fg=WHITE, relief="flat",
                  font=("Microsoft YaHei", 9, "bold"),
                  padx=18, pady=7, cursor="hand2").pack(side="right")

        # Notebook
        style = ttk.Style()
        style.configure("IP.TNotebook", background=BG2, borderwidth=0)
        style.configure("IP.TNotebook.Tab", background=BG3, foreground=TEXT2,
                        padding=[16, 7], font=("Microsoft YaHei", 9))
        style.map("IP.TNotebook.Tab",
                  background=[("selected", BG2)],
                  foreground=[("selected", TEXT)])
        nb = ttk.Notebook(self, style="IP.TNotebook")
        nb.pack(fill="both", expand=True, padx=20, pady=(0, 8))
        t1 = tk.Frame(nb, bg=BG2); nb.add(t1, text="  内置表情图标  ")
        self._build_emoji(t1)
        t2 = tk.Frame(nb, bg=BG2); nb.add(t2, text="  自定义 .ico 文件  ")
        self._build_ico(t2)

    def _build_emoji(self, parent):
        self._ecells = []
        style = ttk.Style()
        style.configure("EG.TNotebook", background=BG2, borderwidth=0)
        style.configure("EG.TNotebook.Tab", background=BG3, foreground=TEXT3,
                        padding=[10, 5], font=("Microsoft YaHei", 8))
        style.map("EG.TNotebook.Tab",
                  background=[("selected", BG4)],
                  foreground=[("selected", TEXT2)])
        gnb = ttk.Notebook(parent, style="EG.TNotebook")
        gnb.pack(fill="both", expand=True, padx=8, pady=8)
        for gname, emojis in EMOJI_GROUPS.items():
            tab = tk.Frame(gnb, bg=BG2); gnb.add(tab, text=gname)
            cv = tk.Canvas(tab, bg=BG2, highlightthickness=0)
            sb = ttk.Scrollbar(tab, orient="vertical", command=cv.yview)
            cv.configure(yscrollcommand=sb.set)
            cv.pack(side="left", fill="both", expand=True)
            sb.pack(side="right", fill="y")
            gf = tk.Frame(cv, bg=BG2)
            cv.create_window((0, 0), window=gf, anchor="nw")
            gf.bind("<Configure>", lambda e, c=cv: c.configure(scrollregion=c.bbox("all")))
            for idx, em in enumerate(emojis):
                r, c = divmod(idx, 8)
                cell = tk.Frame(gf, bg=BG3, width=58, height=54,
                                highlightthickness=1, highlightbackground=BORDER)
                cell.grid(row=r, column=c, padx=3, pady=3)
                cell.pack_propagate(False)
                lbl = tk.Label(cell, text=em, bg=BG3, fg=WHITE,
                               font=("Segoe UI Emoji", 20), cursor="hand2")
                lbl.pack(expand=True, fill="both")
                self._ecells.append((em, cell, lbl))
                cell._e = em
                def _en(ev, l=lbl, f=cell, e=em):
                    if self.sel_emoji.get() != e:
                        f.config(bg=BG4, highlightbackground=ACCENT); l.config(bg=BG4)
                def _lv(ev, l=lbl, f=cell, e=em):
                    if self.sel_emoji.get() != e:
                        f.config(bg=BG3, highlightbackground=BORDER); l.config(bg=BG3)
                def _cl(ev, e=em): self._pick(e)
                for w in (lbl, cell):
                    w.bind("<Enter>",    _en)
                    w.bind("<Leave>",    _lv)
                    w.bind("<Button-1>", _cl)

    def _build_ico(self, parent):
        body = tk.Frame(parent, bg=BG2)
        body.pack(fill="both", expand=True, padx=16, pady=14)
        tk.Label(body,
                 text="上传自定义 .ico 图标文件，图标将显示在右键菜单左侧。",
                 bg=BG2, fg=TEXT2,
                 font=("Microsoft YaHei", 9)).pack(anchor="w", pady=(0, 12))
        lf = tk.Frame(body, bg=BG3, highlightthickness=1, highlightbackground=BORDER)
        lf.pack(fill="both", expand=True, pady=(0, 10))
        tk.Label(lf, text="已保存的图标", bg=BG3, fg=TEXT2,
                 font=("Microsoft YaHei", 8, "bold")).pack(anchor="w", padx=12, pady=(8, 4))
        self.ico_lb = tk.Listbox(lf, bg=BG4, fg=TEXT,
                                  selectbackground=ACCENT2,
                                  font=("Consolas", 10),
                                  relief="flat", highlightthickness=0, height=6)
        self.ico_lb.pack(fill="both", expand=True, padx=10, pady=(0, 8))
        self.ico_lb.bind("<<ListboxSelect>>", self._ico_sel)
        self._reload_ico()
        br = tk.Frame(body, bg=BG2); br.pack(fill="x")
        tk.Button(br, text=ui_text("📂  上传 .ico 文件"), command=self._upload_ico,
                  bg=BG4, fg=TEXT2, relief="flat",
                  font=("Microsoft YaHei", 9),
                  padx=12, pady=5, cursor="hand2").pack(side="left", padx=(0, 6))
        tk.Button(br, text=ui_text("🗑  删除所选"), command=self._del_ico,
                  bg=BG4, fg=RED, relief="flat",
                  font=("Microsoft YaHei", 9),
                  padx=12, pady=5, cursor="hand2").pack(side="left")
        pf = tk.Frame(body, bg=BG2); pf.pack(fill="x", pady=(10, 0))
        tk.Label(pf, text="已选：", bg=BG2, fg=TEXT3,
                 font=("Microsoft YaHei", 8)).pack(side="left")
        tk.Label(pf, textvariable=self.ico_var, bg=BG2, fg=AMBER,
                 font=("Consolas", 9)).pack(side="left")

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
        dest = ICON_DIR / Path(p).name; shutil.copy2(p, dest)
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
                cell.config(bg=ACCENT2, highlightbackground=ACCENT); lbl.config(bg=ACCENT2)
            else:
                cell.config(bg=BG3, highlightbackground=BORDER); lbl.config(bg=BG3)

    def _clear(self):
        self.sel_emoji.set(""); self.ico_var.set(""); self._upd_prev()

    def _prev_txt(self):
        e = self.sel_emoji.get() if hasattr(self, "sel_emoji") else ""
        return f"{e}  打开脚本" if e else "  打开脚本（无图标）"

    def _upd_prev(self):
        e, i = self.sel_emoji.get(), self.ico_var.get()
        if e:   txt = f"{e}  打开脚本"
        elif i: txt = ui_text("🖼") + f"  打开脚本（{Path(i).name}）"
        else:   txt = "  打开脚本（无自定义图标）"
        self.prev_lbl.config(text=txt)

    def _confirm(self):
        e, i = self.sel_emoji.get(), self.ico_var.get()
        if e:   self.result = {"type": "emoji", "value": e}
        elif i: self.result = {"type": "ico",   "value": i}
        else:   self.result = {"type": "none",  "value": ""}
        self.destroy()

# ── 主应用 ────────────────────────────────────────────────────────────────────

class PyMenuManager(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"PyMenu Manager  {VERSION}")
        self.configure(bg=BG)
        self.minsize(860, 580)
        self.entries   = load_config()
        self.cur_emoji = tk.StringVar(value="")
        self.cur_ico   = ""
        self._build_ui()
        self._refresh_list()

    def _build_ui(self):
        # ── 顶部栏 ──
        topbar = tk.Frame(self, bg=BG2)
        topbar.pack(fill="x")
        inner = tk.Frame(topbar, bg=BG2)
        inner.pack(fill="x", padx=14, pady=10)

        # Logo 区
        logo_box = tk.Frame(inner, bg=ACCENT2, width=32, height=32)
        logo_box.pack(side="left"); logo_box.pack_propagate(False)
        tk.Label(logo_box, text="⚡", bg=ACCENT2, fg=WHITE,
                 font=("Segoe UI Emoji", 16)).pack(expand=True)

        tk.Label(inner, text="  PyMenu Manager",
                 bg=BG2, fg=TEXT,
                 font=("Microsoft YaHei", 13, "bold")).pack(side="left")
        tk.Label(inner, text=VERSION,
                 bg=BG2, fg=ACCENT3,
                 font=("Consolas", 9)).pack(side="left", padx=(6, 0), pady=(3, 0))
        tk.Label(inner, text="·  Python 脚本右键菜单集成工具",
                 bg=BG2, fg=TEXT2,
                 font=("Microsoft YaHei", 9)).pack(side="left", padx=(8, 0))

        # 右侧：统计 + 管理员状态 + 关于
        right = tk.Frame(inner, bg=BG2)
        right.pack(side="right")

        # 统计徽标
        adm = is_admin()
        for stat_var, label, color in [
            ("stat_total",   "已注册", ACCENT3),
            ("stat_enabled", "已启用", GREEN),
            ("stat_menus",   "菜单项", AMBER),
        ]:
            sf = tk.Frame(right, bg=BG3,
                          highlightthickness=1, highlightbackground=BORDER)
            sf.pack(side="left", padx=(0, 5))
            val_lbl = tk.Label(sf, text="0", bg=BG3, fg=color,
                               font=("Microsoft YaHei", 13, "bold"))
            val_lbl.pack(side="left", padx=(10, 4), pady=4)
            tk.Label(sf, text=label, bg=BG3, fg=TEXT2,
                     font=("Microsoft YaHei", 8)).pack(side="left", padx=(0, 10), pady=4)
            setattr(self, stat_var, val_lbl)

        # 管理员状态徽标（v3.0 风格）
        adm_bg  = "#1a3320" if adm else "#2d1616"
        adm_clr = GREEN if adm else RED
        adm_txt = ui_text("🛡 管理员模式") if adm else ui_text("🔒 非管理员")
        adm_f = tk.Frame(right, bg=adm_bg,
                         highlightthickness=1, highlightbackground=adm_clr)
        adm_f.pack(side="left", padx=(5, 6))
        tk.Label(adm_f, text=adm_txt,
                 bg=adm_bg, fg=adm_clr,
                 font=("Microsoft YaHei", 9, "bold")).pack(padx=10, pady=5)

        # 关于按钮
        about_btn = tk.Label(right, text="ℹ",
                             bg=BG3, fg=TEXT2,
                             font=("Microsoft YaHei", 13),
                             cursor="hand2", width=2,
                             highlightthickness=1, highlightbackground=BORDER)
        about_btn.pack(side="left", ipadx=2, ipady=2)
        about_btn.bind("<Button-1>", lambda e: show_about(self))
        about_btn.bind("<Enter>",    lambda e: about_btn.config(bg=BG4, fg=TEXT))
        about_btn.bind("<Leave>",    lambda e: about_btn.config(bg=BG3, fg=TEXT2))

        tk.Frame(self, bg=BORDER, height=1).pack(fill="x")

        # ── 添加区 ──
        add_card = tk.Frame(self, bg=BG3)
        add_card.pack(fill="x", padx=14, pady=12, ipadx=14, ipady=12)

        # 卡片标题
        ch = tk.Frame(add_card, bg=BG3); ch.pack(fill="x", pady=(0, 10))
        tk.Frame(ch, bg=ACCENT, width=3, height=14).pack(side="left")
        tk.Label(ch, text="  添加脚本到右键菜单",
                 bg=BG3, fg=TEXT,
                 font=("Microsoft YaHei", 9, "bold")).pack(side="left")

        # 路径行
        r1 = tk.Frame(add_card, bg=BG3); r1.pack(fill="x")
        tk.Label(r1, text="脚本路径", bg=BG3, fg=TEXT2,
                 font=("Microsoft YaHei", 8), width=6, anchor="w").pack(side="left")
        self.path_var = tk.StringVar()
        tk.Entry(r1, textvariable=self.path_var,
                 bg=BG4, fg=TEXT, insertbackground=TEXT,
                 relief="flat", font=("Consolas", 10),
                 highlightthickness=1, highlightbackground=BORDER,
                 highlightcolor=ACCENT).pack(side="left", fill="x", expand=True, padx=(6, 6), ipady=3)
        tk.Button(r1, text=ui_text("📂 浏览"), command=self._browse,
                  bg=BG4, fg=TEXT2, relief="flat",
                  font=("Microsoft YaHei", 9),
                  padx=10, pady=4, cursor="hand2").pack(side="left", padx=(0, 16))
        tk.Label(r1, text="菜单名称", bg=BG3, fg=TEXT2,
                 font=("Microsoft YaHei", 8), width=6, anchor="w").pack(side="left")
        self.label_var = tk.StringVar()
        tk.Entry(r1, textvariable=self.label_var,
                 bg=BG4, fg=TEXT, insertbackground=TEXT,
                 relief="flat", font=("Microsoft YaHei", 10),
                 highlightthickness=1, highlightbackground=BORDER,
                 highlightcolor=ACCENT,
                 width=18).pack(side="left", padx=(6, 0), ipady=3)

        # 图标 + 应用于 + 注册按钮行
        r2 = tk.Frame(add_card, bg=BG3); r2.pack(fill="x", pady=(10, 0))

        # 图标选择按钮（小方块样式）
        self.icon_pick_btn = tk.Button(r2,
                                       text="＋\n选择图标",
                                       command=self._open_icon_picker,
                                       bg=BG4, fg=TEXT2, relief="flat",
                                       font=("Microsoft YaHei", 8),
                                       width=6, height=2,
                                       highlightthickness=1,
                                       highlightbackground=BORDER,
                                       cursor="hand2")
        self.icon_pick_btn.pack(side="left", padx=(0, 8))
        self.icon_prev_lbl = tk.Label(r2, text="未选图标",
                                      bg=BG3, fg=TEXT3,
                                      font=("Microsoft YaHei", 9))
        self.icon_prev_lbl.pack(side="left", padx=(0, 16))

        tk.Frame(r2, bg=BORDER, width=1, height=22).pack(side="left", padx=(0, 16))

        tk.Label(r2, text="应用于：", bg=BG3, fg=TEXT2,
                 font=("Microsoft YaHei", 9)).pack(side="left", padx=(0, 6))
        self.chk_file   = tk.BooleanVar(value=True)
        self.chk_folder = tk.BooleanVar(value=True)
        self.chk_bg     = tk.BooleanVar(value=True)
        self.chk_desk   = tk.BooleanVar(value=False)
        for var, lbl in [(self.chk_file,   "右键文件"),
                         (self.chk_folder,  "右键文件夹"),
                         (self.chk_bg,      "文件夹空白处"),
                         (self.chk_desk,    "桌面空白")]:
            tk.Checkbutton(r2, text=lbl, variable=var,
                           bg=BG3, fg=TEXT2, selectcolor=BG4,
                           activebackground=BG3, activeforeground=TEXT,
                           font=("Microsoft YaHei", 9),
                           cursor="hand2").pack(side="left", padx=(0, 8))

        reg_btn = tk.Button(r2, text="＋ 注册到右键菜单",
                            command=self._add_entry,
                            bg=ACCENT2, fg=WHITE, relief="flat",
                            font=("Microsoft YaHei", 9, "bold"),
                            padx=14, pady=6, cursor="hand2")
        reg_btn.pack(side="right")
        reg_btn.bind("<Enter>", lambda e: reg_btn.config(bg=ACCENT))
        reg_btn.bind("<Leave>", lambda e: reg_btn.config(bg=ACCENT2))

        # ── 列表区 ──
        list_hdr = tk.Frame(self, bg=BG)
        list_hdr.pack(fill="x", padx=14, pady=(0, 6))
        tk.Label(list_hdr, text="已注册的脚本",
                 bg=BG, fg=TEXT,
                 font=("Microsoft YaHei", 9, "bold")).pack(side="left")
        self.count_lbl = tk.Label(list_hdr, text="",
                                  bg=BG, fg=TEXT3,
                                  font=("Microsoft YaHei", 8))
        self.count_lbl.pack(side="left", padx=8)

        # 全选按钮
        tk.Button(list_hdr, text="全选",
                  command=self._select_all,
                  bg=BG3, fg=TEXT2, relief="flat",
                  font=("Microsoft YaHei", 8),
                  padx=8, pady=2, cursor="hand2").pack(side="left", padx=(4, 0))
        tk.Button(list_hdr, text="取消选择",
                  command=self._deselect_all,
                  bg=BG3, fg=TEXT2, relief="flat",
                  font=("Microsoft YaHei", 8),
                  padx=8, pady=2, cursor="hand2").pack(side="left", padx=(4, 0))

        # 导出 / 导入按钮
        tk.Button(list_hdr, text=ui_text("📤 导出配置"),
                  command=self._export,
                  bg=BG3, fg=TEAL, relief="flat",
                  font=("Microsoft YaHei", 8, "bold"),
                  padx=10, pady=2, cursor="hand2").pack(side="right", padx=(4, 0))
        tk.Button(list_hdr, text=ui_text("📥 导入配置"),
                  command=self._import,
                  bg=BG3, fg=TEAL, relief="flat",
                  font=("Microsoft YaHei", 8, "bold"),
                  padx=10, pady=2, cursor="hand2").pack(side="right", padx=(4, 0))

        # 表格
        tree_wrap = tk.Frame(self, bg=BG)
        tree_wrap.pack(fill="both", expand=True, padx=14)

        style = ttk.Style(); style.theme_use("clam")
        style.configure("PM.Treeview",
                        background=BG2, foreground=TEXT,
                        rowheight=34, fieldbackground=BG2,
                        borderwidth=0, font=("Microsoft YaHei", 9))
        style.configure("PM.Treeview.Heading",
                        background=BG3, foreground=TEXT2,
                        font=("Microsoft YaHei", 9, "bold"), relief="flat")
        style.map("PM.Treeview",
                  background=[("selected", ACCENT2)],
                  foreground=[("selected", WHITE)])

        cols = ("状态", "图标", "菜单名称", "脚本路径", "应用于", "_idx")
        self.tree = ttk.Treeview(tree_wrap, columns=cols, show="headings",
                                  style="PM.Treeview", selectmode="extended",
                                  displaycolumns=("状态", "图标", "菜单名称", "脚本路径", "应用于"))
        for col, w, anc in [
            ("状态",    80,  "center"),
            ("图标",    55,  "center"),
            ("菜单名称", 170, "w"),
            ("脚本路径", 330, "w"),
            ("应用于",  140, "center"),
        ]:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=w, anchor=anc)

        self.tree.tag_configure("on",  foreground=GREEN)
        self.tree.tag_configure("off", foreground=TEXT3)

        sb = ttk.Scrollbar(tree_wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        # ── 底部操作栏（v2.0 风格）──
        btn_bar = tk.Frame(self, bg=BG2)
        btn_bar.pack(fill="x", side="bottom")
        btn_inner = tk.Frame(btn_bar, bg=BG2)
        btn_inner.pack(fill="x", padx=14, pady=8)

        for text, cmd, bg, fg in [
            ("✅  启用",   self._enable,      "#16a34a", WHITE),
            ("⏸  禁用",   self._disable,     "#b45309", WHITE),
            (ui_text("🎨  换图标"), self._edit_icon,   ACCENT2,   WHITE),
            (ui_text("🗑  移除"),   self._remove,      "#b91c1c", WHITE),
            (ui_text("🔨  修复"),   self._repair_all,  "#0e7490", WHITE),
        ]:
            btn = tk.Button(btn_inner, text=text, command=cmd,
                            bg=bg, fg=fg, relief="flat",
                            font=("Microsoft YaHei", 9, "bold"),
                            padx=14, pady=6, cursor="hand2")
            btn.pack(side="left", padx=(0, 6))

        tk.Button(btn_inner, text=ui_text("🔄  刷新"),
                  command=self._refresh_list,
                  bg=BG3, fg=TEXT2, relief="flat",
                  font=("Microsoft YaHei", 9),
                  padx=12, pady=6, cursor="hand2").pack(side="left")

        self.status_lbl = tk.Label(btn_inner, text="",
                                   bg=BG2, fg=TEXT2,
                                   font=("Microsoft YaHei", 9))
        self.status_lbl.pack(side="right")

    # ── 图标选择 ─────────────────────────────────────────────────────────────

    def _open_icon_picker(self, _=None):
        dlg = IconPickerDialog(self, self.cur_emoji.get(), self.cur_ico)
        self.wait_window(dlg)
        if dlg.result is None: return None
        r = dlg.result
        if r["type"] == "emoji":
            self.cur_emoji.set(r["value"]); self.cur_ico = ""
            self.icon_pick_btn.config(text=r["value"] + "\n已选表情")
            self.icon_prev_lbl.config(text=f"{r['value']}  表情图标", fg=TEXT)
        elif r["type"] == "ico":
            self.cur_ico = r["value"]; self.cur_emoji.set("")
            self.icon_pick_btn.config(text=ui_text("🖼")+"\n已选ico")
            self.icon_prev_lbl.config(text=ui_text("🖼") + f" {Path(r['value']).name}", fg=AMBER)
        else:
            self.cur_emoji.set(""); self.cur_ico = ""
            self.icon_pick_btn.config(text="＋\n选择图标")
            self.icon_prev_lbl.config(text="未选图标", fg=TEXT3)
        return r

    def _edit_icon(self):
        idx = self._get_idx()
        if idx is None: return
        entry = self.entries[idx]
        self.cur_emoji.set(entry.get("emoji", ""))
        self.cur_ico = entry.get("ico_path", "")
        r = self._open_icon_picker()
        if r is None: return
        if not is_admin(): self._toast("需要管理员权限", RED); return
        if r["type"] == "emoji": entry["emoji"] = r["value"]; entry["ico_path"] = ""
        elif r["type"] == "ico": entry["emoji"] = ""; entry["ico_path"] = r["value"]
        else: entry["emoji"] = ""; entry["ico_path"] = ""
        remove_from_registry(entry)
        ok, err = add_to_registry(entry)
        if ok:
            save_config(self.entries); self._refresh_list()
            self._toast("✅ 图标已更新", GREEN)
        else:
            self._toast(f"更新失败：{err}", RED)

    # ── 事件 ─────────────────────────────────────────────────────────────────

    def _browse(self):
        p = filedialog.askopenfilename(
            title="选择 Python 脚本",
            filetypes=[("Python 脚本", "*.py"), ("所有文件", "*.*")])
        if p:
            self.path_var.set(p)
            if not self.label_var.get():
                self.label_var.set(Path(p).stem)

    def _add_entry(self):
        path  = self.path_var.get().strip()
        label = self.label_var.get().strip()
        if not path:  self._toast("请先选择脚本路径", RED); return
        if not Path(path).exists(): self._toast("脚本文件不存在", RED); return
        if not label: label = Path(path).stem
        if any(e["path"] == path for e in self.entries):
            self._toast("该脚本已添加过了", AMBER); return
        targets = [t for t, v in [("文件",     self.chk_file),
                                   ("文件夹",   self.chk_folder),
                                   ("文件夹空白", self.chk_bg),
                                   ("桌面空白", self.chk_desk)] if v.get()]
        if not targets: self._toast("请至少勾选一个应用目标", AMBER); return
        if not is_admin(): self._toast("需要管理员权限，请重新以管理员身份运行", RED); return
        entry = {"path": path, "label": label,
                 "emoji": self.cur_emoji.get(), "ico_path": self.cur_ico,
                 "targets": targets, "enabled": True, "reg_key": ""}
        ok, err = add_to_registry(entry)
        if ok:
            self.entries.append(entry); save_config(self.entries)
            self.path_var.set(""); self.label_var.set("")
            self.cur_emoji.set(""); self.cur_ico = ""
            self.icon_pick_btn.config(text="＋\n选择图标")
            self.icon_prev_lbl.config(text="未选图标", fg=TEXT3)
            self._refresh_list()
            self._toast(f"✅ 「{label}」已注册到右键菜单", GREEN)
        else:
            self._toast(f"注册失败：{err}", RED)

    def _refresh_list(self):
        self.tree.delete(*self.tree.get_children())
        total = len(self.entries)
        enabled_count = 0
        menu_count = 0
        for idx, e in enumerate(self.entries):
            exists  = check_registry_exists(e)
            enabled = e.get("enabled", True) and exists
            e["enabled"] = enabled
            if enabled:
                enabled_count += 1
                menu_count += len(e.get("targets", []))
            emoji = e.get("emoji", ""); ico = e.get("ico_path", "")
            self.tree.insert("", "end",
                             values=("● 启用" if enabled else "○ 禁用",
                                     emoji if emoji else (ui_text("🖼") if ico else "—"),
                                     e["label"], e["path"],
                                     " | ".join(e.get("targets", [])), idx),
                             tags=("on" if enabled else "off",))
        self.count_lbl.config(text=f"{total} 个脚本")
        if hasattr(self, "stat_total"):
            self.stat_total.config(text=str(total))
            self.stat_enabled.config(text=str(enabled_count))
            self.stat_menus.config(text=str(menu_count))
        save_config(self.entries)

    def _select_all(self):
        self.tree.selection_set(self.tree.get_children())

    def _deselect_all(self):
        self.tree.selection_remove(self.tree.get_children())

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

    def _enable(self):
        idxs = self._get_idxs()
        if not idxs: return
        if not is_admin(): self._toast("需要管理员权限", RED); return
        ok_c = skip_c = err_c = 0
        for idx in idxs:
            e = self.entries[idx]
            if e.get("enabled"):
                skip_c += 1; continue
            e["enabled"] = True
            ok, err = add_to_registry(e)
            if ok: ok_c += 1
            else: e["enabled"] = False; err_c += 1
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
            if not e.get("enabled"):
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
        if not messagebox.askyesno("确认移除", tip): return
        if not is_admin(): self._toast("需要管理员权限", RED); return
        for idx in sorted(idxs, reverse=True):
            remove_from_registry(self.entries[idx])
            self.entries.pop(idx)
        save_config(self.entries); self._refresh_list()
        self._toast(f"已移除 {len(idxs)} 个菜单项", TEXT2)

    def _repair_all(self):
        """修复模式：对选中项（或全部）重新写入注册表，自动过滤超范围 Emoji。"""
        if not is_admin(): self._toast("需要管理员权限", RED); return
        idxs = self._get_idxs()
        # 未选中时修复全部已启用项
        targets = [self.entries[i] for i in idxs] if idxs else \
                  [e for e in self.entries if e.get("enabled", True)]
        if not targets:
            self._toast("没有可修复的菜单项", AMBER); return
        ok_c = err_c = 0
        for e in targets:
            remove_from_registry(e)
            ok, _ = add_to_registry(e)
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
            ok, _ = add_to_registry(item)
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
        self.tree.delete(*self.tree.get_children())
        total = len(self.entries)
        enabled_count = 0
        menu_count = 0
        for idx, e in enumerate(self.entries):
            exists  = check_registry_exists(e)
            enabled = e.get("enabled", True) and exists
            e["enabled"] = enabled
            if enabled:
                enabled_count += 1
                menu_count += len(e.get("targets", []))
            emoji = e.get("emoji", ""); ico = e.get("ico_path", "")
            self.tree.insert("", "end",
                             values=("● 启用" if enabled else "○ 禁用",
                                     emoji if emoji else (ui_text("🖼") if ico else "—"),
                                     e["label"], e["path"],
                                     " | ".join(e.get("targets", [])), idx),
                             tags=("on" if enabled else "off",))
        self.count_lbl.config(text=f"{total} 个脚本")
        # 更新统计
        if hasattr(self, "stat_total"):
            self.stat_total.config(text=str(total))
            self.stat_enabled.config(text=str(enabled_count))
            self.stat_menus.config(text=str(menu_count))
        save_config(self.entries)

    def _toast(self, msg, color=TEXT2):
        self.status_lbl.config(text=msg, fg=color)
        self.after(3500, lambda: self.status_lbl.config(text="", fg=TEXT2))

# ── 入口 ─────────────────────────────────────────────────────────────────────

def main():
    if not is_admin():
        rerun_as_admin()
        sys.exit()
    PyMenuManager().mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log = Path(__file__).parent / "pymenu_error.log"
        log.write_text(traceback.format_exc(), encoding="utf-8")
        tk.Tk().withdraw()
        messagebox.showerror("启动失败", f"程序出错，详情见：\n{log}")
