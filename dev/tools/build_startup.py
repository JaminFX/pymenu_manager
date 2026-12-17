"""Build the static bootloader splash asset (build-only Pillow)."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import sys
from project_paths import ROOT,SRC,DEV,ENV,BUILD,SECURITY,VERSION

from pymenu_widgets import icon_bytes
from io import BytesIO

image=Image.new('RGB',(430,210),'#151520')
draw=ImageDraw.Draw(image)
draw.rounded_rectangle((1,1,428,208),radius=14,fill='#191925',outline='#39354f',width=1)
icon=Image.open(SRC/'assets/app.png').convert('RGBA').resize((40,40),Image.Resampling.LANCZOS)
image.paste(icon,(26,30),icon)
def font(size):return ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',size)
draw.text((78,29),'PyMenu Manager',font=font(24),fill='#e7e5f5')
draw.text((79,65),f'v{VERSION}  ·  Python 脚本右键菜单工具',font=font(13),fill='#b3aed8')
draw.text((28,115),'正在启动，请稍候…',font=font(17),fill='#e7e5f5')
draw.text((28,146),'正在加载运行组件与界面',font=font(13),fill='#a6a2c5')
draw.rounded_rectangle((28,183,401,186),radius=2,fill='#343047')
draw.rounded_rectangle((28,183,129,186),radius=2,fill='#9d7fff')
image.save(ROOT/'src/assets/startup.png')
