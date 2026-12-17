"""Platform-independent dark action buttons with native-resolution Lucide strokes."""
import json
import base64
import zlib
from functools import lru_cache
import tkinter as tk
from platform_bridge import UI_FONT,EMOJI_FONT
import tkinter.font as tkfont
from pathlib import Path
from pymenu_graphics import rounded_png, png, rgb, checkbox_png
import appearance
appearance.install()

ASSETS = Path(__file__).resolve().parent / "assets"
ICONS = json.loads((ASSETS / "icon-masks.json").read_text(encoding="utf-8"))


def button_content(text):
    """Keep the existing dynamic labels while replacing their emoji with Lucide."""
    cleaned = text.lstrip("📂📋ℹ⚙✏✕＋+↩↪✅ ✨▶⏸🗑🔨⬆⬇🔄📥📤📦🔗")
    for needle, icon in (("全部脚本", "layout-grid"), ("桌面空白", "monitor"),
                         ("右键文件夹", "folder"), ("文件夹空白", "folder-open"), ("右键文件", "file-text"),
                         ("移出", "folder-output"), ("迁入", "folder-input"), ("嵌入", "package"),
                         ("启用", "play"), ("禁用", "ban"), ("编辑", "pencil"),
                         ("移除", "trash-2"), ("修复", "wrench"), ("刷新", "refresh-cw"),
                         ("上移", "arrow-up"), ("下移", "arrow-down"),
                         ("导入", "download"), ("导出", "upload"), ("浏览", "folder-open"),
                         ("内部", "package"), ("外部", "link"),
                         ("注册", "plus"), ("选择图标", "image"),
                         ("已复制", "check"), ("打开", "folder-open"),
                         ("设置", "settings-2"), ("关于", "info"),
                         ("关闭编辑", "panel-right-close"), ("编辑模式", "panel-right-open"),
                         ("撤销", "undo-2"), ("回撤", "redo-2"),
                         ("删除", "trash-2"), ("清空", "trash-2"),
                         ("保存", "save"), ("全不选", "square-dashed"),
                         ("全选", "list-checks"), ("添加", "plus"),
                         ("合并", "layers-2"), ("复制", "copy")):
        if needle in cleaned:
            return cleaned, icon
    if text.strip() == "✕":
        return "", "x"
    return cleaned, None


def icon_bytes(name, size, color,*,literal=False):
    return _icon_bytes(name,size,color if literal else appearance.color(color))


@lru_cache(maxsize=256)
def _icon_bytes(name, size, color):
    size = max(12, min(48, int(size)))
    alpha = zlib.decompress(base64.b64decode(ICONS[name][str(size)]))
    tint = rgb(color)
    pixels = bytearray(size*size*4)
    for index, coverage in enumerate(alpha):
        pixels[index*4:index*4+4] = bytes((*tint, coverage))
    return png(size, size, pixels)


def icon_label(parent, name, color, bg, size=20, **kwargs):
    photo = tk.PhotoImage(master=parent, data=icon_bytes(name, size, color), format="png")
    label = tk.Label(parent, image=photo, bg=bg, **kwargs)
    label._lucide_photo = photo
    label._lucide_spec = (name,color,size)
    label._lucide_cache = {appearance.MODE:photo}
    return label


def draw_checkbox(canvas, checked, color):
    canvas.delete("all")
    canvas._check_photo = tk.PhotoImage(master=canvas, data=checkbox_png(18, color, canvas.cget("bg"), bool(checked)), format="png")
    canvas.create_image(0, 0, image=canvas._check_photo, anchor="nw")


def tint(widget, color, amount):
    rgb = widget.winfo_rgb(color)
    return "#" + "".join(f"{max(0, min(255, round(c/257*(1-amount)+255*amount))):02x}" for c in rgb)


class ActionButton(tk.Canvas):
    """Button-compatible commands, state, cget, focus and activation on both OSes."""
    OPTIONS = {"text", "command", "font", "fg", "bg", "state", "padx", "pady",
               "image", "compound", "relief", "cursor", "activebackground",
               "activeforeground", "disabledforeground", "minwidth", "minheight", "icon", "align", "bordercolor", "literal"}

    def __init__(self, master=None, **kw):
        self._values = {"text": "", "command": None, "font": ("TkDefaultFont", 10),
                        "fg": "#e8f4ff", "bg": "#1e2d47", "state": "normal",
                        "padx": 14, "pady": 6, "cursor": "hand2", "minwidth": 76, "minheight": 36,
                        "icon": None, "align": "center", "bordercolor": None, "literal": False}
        canvas_options = {key: value for key, value in kw.items() if key not in self.OPTIONS}
        self._values.update({key: value for key, value in kw.items() if key in self.OPTIONS})
        self._hovered = self._pressed = False
        super().__init__(master, background=master.cget("bg"), borderwidth=0,
                         highlightthickness=0, takefocus=1, **canvas_options)
        self._font = tkfont.Font(self, font=self._values["font"])
        self._text_label = tk.Label(self, font=self._font, borderwidth=0,
                                    highlightthickness=0, padx=0, pady=0, takefocus=0)
        self._photos = {}
        self.bind("<Configure>", self._paint)
        self.bind("<Map>", self._paint)
        self.bind("<Enter>", self._enter)
        self.bind("<Leave>", self._leave)
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<FocusIn>", self._paint)
        self.bind("<FocusOut>", self._paint)
        self.bind("<KeyPress-space>", self._key_press)
        self.bind("<KeyRelease-space>", self._key_release)
        self.bind("<Return>", self._key_release)
        for sequence, handler in (("<Enter>", self._enter), ("<Leave>", self._leave),
                                  ("<ButtonPress-1>", self._press), ("<ButtonRelease-1>", self._release)):
            self._text_label.bind(sequence, handler)
        self._measure()

    def _measure(self):
        self._label, self._icon = button_content(self._values["text"])
        if self._values['literal']:
            self._label,self._icon=self._values['text'],None
        self._icon = self._values.get("icon") or self._icon
        if self._icon not in ICONS:
            self._icon = None
        self._icon_size = max(14, round(self._font.metrics("linespace") * .86))
        width = self._font.measure(self._label) + 2*int(self._values["padx"])
        if self._icon:
            width += self._icon_size + (6 if self._label else 0)
        height = max(22, self._font.metrics("linespace") + 2*int(self._values["pady"]) + 4)
        if self._values.get("image"):
            image = self._values["image"]
            width = max(width, image.width()+2*int(self._values["padx"]))
            height = image.height()+self._font.metrics("linespace")+2*int(self._values['pady'])+6
        super().configure(width=max(self._values["minwidth"], width+4), height=max(self._values["minheight"], height),
                          takefocus=0 if self._values["state"] == "disabled" else 1,
                          cursor="arrow" if self._values["state"] == "disabled" else "hand2")
        self._paint()

    def configure(self, cnf=None, **kw):
        if cnf is not None:
            if isinstance(cnf, str):
                return self.cget(cnf)
            kw = {**cnf, **kw}
        if not kw:
            return super().configure()
        changed = set()
        for key in list(kw):
            if key in self.OPTIONS:
                value = kw.pop(key)
                if self._values.get(key) != value:
                    self._values[key] = value
                    changed.add(key)
        if kw:
            super().configure(**kw)
        if "font" in changed:
            self._font.configure(**tkfont.Font(self, font=self._values["font"]).actual())
        if changed & {"text", "font", "padx", "pady", "minwidth", "minheight", "image", "icon", "literal"}:
            self._measure()
        elif changed & {"bg", "fg", "state", "cursor", "align", "bordercolor"}:
            if changed & {"state", "cursor"}:
                super().configure(takefocus=0 if self._values["state"] == "disabled" else 1,
                                  cursor="arrow" if self._values["state"] == "disabled" else self._values["cursor"])
            self._paint()

    config = configure

    def cget(self, key):
        if key in self._values:
            return self._values[key]
        return super().cget(key)

    __getitem__ = cget

    def invoke(self):
        if self._values["state"] != "disabled" and self._values.get("command"):
            return self._values["command"]()

    def _apply_palette(self):
        self._paint()

    def _enter(self, event):
        self._hovered = True
        self._paint()

    def _leave(self, event):
        # Moving between the native text label and its canvas stays in the button.
        if (0 <= event.x_root-self.winfo_rootx() < self.winfo_width()
                and 0 <= event.y_root-self.winfo_rooty() < self.winfo_height()):
            return
        self._hovered = self._pressed = False
        self._paint()

    def _press(self, event):
        if self._values["state"] != "disabled":
            self.focus_set()
            self._pressed = True
            self._paint()

    def _release(self, event):
        pressed = self._pressed
        self._pressed = False
        self._paint()
        if pressed and 0 <= event.x_root-self.winfo_rootx() < self.winfo_width() and 0 <= event.y_root-self.winfo_rooty() < self.winfo_height():
            self.invoke()

    def _key_press(self, event):
        if self._values["state"] != "disabled":
            self._pressed = True
            self._paint()
        return "break"

    def _key_release(self, event):
        self._pressed = False
        self._paint()
        self.invoke()
        return "break"

    def _paint(self, event=None):
        if not hasattr(self, "_label") or not self.winfo_ismapped():
            return
        disabled = self._values["state"] == "disabled"
        fill = appearance.color(self._values["bg"])
        fg = appearance.color("#77718e" if disabled else self._values["fg"])
        if appearance.MODE=='light' and not disabled and self._values['bg'] in ('#5b3fd4','#19533f','#65431d','#713447','#185a6c','#4c368b'):
            fg='#ffffff'
        if not disabled:
            fill = tint(self, fill, -.13 if self._pressed else .10 if self._hovered else 0)
        w = self.winfo_width() if self.winfo_width() > 1 else self.winfo_reqwidth()
        h = self.winfo_height() if self.winfo_height() > 1 else self.winfo_reqheight()
        parent = self.master.cget("bg")
        focused = self.focus_get() == self and not disabled
        border = appearance.color("#b69aff") if focused else (appearance.color(self._values['bordercolor']) or tint(self, fill, .12))
        paint_key = (w, h, fill, fg, border, parent, self._label, self._icon, self._icon_size, str(self._font.actual()),self._values['align'])
        if paint_key == getattr(self, "_paint_key", None):
            return
        self._paint_key = paint_key
        self.delete("all")
        super().configure(bg=parent)
        background_key = ("background", w, h, fill, border, parent)
        if background_key not in self._photos:
            self._photos[background_key] = tk.PhotoImage(master=self,
                data=rounded_png(w, h, fill, border, parent, radius=8), format="png")
        self.create_image(0, 0, image=self._photos[background_key], anchor="nw")
        text_width = self._font.measure(self._label)
        total = text_width + (self._icon_size+(6 if self._label else 0) if self._icon else 0)
        x = int(self._values['padx']) if self._values['align']=='left' else round((w-total)/2)
        if self._values.get("image") and self._values.get("compound") == "top":
            image = self._values["image"]
            self.create_image(w/2, (h-self._font.metrics("linespace"))/2-2, image=image)
            self._text_label.configure(text=self._label, font=self._font, fg=fg, bg=fill)
            self._text_label.place(x=w/2, y=h-17, anchor="center")
            return
        if self._icon:
            icon_key = ("icon", self._icon, self._icon_size, fg)
            if icon_key not in self._photos:
                self._photos[icon_key] = tk.PhotoImage(master=self,
                    data=icon_bytes(self._icon, self._icon_size, fg), format="png")
            self.create_image(x, round((h-self._icon_size)/2), image=self._photos[icon_key], anchor="nw")
            x += self._icon_size + (6 if self._label else 0)
        if self._label:
            self._text_label.configure(text=self._label, font=self._font, fg=fg, bg=fill)
            self._text_label.place(x=round(x), y=round(h/2), anchor="w")
        else:
            self._text_label.place_forget()
        # Resize/hovers should not retain every old native-resolution bitmap.
        protected = {background_key}
        if self._icon:
            protected.add(icon_key)
        while len(self._photos) > 24:
            obsolete = next(key for key in self._photos if key not in protected)
            del self._photos[obsolete]
