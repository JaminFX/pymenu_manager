# ⚡ PyMenu Manager

> 将 Python 脚本一键集成到 Windows 右键菜单的可视化管理工具

![Version](https://img.shields.io/badge/version-v3.4-7c5cfc?style=flat-square)
![Platform](https://img.shields.io/badge/platform-Windows%2010%20%2F%2011-blue?style=flat-square)
![Python](https://img.shields.io/badge/python-3.8%2B-3776AB?style=flat-square)
![License](https://img.shields.io/badge/license-MIT-22c55e?style=flat-square)

---

## 📖 简介

PyMenu Manager 是一款面向 Windows 用户的 Python 脚本右键菜单集成工具。无需手动编辑注册表，通过可视化界面即可将任意 `.py` 脚本注册为右键菜单项，支持 Emoji 图标和自定义 `.ico` 图标，适用于文件、文件夹、文件夹空白处、桌面空白等多种右键场景。

概念 / 出品：**JaminFX**
开发：**Claude · Anthropic**

---

## ✨ 功能特性

- 一键将 `.py` 脚本注册到 Windows 右键菜单，无需手动修改注册表
- 支持四种右键场景：右键文件 / 右键文件夹 / 文件夹空白处 / 桌面空白
- 内置 100+ Emoji 图标分类选择器，支持上传自定义 `.ico` 文件
- 启用 / 禁用 / 移除菜单项，实时刷新列表状态
- 🔨 修复模式：一键重新写入所有菜单项，修复因 Emoji 兼容性导致的注册表写入问题
- 自动检测并使用系统 Python 解释器，兼容多版本 Python 共存环境
- 启动时自动请求管理员权限，无需手动右键"以管理员身份运行"
- 深色 UI 风格，支持 Windows 10 / 11

---

## 🖥 使用方法

### 方式一：直接使用 EXE（推荐，无需安装 Python）

1. 前往 [Releases](../../releases) 页面下载最新版 `pymenu_manager_vX.X_portable.zip`
2. 解压到任意目录
3. 双击 `pymenu_manager_vX.X.exe` 运行（会自动弹出 UAC 管理员权限请求，点「是」即可）

### 方式二：直接运行源码

```
# 需要 Python 3.8+，无需额外安装第三方库
python pymenu_manager_v3.4.py
```

---

## 📦 自行打包

需要先安装 PyInstaller：

```
pip install pyinstaller
```

创建 `pymenu_manager.manifest` 文件（让 EXE 默认以管理员身份运行）：

```xml
<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0">
  <trustInfo xmlns="urn:schemas-microsoft-com:asm.v3">
    <security>
      <requestedPrivileges>
        <requestedExecutionLevel level="requireAdministrator" uiAccess="false"/>
      </requestedPrivileges>
    </security>
  </trustInfo>
</assembly>
```

执行打包命令：

```
pyinstaller --windowed --noconfirm --clean --icon="./logo.ico" --manifest="./pymenu_manager.manifest" "pymenu_manager_v3.4.py"
```

打包完成后将 `dist/pymenu_manager_v3.4/` 整个文件夹压缩为 zip 即可发布。

---

## 🔧 兼容性说明

### Python / Tk 版本兼容

v3.4 新增了 `TCL_EMOJI_OK` 运行时检测机制：程序启动时会自动检测当前 Tcl/Tk 版本是否支持 U+FFFF 以上的高位 Emoji 字符（需要 Tk ≥ 8.6.6）。

所有 UI 控件文字均通过 `ui_text()` 函数包裹：

- **Python 3.8+ / Tk 8.6.6+（现代环境）**：`TCL_EMOJI_OK = True`，Emoji 正常显示，体验完整
- **Python 3.6 / 老版 Tk（旧版环境）**：`TCL_EMOJI_OK = False`，高位 Emoji 自动过滤为纯文字，软件可正常启动，不会出现 `TclError: character U+1fXXX is above the range` 报错

这意味着即使用户使用较旧版本的 Python，软件也能正常打开和使用，不会因 Emoji 字符导致启动崩溃。

### Python 解释器自动定位

打包成 EXE 后，`sys.executable` 会指向 EXE 自身，程序通过以下优先级自动查找系统中真实的 Python 解释器，用于执行右键菜单中的脚本：

1. 未打包时直接使用 `sys.executable`
2. 从 Windows 注册表查找标准安装路径
3. 从系统 `PATH` 中查找，自动跳过 Windows 商店版占位符（`WindowsApps` 目录）
4. 扫描用户目录下的常见安装位置（`AppData\Local\Programs\Python\Python*`）

---

## 📁 目录结构

```
pymenu_manager_v3.4/
├── pymenu_manager_v3.4.exe   # 主程序
├── logo.ico                   # 程序图标
├── pymenu_icons/              # 用户上传的自定义 .ico 图标（自动创建）
└── pymenu_config.json         # 菜单配置文件（自动创建）
```

配置文件和图标文件夹会在首次运行时自动生成，与 EXE 同目录存放，方便整体迁移（绿色便携）。

---

## ⚠️ 注意事项

- 修改注册表需要管理员权限，程序启动时会自动请求，请在 UAC 弹窗中点击「是」
- 卸载时只需在软件内移除所有菜单项，再删除程序文件夹即可，不会留下残余注册表项
- 建议将程序放置在固定目录，移动目录后已注册的菜单项路径不会自动更新

---

## 📄 License

MIT License · 免费开源，可自由使用和修改
