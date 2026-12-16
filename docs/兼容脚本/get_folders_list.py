import os
import sys
import tempfile
import subprocess

def get_clean_folder_list():
    # 获取目标路径（如果是右键传参则用参数，否则用当前目录）
    target_dir = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
    
    if not os.path.isdir(target_dir):
        raise NotADirectoryError("请选中文件夹后执行此脚本：" + target_dir)

    # 排除的文件夹名称（如隐藏文件夹或系统文件夹）
    exclude_folders = {'$RECYCLE.BIN', 'System Volume Information'}

    # 获取所有文件夹名称（排除文件，并过滤特定文件夹）
    folders = [
        f for f in os.listdir(target_dir) 
        if os.path.isdir(os.path.join(target_dir, f)) 
        and not f.startswith('.') 
        and f not in exclude_folders
    ]

    if not folders:
        print("未找到任何文件夹。")
        return

    # 在系统临时文件夹创建文件并写入文件夹列表
    with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', prefix='FolderList_', delete=False, encoding='utf-8') as tf:
        tf.write(f"--- 路径: {target_dir} ---\n\n")
        tf.write("\n".join(folders))
        temp_file_path = tf.name

    # 使用当前系统的文本编辑器打开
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
    get_clean_folder_list()