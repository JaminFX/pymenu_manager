# PyMenu Manager

Windows 右键菜单与 macOS Finder 快速操作的 Python 脚本管理器。

当前共用源码：v4.4.6（移除启动画面、扩展 PT 年份与图标平滑优化）。此前 v4.4.2 测试包已通过 Intel / Apple Silicon 云端原生测试、双架构构建与打包启动验证。
当前未做 Apple Developer ID 签名与公证，Finder 菜单交互、触控板和多屏仍需人工验收。

v4.4.3 包含 Mac 界面修复（提示框黑边、列表滚动重绘、触控板方向及图标说明），使用 GitHub Actions 构建通用 DMG，视觉效果由测试者在 Mac 上确认。详见 [修复记录](docs/Mac界面修复记录-2026-12-17.md)。

## 功能

- 注册、启用、禁用与移除脚本菜单，支持批量编辑和图标配置。
- 外部脚本引用与内部脚本库；禁用菜单时保留脚本。
- 亮色、暗色及跟随系统；支持设置保存。
- Windows：文件、文件夹、文件夹空白处及桌面空白处的全局菜单，需要管理员权限。
- Mac：当前用户的 Finder 文件/文件夹快速操作，不支持空白处菜单。

Mac 的用户脚本需要另外安装 Python 和脚本依赖。Windows 专用脚本不会自动转换为 Mac 脚本。

## 运行与构建

使用 Python 3.14（含 Tk）。Windows 运行没有额外 pip 依赖；Mac 窗口拖拽使用 TkinterDnD2，源码运行先安装 dev/requirements-macos-runtime.lock。DMG 已内置该组件；构建依赖按平台锁定。

```text
python src/launch.py
python dev/run_tests.py
```

Mac 源码启动：双击 `dev/启动Mac.command`。

Mac 安装包构建：`bash dev/build_macos.command`。默认 universal2，目标为 Intel 和 Apple Silicon；先验证真实 Automator 工作流，再打包和检查签名。
默认只使用临时签名用于测试，公开分发需要 Developer ID 签名与公证。

Windows 安装包构建：`powershell -File dev/build_windows.ps1`。
取消 SingleFile，使用目录构建及安装包分发。

Mac 云端流程：`.github/workflows/macos.yml`；支持手动执行，并在 `macos-v4.4.0` 验证分支推送时执行。
构建产物在 Actions 的 Artifacts 中，不会自动创建正式 Release。

## 目录

- `src/`：当前应用源码与资源。
- `dev/`：测试、依赖锁和构建工具。
- `docs/`：Mac 使用说明与验证状态。
- 根目录旧 `pymenu_manager.py` 属于历史 Windows 版本；当前入口为 `src/launch.py`。

详细兼容边界见 [Mac 使用说明](docs/Mac使用说明.txt)。

概念与出品：JaminFX。开发协作：Claude / Anthropic、Codex / OpenAI。
应用协议沿用 MIT；第三方图标和 Python 运行库遵循各自许可证，见 `src/assets/`。

当前 v4.4.2 构建验证：https://github.com/JaminFX/pymenu_manager/actions/runs/48944913262
当前 DMG 使用从固定上游源码重建的双架构 TkDnD；详情与告警处置见 docs/安全审核报告-v4.4.2.txt。

当前 v4.4.4 已生成 Windows 安装包与 Mac universal2 DMG。两端统一安全审核见 [安全审核报告](docs/安全审核报告-v4.4.4.md)；其中保留了已接受风险、上游未修复问题和未完成验证，不代表零漏洞认证。

v4.4.5：窗口使用设计 LOGO，紧凑图标选择器提供 96 个 Lucide 图标、六类分类、搜索和自定义颜色。资源校验覆盖源码及实际打包后的资源。

当前 v4.4.6：不显示启动画面。PT 年份按脚本存放目录检查所有 .py/.pyw 的 _PT四位年份，直接点击批量替换即可检查并预览；保留备份。界面 LOGO 使用预生成抗锯齿尺寸，窗口与菜单继续使用 ICO。
