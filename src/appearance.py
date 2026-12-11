"""Application palette applied to native Tk controls and custom renderers."""
import tkinter as tk
from platform_bridge import IS_MAC

MODE='dark'
LIGHT={
 '#0f0f17':'#f0f2f8','#17171f':'#ffffff','#191925':'#ffffff',
 '#1e1e2a':'#f8f9fd','#252533':'#eef0f7','#242435':'#eef0f7',
 '#2a2a3a':'#dce0ec','#34344b':'#d5daea','#363752':'#cbd2e5',
 '#e2e0f0':'#20243a','#e7e5f5':'#20243a','#b3aed8':'#515b78',
 '#a6a2c5':'#57617b','#8d89b8':'#66718c','#77728e':'#7c849b',
 '#77718e':'#8790a6','#66617e':'#8f99b1','#655b82':'#a0abc4','#9b83d7':'#7760c4',
 '#9d7fff':'#7150d2','#b49aff':'#7050c7','#b69aff':'#7654ca',
 '#22c55e':'#168045','#ef4444':'#c53343','#f59e0b':'#986000','#00cfb4':'#007e78',
 '#36ddff':'#007c9c','#45ef8b':'#168045','#d69cff':'#8546ba','#ffd04a':'#986000','#ff91ba':'#b33268',
 '#36d4ef':'#007c9c','#f3bf63':'#966000','#fb8495':'#bc2f4a',
 '#363052':'#e6ddfb','#4c368b':'#5b3fd4','#17392e':'#e2f4e9',
 '#303044':'#ffffff','#1e2d47':'#edf0f7','#202c3e':'#e5e9f2',
 '#19533f':'#227c5c','#65431d':'#98621d','#713447':'#b04461','#185a6c':'#18718a',
 '#184a37':'#227c5c','#594018':'#98621d','#592b3b':'#b04461','#174958':'#18718a',
}
COLOR_OPTIONS={'background','bg','foreground','fg','activebackground','activeforeground',
 'selectbackground','selectforeground','insertbackground','highlightbackground','highlightcolor',
 'disabledforeground','readonlybackground','disabledbackground'}
ALIASES={'bg':'background','fg':'foreground'}


def background(widget):
    """Canonical surface, including custom panels, before palette translation."""
    return getattr(widget,'fill',getattr(widget,'_palette_options',{}).get('background',widget.cget('bg')))


def _remember(widget,options):
    saved=getattr(widget,'_palette_options',{})
    for key,value in options.items():
        if key not in COLOR_OPTIONS:continue
        key=ALIASES.get(key,key)
        parent=getattr(widget,'master',None)
        if key=='background' and parent is not None and isinstance(value,str) and value not in LIGHT:
            try:
                if value==parent.cget('bg'):value=background(parent)
            except tk.TclError:pass
        saved[key]=value
    widget._palette_options=saved


def repaint(root,mode):
    """Change existing widgets in one event turn; retain focus, bindings and rows."""
    set_mode(mode)
    widgets=[]
    def collect(widget):
        widgets.append(widget)
        for child in widget.winfo_children():collect(child)
    collect(root)
    for widget in widgets:
        options=getattr(widget,'_palette_options',{})
        if options:
            arguments=[value for key,raw in options.items() if isinstance(raw,str) and raw.lower() in LIGHT
                       for value in ('-'+key,color(raw))]
            if arguments:widget.tk.call(widget._w,'configure',*arguments)
    for widget in widgets:
        callback=getattr(widget,'_apply_palette',None)
        if callback:callback()
        spec=getattr(widget,'_lucide_spec',None)
        if spec:
            from pymenu_widgets import icon_bytes
            name,stroke,size=spec
            cache=getattr(widget,'_lucide_cache',{})
            if MODE not in cache:cache[MODE]=tk.PhotoImage(master=widget,data=icon_bytes(name,size,stroke),format='png')
            widget._lucide_cache=cache;widget._lucide_photo=cache[MODE]
            widget.configure(image=widget._lucide_photo)


def set_mode(mode):
    global MODE
    MODE=mode if mode in ('light','dark') else 'dark'


def resolve_mode(preference):
    if preference!='system':return preference if preference in ('light','dark') else 'dark'
    if IS_MAC:
        import subprocess
        try:
            result=subprocess.run(['/usr/bin/defaults','read','-g','AppleInterfaceStyle'],capture_output=True,text=True,timeout=2)
            return 'dark' if result.returncode==0 and result.stdout.strip().lower()=='dark' else 'light'
        except (OSError,subprocess.TimeoutExpired):return 'light'
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as key:
            return 'light' if winreg.QueryValueEx(key,'AppsUseLightTheme')[0] else 'dark'
    except OSError:return 'dark'


def color(value):
    return LIGHT.get(value.lower(),value) if MODE=='light' and isinstance(value,str) else value


def install():
    if getattr(tk.BaseWidget,'_pymenu_palette',False):return
    original_init=tk.BaseWidget.__init__
    original_configure=tk.Misc._configure
    def widget_init(self,master,widgetName,cnf={},kw={},extra=()):
        cnf=dict(cnf);kw=dict(kw)
        self.master=master
        self._palette_options={}
        _remember(self,{**cnf,**kw})
        for options in (cnf,kw):
            for key in options.keys() & COLOR_OPTIONS:options[key]=color(options[key])
        return original_init(self,master,widgetName,cnf,kw,extra)
    def configure(self,cmd,cnf,kw):
        if cmd=='configure':_remember(self,{**(cnf if isinstance(cnf,dict) else {}),**(kw if isinstance(kw,dict) else {})})
        if isinstance(cnf,dict):cnf={k:color(v) if k in COLOR_OPTIONS else v for k,v in cnf.items()}
        if isinstance(kw,dict):kw={k:color(v) if k in COLOR_OPTIONS else v for k,v in kw.items()}
        return original_configure(self,cmd,cnf,kw)
    tk.BaseWidget.__init__=widget_init
    tk.Misc._configure=configure
    tk.BaseWidget._pymenu_palette=True
