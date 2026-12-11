"""Review multiple scripts before registration, with independent per-row choices."""
import tkinter as tk
from platform_bridge import UI_FONT,EMOJI_FONT
from pathlib import Path
from pymenu_widgets import ActionButton
from pymenu_theme import RoundedPanel,RoundedEntry,CheckButton,Scrollbar,Tooltip,install_scrolling
from security_core import validate_entry,TARGETS
from platform_bridge import IS_MAC
ACTIVE_TARGETS=TARGETS[:2] if IS_MAC else TARGETS

BG='#17171f';CARD='#1e1e2a';TEXT='#e2e0f0';MUTED='#b3aed8';SOFT='#8d89b8';ACCENT='#5b3fd4'


class BatchLoadDialog(tk.Toplevel):
    def __init__(self,parent,paths,targets,enabled,icon_picker,on_submit):
        super().__init__(parent);self.withdraw();self.configure(bg=BG);self.title('批量加载与编辑脚本')
        self.transient(parent);self.rows=[];self.icon_picker=icon_picker;self.on_submit=on_submit
        self.minsize(820,420)
        width=min(1000,self.winfo_screenwidth()-60);height=min(690,max(420,180+len(paths)*160),self.winfo_screenheight()-100)
        x=parent.winfo_rootx()+(parent.winfo_width()-width)//2;y=parent.winfo_rooty()+(parent.winfo_height()-height)//2
        self.geometry(f'{width}x{height}')
        header=tk.Frame(self,bg=BG);header.pack(fill='x',padx=20,pady=(16,10))
        tk.Label(header,text=f'批量加载 · {len(paths)} 个脚本',bg=BG,fg=TEXT,font=(UI_FONT,13,'bold')).pack(anchor='w')
        tk.Label(header,text='逐项修改名称、图标和菜单位置，确认后统一注册。加载不会执行脚本。',bg=BG,fg=SOFT,font=(UI_FONT,9)).pack(anchor='w',pady=(5,0))
        footer=tk.Frame(self,bg=BG);footer.pack(side='bottom',fill='x',padx=20,pady=14)
        self.status=tk.Label(footer,text='',bg=BG,fg=MUTED,font=(UI_FONT,9));self.status.pack(side='left')
        ActionButton(footer,text='关闭',command=self.destroy,bg='#252533',fg=MUTED).pack(side='right',padx=(8,0))
        self.submit_button=ActionButton(footer,text='批量注册',command=self._submit,bg=ACCENT,fg='#ffffff',minwidth=120)
        self.submit_button.pack(side='right')
        wrap=tk.Frame(self,bg=BG);wrap.pack(fill='both',expand=True,padx=(18,8))
        self.canvas=tk.Canvas(wrap,bg=BG,highlightthickness=0,yscrollincrement=18)
        scrollbar=Scrollbar(wrap,command=self.canvas.yview);self.canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side='right',fill='y',padx=5);self.canvas.pack(side='left',fill='both',expand=True)
        self.body=tk.Frame(self.canvas,bg=BG);slot=self.canvas.create_window((0,0),window=self.body,anchor='nw')
        self.body.bind('<Configure>',lambda e:self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        self.canvas.bind('<Configure>',lambda e:self.canvas.itemconfigure(slot,width=e.width))
        for path in paths:self._row(path,targets,enabled)
        install_scrolling(self);self.bind('<Escape>',lambda e:self.destroy())
        from window_position import place_popup
        place_popup(self,x,y);self.grab_set()

    def _row(self,path,targets,enabled):
        row={'path':path,'name':tk.StringVar(self,value=Path(path).stem),'include':tk.BooleanVar(self,True),
             'enabled':tk.BooleanVar(self,enabled),'targets':{t:tk.BooleanVar(self,t in targets) for t in ACTIVE_TARGETS},
             'emoji':'','ico_path':'','done':False}
        panel=RoundedPanel(self.body,bg=CARD);panel.pack(fill='x',padx=2,pady=(0,10))
        title=tk.Frame(panel,bg=CARD);title.pack(fill='x',padx=14,pady=(10,6))
        CheckButton(title,text=Path(path).name,variable=row['include'],bg=CARD,fg=TEXT,font=(UI_FONT,10,'bold')).pack(side='left')
        CheckButton(title,text='启用右键菜单',variable=row['enabled'],bg=CARD,fg=MUTED,font=(UI_FONT,9)).pack(side='right')
        location=tk.Label(panel,text=path,bg=CARD,fg=SOFT,font=(UI_FONT,8),anchor='w',wraplength=850)
        location.pack(fill='x',padx=14);Tooltip(location,path)
        line=tk.Frame(panel,bg=CARD);line.pack(fill='x',padx=14,pady=(8,10))
        tk.Label(line,text='菜单名称',bg=CARD,fg=MUTED,font=(UI_FONT,9)).pack(side='left',padx=(0,8))
        RoundedEntry(line,textvariable=row['name'],bg='#252533',fg=TEXT,insertbackground=TEXT,width=20,font=(UI_FONT,9)).pack(side='left',fill='x',expand=True,padx=(0,10))
        row['icon_button']=ActionButton(line,text='选择图标',command=lambda r=row:self._pick_icon(r),bg='#252533',fg=MUTED,minwidth=95)
        row['icon_button'].pack(side='left',padx=(0,10))
        tk.Label(line,text='显示在：',bg=CARD,fg=MUTED,font=(UI_FONT,9)).pack(side='left')
        for target,var in row['targets'].items():CheckButton(line,text=target,variable=var,bg=CARD,fg=MUTED,font=(UI_FONT,9)).pack(side='left',padx=(0,9))
        row['status']=tk.Label(panel,text='',bg=CARD,fg=SOFT,font=(UI_FONT,9),anchor='w',wraplength=850)
        row['status'].pack(fill='x',padx=14,pady=(0,7));self.rows.append(row)

    def _pick_icon(self,row):
        if row['done']:return
        picker=self.icon_picker(self,row['emoji'],row['ico_path']);self.wait_window(picker)
        if picker.result is not None:
            row['emoji']=picker.result['value'] if picker.result['type']=='emoji' else ''
            row['ico_path']=picker.result['value'] if picker.result['type']=='ico' else ''
            row['icon_button'].configure(text=(row['emoji'] or ('已选图标' if row['ico_path'] else '选择图标')))
        self.grab_set()

    def _submit(self):
        selected=[r for r in self.rows if r['include'].get() and not r['done']]
        if not selected:self.status.config(text='请勾选尚未注册的脚本');return
        drafts=[];invalid=False
        for row in selected:
            try:
                draft=validate_entry({'path':row['path'],'label':row['name'].get().strip() or Path(row['path']).stem,
                    'emoji':row['emoji'],'ico_path':row['ico_path'],'targets':[t for t,v in row['targets'].items() if v.get()],
                    'enabled':row['enabled'].get()},must_exist=True)
                drafts.append(draft);row['status'].config(text='')
            except Exception as error:row['status'].config(text=str(error),fg='#ef4444');invalid=True
        if invalid:self.status.config(text='请先修正标出的项目，再注册');return
        self.submit_button.configure(state='disabled')
        try:
            results=self.on_submit(drafts)
            for row,(ok,message) in zip(selected,results):
                row['status'].config(text=('已注册' if row['enabled'].get() else '已登记，菜单未启用') if ok else message,fg='#22c55e' if ok else '#ef4444')
                if ok:row['done']=True;row['include'].set(False)
            count=sum(row['done'] for row in self.rows)
            self.status.config(text=f'已完成 {count} / {len(self.rows)} 项；失败项可修改后重试')
        finally:self.submit_button.configure(state='normal')
