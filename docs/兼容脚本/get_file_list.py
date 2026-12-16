import os
import sys
import tempfile
import subprocess

def get_clean_list():
    # 获取目标路径（如果是右键传参则用参数，否则用当前目录）
    target_dir = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
    
    if not os.path.isdir(target_dir):
        raise NotADirectoryError("请选中文件夹后执行此脚本：" + target_dir)

    # 排除列表：不想要的文件后缀
    exclude_ext = ['.bat', '.db', '.ini', '.py', '.txt']

    # 获取所有文件名（不包含文件夹）
    files = [
        f for f in os.listdir(target_dir) 
        if os.path.isfile(os.path.join(target_dir, f)) 
        and os.path.splitext(f)[1].lower() not in exclude_ext
    ]

    if not files:
        return

    # 使用系统临时目录，不在目标文件夹里生成清单
    with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', prefix='FileList_', delete=False, encoding='utf-8') as tf:
        tf.write(f"--- 路径: {target_dir} ---\n\n")
        tf.write("\n".join(files))
        temp_file_path = tf.name

    # 使用当前系统的文本编辑器打开
    # 参数列表传递路径，兼容空格和中文文件名
    if sys.platform == 'darwin':
        subprocess.Popen(['/usr/bin/open', '-t', temp_file_path])
    elif sys.platform == 'win32':
        import ctypes
        from pathlib import Path
        buffer=ctypes.create_unicode_buffer(32768)
        length=ctypes.windll.kernel32.GetSystemDirectoryW(buffer,len(buffer))
        if not length or length>=len(buffer):raise OSError('无法定位系统文本编辑器')
        subprocess.Popen([str(Path(buffer.value)/'notepad.exe'), temp_file_path])
    else:
        subprocess.Popen(['xdg-open', temp_file_path])

if __name__ == "__main__":
    get_clean_list()
