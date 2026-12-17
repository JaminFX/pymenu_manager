"""Product-focused About dialog with readable help and complete runtime paths."""
import tkinter as tk
from platform_bridge import UI_FONT,EMOJI_FONT,IS_MAC
import struct
from pathlib import Path
from pymenu_widgets import ActionButton,icon_label
from app_identity import application_logo_label
from pymenu_theme import RoundedPanel,SegmentedNotebook,install_scrolling

BG='#17171f';CARD='#1e1e2a';TEXT='#e2e0f0';MUTED='#b3aed8';SOFT='#8d89b8';PURPLE='#b49aff'


class AboutDialog(tk.Toplevel):
    def __init__(self,parent,version,python_exe,app_dir,config_file,library_dir):
        super().__init__(parent)
        self.withdraw();self.title('关于 PyMenu Manager');self.configure(bg=BG)
        self.transient(parent);self.minsize(680,600)
        width=min(720,self.winfo_screenwidth()-60);height=min(640,self.winfo_screenheight()-100)
        x=max(0,parent.winfo_x()+(parent.winfo_width()-width)//2)
        y=max(20,parent.winfo_y()+(parent.winfo_height()-height)//2)
        self.geometry(f'{width}x{height}+{x}+{y}')
        header=tk.Frame(self,bg=BG);header.pack(fill='x',padx=24,pady=(22,16))
        application_logo_label(header,bg=BG).pack(side='left',padx=(0,14))
        title=tk.Frame(header,bg=BG);title.pack(side='left',fill='x',expand=True)
        row=tk.Frame(title,bg=BG);row.pack(anchor='w')
        tk.Label(row,text='PyMenu Manager',bg=BG,fg=TEXT,font=(UI_FONT,18,'bold')).pack(side='left')
        tk.Label(row,text=version,bg=BG,fg=PURPLE,font=(UI_FONT,10,'bold')).pack(side='left',padx=12)
        tk.Label(title,text='把常用 Python 工具放进 Finder 快速操作' if IS_MAC else '把常用 Python 工具放进 Windows 右键菜单',bg=BG,fg=MUTED,font=(UI_FONT,10)).pack(anchor='w',pady=(5,0))
        footer=tk.Frame(self,bg=BG);footer.pack(side='bottom',fill='x',padx=24,pady=(12,18))
        ActionButton(footer,text='关闭',command=self.destroy,bg='#5b3fd4',fg=TEXT,minwidth=84).pack(side='right')
        credit=tk.Frame(footer,bg=BG);credit.pack(side='left')
        tk.Label(credit,text='概念与出品  JaminFX',bg=BG,fg='#f3bf63',font=(UI_FONT,9,'bold')).pack(anchor='w')
        tk.Label(credit,text='初始开发  Claude · Anthropic\n功能扩展与界面维护  Codex · OpenAI',bg=BG,fg=SOFT,font=(UI_FONT,8),justify='left').pack(anchor='w',pady=(4,0))
        self.book=SegmentedNotebook(self);self.book.pack(fill='both',expand=True,padx=21)
        overview=tk.Frame(self.book,bg=BG);self.book.add(overview,text='功能与使用')
        library=tk.Frame(self.book,bg=BG);self.book.add(library,text='内部脚本库')
        architecture=tk.Frame(self.book,bg=BG);self.book.add(architecture,text='架构与协议')
        runtime=tk.Frame(self.book,bg=BG);self.book.add(runtime,text='运行信息')
        self._card(architecture,'layout-grid','软件架构',
                   f'应用：Python + Tkinter / Tcl/Tk，当前为 {struct.calcsize("P")*8} 位进程。\n集成：'+('Finder 快速操作（当前用户）' if IS_MAC else 'Windows 全局右键菜单')+'；配置使用 JSON，脚本与资源按独立目录保管。')
        self._card(architecture,'package','运行与打包',
                   ('支持 macOS Intel / Apple Silicon；管理器打包为 .app / DMG。' if IS_MAC else '支持 Windows 10 / 11；以安装包分发，安装后的程序直接启动。')+'\n管理器与脚本解释器独立，运行个人脚本仍需安装 Python 及对应依赖。')
        self._card(architecture,'shield-check','项目协议 · MIT License',
                   '沿用原版关于页的 MIT 协议标注，不改变项目原有授权说明。\nLucide 图标及 Python / Tcl/Tk 运行库各自遵循随包提供的许可证。')
        self._note(architecture,'第三方许可随发布包提供：LUCIDE-LICENSE.txt、PYTHON-LICENSE.txt 及运行库内的许可文件。')
        self._card(overview,'file-code-2','注册一次，右键调用',
                   ('选择脚本并注册快速操作；在 Finder 选中文件或文件夹后，从“快速操作 / 服务”调用。\n空白处菜单不适用；首次使用可在系统设置中启用相应服务。' if IS_MAC else '选择脚本，勾选菜单出现的位置，再点击“注册到右键菜单”。\n支持文件、文件夹及其空白处、桌面空白处，适用于 .py / .pyw 脚本。'))
        self._card(overview,'list-checks','集中管理日常工具',
                   '支持拖入脚本；批量加载时可逐项编辑名称、图标、显示位置与启用状态。\n集中搜索、分类、多选，批量启用、禁用、调整顺序与修复路径。')
        self._card(overview,'settings-2','维护脚本与模板',
                   '设置中可扫描脚本目录，批量维护模板姓名与命名脚本的 PT 年份。\n修改前会显示变更预览，并可选择备份原文件。')
        self._note(overview,'从哪里开始？ 选择脚本 → 勾选“显示在” → 注册到右键菜单。脚本需要能接收对应的文件或目录参数。')
        self._card(library,'package','“迁入内部”是什么意思？',
                   '把外部脚本移到'+('用户数据目录' if IS_MAC else '软件同目录')+'的 pymenu_scripts 中，每个脚本独立存放。\n也可选择只复制、保留原文件；这就是这里的“嵌入脚本”。')
        self._card(library,'folder-input','为什么要迁入？',
                   '统一保管脚本及相关模块、模板、配置，减少移动或误删导致的菜单失效。\n迁入时会更新菜单路径，需要时也能移回外部文件夹。')
        self._card(library,'shield-check','保管与启用相互独立',
                   '禁用只关闭右键菜单入口，脚本和资源仍保留。\n内部库不把脚本编译进 EXE，运行仍需要本机 Python 和第三方依赖。')
        self._note(library,'“清除内部脚本”确认后清空整个内部脚本库到回收站，并备份配置到 pymenu_backups。\n备份请保存配置、pymenu_icons 和 pymenu_scripts；仅导出 JSON 不包含脚本。')
        self.runtime_text='\n\n'.join(f'{label}\n{value}' for label,value in [
            ('版本',version),('Python 解释器',str(python_exe)),('软件目录',str(app_dir)),
            ('配置文件',str(config_file)),('内部脚本库',str(library_dir)),
            ('菜单权限','当前用户 · ~/Library/Services' if IS_MAC else '管理员权限 · 全局菜单（HKEY_CLASSES_ROOT）'),('图标资源','Lucide · 随软件提供，无需联网加载')])
        self._note(runtime,'以下路径完整显示，可选择并复制，便于备份和排查问题。')
        panel=RoundedPanel(runtime,bg=CARD);panel.pack(fill='both',expand=True,padx=3,pady=(3,10))
        from pymenu_theme import Scrollbar
        area=tk.Text(panel,bg=CARD,fg=MUTED,wrap='word',relief='flat',highlightthickness=0,
                     font=(UI_FONT,9),padx=14,pady=12,height=9)
        scrollbar=Scrollbar(panel,command=area.yview);area.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side='right',fill='y',padx=6,pady=10);area.pack(fill='both',expand=True,padx=(4,0),pady=4)
        area.insert('1.0',self.runtime_text);area.configure(state='disabled');self.runtime_area=area
        ActionButton(runtime,text='复制运行信息',command=self._copy_info,bg='#252533',fg=MUTED).pack(anchor='e',padx=3,pady=(0,6))
        install_scrolling(self)
        self.bind('<Escape>',lambda e:self.destroy())
        self.deiconify();self.grab_set()

    def _card(self,parent,icon,title,body):
        panel=RoundedPanel(parent,bg=CARD);panel.pack(fill='x',padx=3,pady=(3,9))
        row=tk.Frame(panel,bg=CARD);row.pack(fill='x',padx=15,pady=(12,6))
        icon_label(row,icon,PURPLE,CARD,size=18).pack(side='left',padx=(0,8))
        tk.Label(row,text=title,bg=CARD,fg=TEXT,font=(UI_FONT,10,'bold')).pack(side='left')
        label=tk.Label(panel,text=body,bg=CARD,fg=MUTED,justify='left',anchor='w',font=(UI_FONT,10),wraplength=640)
        label.pack(fill='x',padx=15,pady=(0,13));panel.bind('<Configure>',lambda e:label.configure(wraplength=max(200,e.width-32)),add='+')

    def _note(self,parent,text):
        label=tk.Label(parent,text=text,bg=BG,fg=SOFT,font=(UI_FONT,9),justify='left',anchor='w',wraplength=660)
        label.pack(fill='x',padx=6,pady=(4,8));parent.bind('<Configure>',lambda e:label.configure(wraplength=max(200,e.width-14)),add='+')

    def _copy_info(self):
        self.clipboard_clear();self.clipboard_append(self.runtime_text)
