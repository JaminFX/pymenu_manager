"""Local Lucide choices and bounded, dependency-free colored ICO export."""
import base64
import re
import struct
import zlib
from pymenu_graphics import png

DEFAULT_ICON_COLOR='#7564ed'
ICON_GROUPS={
    '文件与文档':[
        ('file-code-2','代码脚本'),('file-text','文档'),('package','脚本库'),('file','文件'),
        ('file-plus','新建文件'),('file-check','检查文件'),('file-search','查找文件'),('folder','文件夹'),
        ('folder-open','打开目录'),('folders','多目录'),('folder-plus','新建目录'),('folder-check','检查目录'),
        ('folder-search','查找目录'),('archive','归档'),('archive-restore','恢复归档'),('clipboard-list','清单')],
    '音视频与图片':[
        ('image','图片'),('images','多张图片'),('camera','相机'),('video','视频'),
        ('film','胶片'),('clapperboard','场记板'),('music','音乐'),('music-2','音符'),
        ('audio-lines','音频波形'),('headphones','耳机'),('mic','麦克风'),('volume-2','音量'),
        ('disc','光盘'),('radio','广播'),('play','运行'),('pause','暂停')],
    '开发与工具':[
        ('wrench','工具'),('settings-2','设置'),('code-xml','代码'),('terminal','终端'),
        ('square-terminal','命令窗口'),('bug','调试'),('bug-play','运行调试'),('braces','花括号'),
        ('brackets','方括号'),('binary','二进制'),('git-branch','分支'),('git-commit-horizontal','提交'),
        ('database','数据库'),('file-json','JSON 文件'),('cog','齿轮'),('puzzle','组件')],
    '网络与传输':[
        ('download','下载'),('upload','上传'),('cloud','云端'),('cloud-download','云下载'),
        ('cloud-upload','云上传'),('globe','互联网'),('wifi','无线网络'),('network','网络'),
        ('server','服务器'),('send','发送'),('link','链接'),('external-link','外部链接'),
        ('refresh-cw','刷新'),('repeat','循环'),('share-2','分享'),('rss','订阅')],
    '整理与办公':[
        ('search','搜索'),('list-checks','任务清单'),('check','完成'),('square-check','勾选'),
        ('calendar-days','日历'),('clock','时钟'),('timer','计时器'),('alarm-clock','提醒'),
        ('bookmark','书签'),('tag','标签'),('tags','多标签'),('star','星标'),
        ('heart','收藏'),('copy','复制'),('scissors','剪切'),('trash-2','删除')],
    '系统与设备':[
        ('shield-check','安全'),('shield-alert','安全提醒'),('lock-keyhole','锁定'),('key-round','密钥'),
        ('zap','快捷工具'),('monitor','显示器'),('laptop','笔记本'),('smartphone','手机'),
        ('hard-drive','硬盘'),('usb','USB'),('cpu','处理器'),('memory-stick','内存'),
        ('battery','电池'),('power','电源'),('printer','打印机'),('keyboard','键盘')],
}
ICON_CHOICES=tuple(item for group in ICON_GROUPS.values() for item in group)
ICON_NAMES=frozenset(name for name,label in ICON_CHOICES)


def normalize_icon_color(value):
    if not isinstance(value,str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',value):
        raise ValueError('颜色请输入 #RRGGBB，例如 #168045')
    return value.lower()


def icon_selection(path):
    """Recognize both existing purple icons and new color-specific filenames."""
    from pathlib import Path
    stem=Path(path).stem
    if not stem.startswith('lucide-'):return None,DEFAULT_ICON_COLOR
    name=stem[7:]
    if name in ICON_NAMES:return name,DEFAULT_ICON_COLOR
    name,_,color=name.rpartition('-')
    if name in ICON_NAMES and re.fullmatch('[0-9a-fA-F]{6}',color):return name,'#'+color.lower()
    return None,DEFAULT_ICON_COLOR


def colored_ico(name,color):
    from pymenu_widgets import ICONS
    if name not in ICON_NAMES:raise ValueError('未知图标')
    color=normalize_icon_color(color)
    rgb=bytes(int(color[index:index+2],16) for index in (1,3,5))
    sizes=(16,24,32,48,64)
    layers=[]
    for size in sizes:
        alpha=zlib.decompress(base64.b64decode(ICONS[name][str(size)]))
        if len(alpha)!=size*size:raise ValueError('图标掩码尺寸错误')
        pixels=b''.join(rgb+bytes((coverage,)) for coverage in alpha)
        layers.append(png(size,size,pixels))
    offset=6+16*len(layers);directory=[]
    for size,layer in zip(sizes,layers):
        directory.append(struct.pack('<4B2H2I',size,size,0,0,1,32,len(layer),offset))
        offset+=len(layer)
    return struct.pack('<3H',0,1,len(layers))+b''.join(directory)+b''.join(layers)
