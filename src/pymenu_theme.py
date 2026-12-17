"""Consistent Tk controls used by the manager and every application dialog."""
import ctypes
from ctypes import wintypes
from pathlib import Path
import tkinter as tk
from platform_bridge import UI_FONT,EMOJI_FONT
from tkinter import ttk
from pymenu_widgets import ActionButton, icon_bytes
from pymenu_graphics import rounded_png, checkbox_png, png
from appearance import color
from window_position import place_popup
from platform_bridge import IS_MAC

SURFACE = '#191925'
INPUT = '#242435'
BORDER = '#34344b'
TEXT = '#e7e5f5'
MUTED = '#a6a2c5'
PURPLE = '#8865f8'


class RoundedPanel(tk.Frame):
    def __init__(self, master, bg=SURFACE, **kw):
        self.fill = bg
        self.border = kw.pop('highlightbackground', BORDER)
        kw.pop('highlightthickness', None)
        super().__init__(master, bg=master.cget('bg'), **kw)
        self.back = tk.Canvas(self, highlightthickness=0, bd=0, bg=master.cget('bg'))
        self.back.place(x=0, y=0, relwidth=1, relheight=1)
        self.bind('<Configure>', self._paint)

    def cget(self, key):
        return color(self.fill) if key in ('bg', 'background') else super().cget(key)

    def _apply_palette(self):self._paint()

    def _paint(self, event=None):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 3 or h < 3:
            return
        key=(w,h,color(self.fill),color(self.border),self.master.cget('bg'))
        if key==getattr(self,'_paint_key',None):return
        self._paint_key=key;cache=getattr(self,'_paint_cache',{})
        if key not in cache:
            if len(cache)>=4:cache.clear()
            cache[key]=tk.PhotoImage(master=self,data=rounded_png(*key,radius=12),format='png')
        self._paint_cache=cache;self.photo=cache[key]
        if hasattr(self,'_back_item'):self.back.itemconfigure(self._back_item,image=self.photo)
        else:self._back_item=self.back.create_image(0,0,image=self.photo,anchor='nw')
        self.tk.call('lower', self.back._w)  # Lower the window, not canvas items.


class RoundedEntry(tk.Frame):
    """Native editable text inside a padded rounded focus outline."""
    def __init__(self, master, **kw):
        self.placeholder = kw.pop('placeholder', '')
        self.fill = kw.pop('bg', INPUT)
        self.outline = kw.pop('highlightbackground', BORDER)
        self.focus_color = kw.pop('highlightcolor', PURPLE)
        kw.pop('highlightthickness', None)
        kw.pop('relief', None)
        super().__init__(master, bg=master.cget('bg'), height=36)
        self.back = tk.Canvas(self, bg=master.cget('bg'), bd=0, highlightthickness=0)
        self.back.place(x=0, y=0, relwidth=1, relheight=1)
        self.input = tk.Entry(self, bg=self.fill, bd=0, highlightthickness=0, **kw)
        self.input.pack(fill='both', expand=True, padx=11, pady=8)
        self.hint = tk.Label(self, text=self.placeholder, bg=self.fill, fg='#77728e',
                             font=kw.get('font', (UI_FONT, 10)), bd=0, cursor='xterm')
        self.hint.bind('<Button-1>', lambda e: self.input.focus_set())
        self.variable = kw.get('textvariable')
        if self.variable is not None:
            self._trace = self.variable.trace_add('write', self._hint)
            self.bind('<Destroy>', self._dispose, add='+')
        self.bind('<Configure>', self._paint)
        self.input.bind('<FocusIn>', self._paint, add='+')
        self.input.bind('<FocusOut>', self._paint, add='+')

    def _dispose(self,event):
        if event.widget == self and self.variable is not None:
            self.variable.trace_remove('write',self._trace)

    def _apply_palette(self):self._paint()

    def _hint(self,*args):
        if self.placeholder and not self.input.get() and self.focus_get()!=self.input:
            self.hint.place(x=12,rely=.5,anchor='w')
        else:self.hint.place_forget()

    def _paint(self, event=None):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 3 or h < 3:
            return
        outline = self.focus_color if self.focus_get() == self.input else self.outline
        key=(w,h,color(self.fill),color(outline),self.master.cget('bg'))
        if key==getattr(self,'_paint_key',None):self._hint();return
        self._paint_key=key;cache=getattr(self,'_paint_cache',{})
        if key not in cache:
            if len(cache)>=4:cache.clear()
            cache[key]=tk.PhotoImage(master=self,data=rounded_png(*key,radius=8),format='png')
        self._paint_cache=cache;self.photo=cache[key]
        if hasattr(self,'_back_item'):self.back.itemconfigure(self._back_item,image=self.photo)
        else:self._back_item=self.back.create_image(0,0,image=self.photo,anchor='nw')
        self.tk.call('lower', self.back._w)
        self._hint()

    def get(self): return self.input.get()
    def delete(self, *args): return self.input.delete(*args)
    def insert(self, *args): return self.input.insert(*args)
    def focus_set(self): return self.input.focus_set()
    def selection_range(self, *args): return self.input.selection_range(*args)
    def icursor(self, *args): return self.input.icursor(*args)


class CheckButton(tk.Frame):
    def __init__(self, master, text='', variable=None, command=None, bg=SURFACE, fg=MUTED, **kw):
        font = kw.get('font', (UI_FONT, 9))
        super().__init__(master, bg=bg, cursor='hand2', takefocus=1)
        self.variable = variable if variable is not None else tk.BooleanVar(self, False)
        self.command = command
        self.box = tk.Label(self, bg=bg, bd=0)
        self.box.pack(side='left', padx=(0, 7))
        self.label = tk.Label(self, text=text, bg=bg, fg=fg, font=font, bd=0)
        self.label.pack(side='left', pady=4)
        for widget in (self, self.box, self.label):
            widget.bind('<Button-1>', self._toggle)
        self.bind('<space>', self._toggle)
        self.bind('<FocusIn>', self._paint)
        self.bind('<FocusOut>', self._paint)
        self._trace = self.variable.trace_add('write', self._paint)
        self.bind('<Destroy>', self._dispose, add='+')
        self._paint()

    def _dispose(self, event):
        if event.widget == self:
            self.variable.trace_remove('write', self._trace)

    def _paint(self, *args):
        if not self.winfo_exists(): return
        stroke = PURPLE if self.variable.get() else '#66617e'
        key=(color(stroke),self.cget('bg'),bool(self.variable.get()))
        cache=getattr(self,'_paint_cache',{})
        if key not in cache:
            if len(cache)>=8:cache.clear()
            cache[key]=tk.PhotoImage(master=self,data=checkbox_png(18,*key),format='png')
        self._paint_cache=cache;self.photo=cache[key]
        self.box.configure(image=self.photo)

    def _toggle(self, event=None):
        self.focus_set()
        self.variable.set(not self.variable.get())
        if self.command: self.command()
        return 'break'

    def _apply_palette(self):self._paint()


class Scrollbar(tk.Canvas):
    """Arrowless rounded thumb; identical in lists, settings and icon pages."""
    def __init__(self, master, orient='vertical', command=None, **kw):
        kw.pop('style', None)
        bg = kw.pop('bg', master.cget('bg'))
        super().__init__(master, width=12, height=0, bg=bg, bd=0, highlightthickness=0, **kw)
        self.command = command
        self.first, self.last = 0., 1.
        self.hover = False
        self.bind('<Configure>', self._paint)
        self.bind('<Enter>', lambda e: self._hover(True))
        self.bind('<Leave>', lambda e: self._hover(False))
        self.bind('<Button-1>', self._press)
        self.bind('<B1-Motion>', self._drag)

    def _hover(self, value): self.hover = value; self._paint()

    def _apply_palette(self):self._paint()

    def set(self, first, last):
        self.first, self.last = float(first), float(last)
        self._paint()

    def _geometry(self):
        height = max(1, self.winfo_height()-8)
        length = min(height, max(28, height*(self.last-self.first)))
        travel = height-length
        start = 4+travel*self.first/max(.00001, 1-(self.last-self.first))
        return start, length, travel

    def _paint(self, event=None):
        # Retain the canvas item during high-frequency trackpad scrolling.
        if self.last-self.first >= .999:
            if hasattr(self,'_thumb'):self.itemconfigure(self._thumb,state='hidden')
            return
        top, length, _ = self._geometry()
        x = self.winfo_width()/2
        stroke = '#9b83d7' if self.hover else '#655b82'
        if not hasattr(self,'_thumb'):
            self._thumb=self.create_line(x,top+4,x,top+length-4,width=6,capstyle='round')
        self.coords(self._thumb,x,top+4,x,top+length-4)
        self.itemconfigure(self._thumb,fill=color(stroke),state='normal')

    def _press(self, event):
        top, length, travel = self._geometry()
        self.drag_y, self.drag_first = event.y, self.first
        if not top <= event.y <= top+length and self.command:
            fraction = max(0, min(1, (event.y-4-length/2)/max(1, travel)))
            self.command('moveto', fraction*(1-self.last+self.first))
            self.drag_first = fraction*(1-self.last+self.first)

    def _drag(self, event):
        if self.command:
            _, _, travel = self._geometry()
            self.command('moveto', self.drag_first+(event.y-self.drag_y)/max(1, travel)*(1-self.last+self.first))


class SegmentedNotebook(tk.Frame):
    """Fixed-size segmented tabs. Selected state changes color, never geometry."""
    def __init__(self, master, **kw):
        kw.pop('style', None)
        super().__init__(master, bg=master.cget('bg'), **kw)
        self.strip = tk.Frame(self, bg=self.cget('bg'))
        self.strip.pack(fill='x', pady=(0, 10))
        self.content = tk.Frame(self, bg=self.cget('bg'))
        self.content.pack(fill='both', expand=True)
        self.pages, self.buttons, self.current = [], [], None

    def add(self, child, text='', builder=None):
        index = len(self.pages)
        self.pages.append(child)
        child._lazy_builder=builder
        button = ActionButton(self.strip, text=text.strip(), bg=INPUT, fg=MUTED,
                              minheight=36, padx=9, font=(UI_FONT, 9),
                              command=lambda: self.select(index))
        self.buttons.append(button)
        columns = 3 if len(self.pages) <= 3 else 4
        for i, item in enumerate(self.buttons):
            item.grid(row=i//columns, column=i%columns, sticky='ew', padx=3, pady=3)
        for col in range(columns): self.strip.columnconfigure(col, weight=1, uniform='tabs')
        if self.current is None: self.select(0)

    def select(self, index=None):
        if index is None: return str(self.pages[self.current])
        if not isinstance(index, int): index = [str(p) for p in self.pages].index(str(index))
        if self.current is not None: self.pages[self.current].pack_forget()
        self.current = index
        builder=getattr(self.pages[index],'_lazy_builder',None)
        if builder:
            self.pages[index]._lazy_builder=None
            builder()
        self.pages[index].pack(in_=self.content, fill='both', expand=True)
        for i, button in enumerate(self.buttons):
            button.configure(bg='#4c368b' if i == index else INPUT, fg='#ffffff' if i == index else MUTED)
        self.event_generate('<<NotebookTabChanged>>')

    def tabs(self): return tuple(str(page) for page in self.pages)


class PopupMenu(tk.Toplevel):
    def __init__(self, owner, items, x, y):
        super().__init__(owner, bg=owner.cget('bg'))
        self.withdraw()
        self.overrideredirect(True)
        self.attributes('-topmost', True)
        if IS_MAC:
            # Aqua composites transparent canvas corners against black.
            # Keep the complete menu surface opaque, as for Mac tooltips.
            self.configure(bg=INPUT)
            panel=tk.Frame(self,bg=INPUT,bd=0,highlightthickness=1,highlightbackground=BORDER)
        else:
            popup_background(self)
            panel = RoundedPanel(self, bg=INPUT)
        self.panel=panel
        panel.pack(fill='both', expand=True)
        self.buttons = []
        for label, icon, command, enabled, danger in items:
            button = ActionButton(panel, text=label, icon=icon, command=lambda c=command: self._activate(c),
                                  bg=INPUT, fg='#fb8495' if danger else TEXT, minwidth=216, minheight=36,
                                  state='normal' if enabled else 'disabled', font=(UI_FONT, 10),
                                  align='left',bordercolor=INPUT)
            button.pack(fill='x', padx=7, pady=2)
            self.buttons.append(button)
        self.update_idletasks()
        place_popup(self,x,y)
        self.grab_set()
        self.focus_force()
        self.bind('<Escape>', lambda e: self.destroy())
        self.bind('<FocusOut>', lambda e: self.after_idle(self._check_focus))
        self.bind('<ButtonPress-1>', self._outside, add='+')
        self.bind('<Down>', lambda e: self._focus_step(1))
        self.bind('<Up>', lambda e: self._focus_step(-1))

    def _outside(self, event):
        if not (self.winfo_rootx() <= event.x_root < self.winfo_rootx()+self.winfo_width()
                and self.winfo_rooty() <= event.y_root < self.winfo_rooty()+self.winfo_height()):
            self.destroy()

    def _check_focus(self):
        if self.winfo_exists():
            focused=self.focus_get()
            if focused is None or focused.winfo_toplevel()!=self:self.destroy()

    def _focus_step(self, delta):
        active = [b for b in self.buttons if b.cget('state') != 'disabled']
        current = self.focus_get()
        if active: active[((active.index(current) if current in active else -1)+delta)%len(active)].focus_set()
        return 'break'

    def _activate(self, command):
        self.destroy()
        command()


def popup_background(window):
    if IS_MAC:
        window.wm_attributes('-transparent',True)
        window.configure(bg='systemTransparent')
    else:
        window.configure(bg='#010203')
        try:window.wm_attributes('-transparentcolor','#010203')
        except tk.TclError:window.configure(bg=INPUT)


def scroll_amount(raw,precise=False):
    if precise:
        value=int(raw)&0xffff
        if value>=0x8000:value-=0x10000
        # Tk packs signed device deltas; yview uses the opposite sign.
        # Keep the existing Windows routing; this fixes the Mac Tk 9 path.
        return max(-4,min(4,-value if IS_MAC else value))
    if not raw:return 0
    return (-1 if raw>0 else 1)*(1 if IS_MAC else 3)


class _ScrollBatch:
    """Combine Mac gesture bursts into one view update per display frame."""
    def __init__(self,toplevel):
        self.toplevel=toplevel
        self.pending={}
        self.job=None

    def add(self,widget,delta):
        self.pending[widget]=self.pending.get(widget,0)+delta
        if self.job is None:self.job=self.toplevel.after(16,self.flush)

    def flush(self):
        self.job=None
        pending,self.pending=self.pending,{}
        for widget,delta in pending.items():
            try:
                if delta and widget.winfo_exists():widget.yview_scroll(delta,'units')
            except tk.TclError:pass

    def cancel(self):
        if self.job is not None:self.toplevel.after_cancel(self.job)
        self.job=None
        self.pending.clear()


def install_scrolling(toplevel):
    """Route wheel to nearest scrollable ancestor, without global bind_all leaks."""
    if getattr(toplevel,'_scrolling_installed',False):return
    toplevel._scrolling_installed=True
    batch=_ScrollBatch(toplevel) if IS_MAC else None
    def wheel(event,precise=False):
        widget = event.widget
        scrollable=False
        delta = (-3 if event.num == 4 else 3 if event.num == 5 else scroll_amount(event.delta,precise))
        if not delta:return
        # A stationary pointer must not leave a delayed row tooltip on screen
        # while the rows underneath it move.
        target=widget
        while target is not None:
            tooltip=getattr(target,'_tooltip',None)
            if tooltip:tooltip.hide()
            if target==toplevel:break
            target=target.master
        while widget is not None and widget != toplevel:
            if isinstance(widget, (tk.Canvas, ttk.Treeview,tk.Text,tk.Listbox)):
                try:
                    first, last = widget.yview()
                    if last-first < .999 and ((delta < 0 and first > 0) or (delta > 0 and last < 1)):
                        if batch:batch.add(widget,delta)
                        else:widget.yview_scroll(delta, 'units')
                        return 'break'
                    # Stop the native class binding from processing the same
                    # event again at a boundary; still try an outer scroller.
                    scrollable=True
                except (tk.TclError, ValueError): pass
            widget = widget.master
        if scrollable:return 'break'
    tag='PyMenuScroll'+str(toplevel)
    for seq,handler in [('<MouseWheel>',wheel),('<Button-4>',wheel),('<Button-5>',wheel),
                        ('<TouchpadScroll>',lambda event:wheel(event,True))]:
        try:toplevel.bind_class(tag,seq,handler)
        except tk.TclError:pass  # Tk 8 does not define TouchpadScroll.
    def attach(widget):
        if widget.winfo_toplevel()!=toplevel:return
        tags=widget.bindtags()
        if tag not in tags:widget.bindtags((tag,*tags))
        for child in widget.winfo_children():attach(child)
    attach(toplevel)
    toplevel.bind('<Map>',lambda event:attach(event.widget),add='+')
    def cleanup(event):
        if event.widget==toplevel:
            if batch:batch.cancel()
            for seq in ('<MouseWheel>','<Button-4>','<Button-5>','<TouchpadScroll>'):
                try:toplevel.unbind_class(tag,seq)
                except tk.TclError:pass
    toplevel.bind('<Destroy>',cleanup,add='+')


class Tooltip:
    """Small delayed hints. Never grabs focus or changes a control's value."""
    def __init__(self,widget,text):
        self.widget,self.text=widget,text
        self.timer=self.popup=None
        self.current=''
        targets=[widget]
        if isinstance(widget,ActionButton):targets.append(widget._text_label)
        elif isinstance(widget,CheckButton):targets.extend([widget.box,widget.label])
        for target in targets:
            target.bind('<Enter>',self._schedule,add='+')
            target.bind('<Leave>',self.hide,add='+')
            target.bind('<ButtonPress>',self.hide,add='+')
            target.bind('<Destroy>',self.hide,add='+')
        if callable(text):widget.bind('<Motion>',self._schedule,add='+')
        widget._tooltip=self

    def _schedule(self,event):
        text=self.text(event) if callable(self.text) else self.text
        if text==self.current and (self.timer or self.popup):return
        self.hide();self.current=text
        if text:
            self.x,self.y=event.x_root+12,event.y_root+22
            self.timer=self.widget.after(550,self.show)

    def show(self):
        self.timer=None
        if not self.widget.winfo_exists():return
        self.popup=tk.Toplevel(self.widget,bg='#303044' if IS_MAC else '#010203');self.popup.withdraw()
        self.popup.overrideredirect(True)
        if IS_MAC:
            # Aqua can composite transparent child canvases against black.
            # A solid tooltip surface avoids black corners and edge halos.
            panel=tk.Frame(self.popup,bg='#303044',bd=0,
                           highlightthickness=1,highlightbackground=BORDER)
        else:
            popup_background(self.popup)
            panel=RoundedPanel(self.popup,bg='#303044')
        panel.pack(fill='both',expand=True)
        tk.Label(panel,text=self.current,bg='#303044',fg=TEXT,font=(UI_FONT,9),
                 wraplength=450,justify='left').pack(padx=12,pady=9)
        self.popup.update_idletasks()
        place_popup(self.popup,self.x,self.y)

    def hide(self,event=None):
        if self.timer:
            self.widget.after_cancel(self.timer);self.timer=None
        if self.popup:
            self.popup.destroy();self.popup=None
        self.current=''


def install_tooltips(root):
    descriptions={
        '批量加载':'一次选择多个 .py / .pyw 脚本，逐项设置菜单名称、图标、显示位置和启用状态。',
        '清除内部脚本':'确认后清空整个内部脚本库并移到回收站，不受列表选择影响；同步移除菜单和记录，自动备份配置。',
        '亮色':'切换为亮色皮肤并保存，下次启动自动恢复。也可在设置中选择跟随系统。',
        '暗色':'切换为暗色皮肤并保存，下次启动自动恢复。也可在设置中选择跟随系统。',
        '注册到右键菜单':'将脚本登记到管理列表，并按“显示在”注册菜单。取消“添加后启用菜单”时只登记、暂不启用。',
        '选择图标':'可选 Lucide、表情或自己的 ICO；未选图标时不会为菜单指定自定义图标。',
        '未选图标':'尚未为这条菜单选择自定义图标。',
        '迁入内部':'把选中的外部脚本移到软件的 pymenu_scripts 文件夹；可选复制相邻资源。',
        '移出内部':'将内部脚本和资源移到选定位置，保留菜单的启用状态。',
        '启用':'启用所选脚本的全局右键菜单。',
        '禁用':'仅关闭所选脚本的菜单入口，保留脚本和资源文件。',
        '移除':'移除管理记录和菜单入口，不删除脚本文件。',
        '修复':'检查脚本路径，并修复所选项目的菜单注册；没有选择时检查全部项目。',
        '全选':'选中当前分类和搜索结果中的所有脚本，也可按 Ctrl+A。',
        '取消选择':'取消当前所有勾选，不会禁用或移除脚本。',
        '导出配置':'导出管理配置 JSON；不包含脚本文件和内部资源。',
        '导入配置':'导入配置，并检查脚本路径与菜单注册。',
        '上移':'在全部脚本列表中将所选脚本上移一项。',
        '下移':'在全部脚本列表中将所选脚本下移一项。',
        '打开脚本库':'打开软件同目录的 pymenu_scripts 文件夹。备份时请一起保存。',
        '保存并批量替换姓名':'先预览将修改的模板；确认后只替换指定的旧姓名文本，可备份原文件。',
        '扫描':'重新扫描脚本目录，读取 template.odt 姓名和命名脚本年份。',
    }
    def visit(widget):
        if isinstance(widget,ActionButton):
            text=widget.cget('text').strip()
            if text in descriptions:Tooltip(widget,descriptions[text])
        elif isinstance(widget,CheckButton) and widget.label.cget('text')=='添加后启用菜单':
            Tooltip(widget,'取消勾选后只登记脚本，可先迁入内部库，以后再启用右键菜单。')
        for child in widget.winfo_children():visit(child)
    visit(root)


def ico_photo(master, filename, size=20):
    """Render Windows ICO with the OS loader, without adding imaging dependencies."""
    if Path(filename).suffix.lower()!='.ico' or Path(filename).stat().st_size>4*1024*1024:
        raise ValueError('ICO 图标格式不符或超过 4 MiB')
    if IS_MAC:
        from portable_icons import ico_png
        import math
        photo=tk.PhotoImage(master=master,data=ico_png(Path(filename).read_bytes(),size),format='png')
        divisor=math.gcd(photo.width(),size)
        return photo.zoom(size//divisor,size//divisor).subsample(photo.width()//divisor,photo.width()//divisor)
    from ctypes import wintypes as w
    user, gdi = ctypes.WinDLL('user32', use_last_error=True), ctypes.WinDLL('gdi32', use_last_error=True)
    user.LoadImageW.argtypes = [w.HINSTANCE, w.LPCWSTR, w.UINT, ctypes.c_int, ctypes.c_int, w.UINT]
    user.LoadImageW.restype = w.HANDLE
    user.DestroyIcon.argtypes = [w.HANDLE]
    user.DrawIconEx.argtypes = [w.HDC, ctypes.c_int, ctypes.c_int, w.HANDLE, ctypes.c_int, ctypes.c_int, w.UINT, w.HBRUSH, w.UINT]
    gdi.CreateCompatibleDC.argtypes = [w.HDC]; gdi.CreateCompatibleDC.restype = w.HDC
    gdi.CreateDIBSection.argtypes = [w.HDC, ctypes.c_void_p, w.UINT, ctypes.POINTER(ctypes.c_void_p), w.HANDLE, w.DWORD]
    gdi.CreateDIBSection.restype = w.HBITMAP
    gdi.SelectObject.argtypes = [w.HDC, w.HGDIOBJ]; gdi.SelectObject.restype = w.HGDIOBJ
    gdi.DeleteObject.argtypes = [w.HGDIOBJ]; gdi.DeleteDC.argtypes = [w.HDC]
    icon = user.LoadImageW(None, str(Path(filename)), 1, size, size, 0x10)
    if not icon: raise ValueError('ICO cannot be decoded')
    dc = bitmap = previous = None
    try:
        dc = gdi.CreateCompatibleDC(None)
        # BITMAPINFOHEADER: top-down, BGRA, 32 bits.
        import struct
        header = ctypes.create_string_buffer(struct.pack('<IiiHHIIiiII', 40, size, -size, 1, 32, 0, size*size*4, 0, 0, 0, 0))
        bits = ctypes.c_void_p()
        bitmap = gdi.CreateDIBSection(dc, header, 0, ctypes.byref(bits), None, 0)
        if not bitmap or not bits.value: raise ValueError('Cannot allocate icon bitmap')
        previous = gdi.SelectObject(dc, bitmap)
        ctypes.memset(bits, 0, size*size*4)
        if not user.DrawIconEx(dc, 0, 0, icon, size, size, 0, None, 3): raise ValueError('Cannot draw icon')
        bgra = ctypes.string_at(bits, size*size*4)
        # Some older icons have no alpha. Recover coverage via their AND mask
        # by rendering over two solid backgrounds instead of assuming opaque.
        has_alpha = any(bgra[i] for i in range(3, len(bgra), 4))
        rgba = bytearray(len(bgra))
        if has_alpha:
            for i in range(0,len(bgra),4):
                b,g,r,a = bgra[i:i+4]
                rgba[i:i+4] = bytes((min(255,round(r*255/a)) if a else 0,
                    min(255,round(g*255/a)) if a else 0,min(255,round(b*255/a)) if a else 0,a))
        else:
            ctypes.memset(bits,255,size*size*4)
            user.DrawIconEx(dc,0,0,icon,size,size,0,None,3)
            white=ctypes.string_at(bits,size*size*4)
            for i in range(0,len(bgra),4):
                b,g,r,_=bgra[i:i+4]
                a=255-max(white[i]-b,white[i+1]-g,white[i+2]-r)
                rgba[i:i+4]=bytes((r,g,b,a))
        return tk.PhotoImage(master=master, data=png(size,size,rgba), format='png')
    finally:
        if previous: gdi.SelectObject(dc, previous)
        if bitmap: gdi.DeleteObject(bitmap)
        if dc: gdi.DeleteDC(dc)
        user.DestroyIcon(icon)
