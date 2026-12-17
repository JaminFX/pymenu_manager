"""Read-only discovery and preview-checked PT year updates; never execute scripts."""
from pathlib import Path
import hashlib
import os
import re
from security_core import plain_path,read_script_source,backup_file,atomic_write

PT_YEAR=re.compile(r'_PT([0-9]{4})(?![0-9])')


def source_digest(text,encoding):
    return hashlib.sha256(text.encode(encoding)).hexdigest()


def scan_folder(folder,cancel=None,templates=True):
    result={'odt_files':[],'pt_scripts':[],'pt_years':{},'pt_counts':{},'fingerprints':{},
            'scripts_checked':0,'errors':[],'error_count':0}
    root=plain_path(folder)
    if not root.is_dir():raise ValueError('脚本存放位置不是现存文件夹')
    result['root']=str(root)
    def error(value):
        result['error_count']+=1
        if len(result['errors'])<100:result['errors'].append(str(value))
    for base,dirs,files in os.walk(root,followlinks=False,onerror=error):
        if cancel is not None and cancel.is_set():return result
        dirs[:]=sorted(d for d in dirs if not (Path(base)/d).is_symlink() and not (Path(base)/d).is_junction())
        for name in sorted(files):
            if cancel is not None and cancel.is_set():return result
            path=Path(base)/name
            if path.is_symlink() or path.is_junction():continue
            if templates and name.lower()=='template.odt':result['odt_files'].append(str(path))
            if path.suffix.lower() not in ('.py','.pyw'):continue
            result['scripts_checked']+=1
            try:text,encoding=read_script_source(path)
            except (OSError,ValueError,UnicodeError) as failure:
                error(str(path)+'：'+str(failure));continue
            counts={}
            for match in PT_YEAR.finditer(text):counts[match[1]]=counts.get(match[1],0)+1
            if not counts:continue
            key=str(path)
            result['pt_scripts'].append(key);result['pt_years'][key]=tuple(counts)
            result['pt_counts'][key]=counts;result['fingerprints'][key]=source_digest(text,encoding)
    return result


def year_plan(scan,new_year):
    if not re.fullmatch('[0-9]{4}',new_year):raise ValueError('年份必须为四位数字')
    return [{'path':path,'years':tuple(year for year in scan['pt_years'][path] if year!=new_year),
             'count':sum(count for year,count in scan['pt_counts'][path].items() if year!=new_year),
             'fingerprint':scan['fingerprints'][path]}
            for path in scan['pt_scripts'] if any(year!=new_year for year in scan['pt_years'][path])]


def replace_years(path,new_year,*,old_year=None,backup=True,expected_digest=None):
    try:
        if not re.fullmatch('[0-9]{4}',new_year) or (old_year is not None and not re.fullmatch('[0-9]{4}',old_year)):
            raise ValueError('年份必须为四位数字')
        path=plain_path(path)
        text,encoding=read_script_source(path)
        if expected_digest is not None and source_digest(text,encoding)!=expected_digest:
            raise ValueError('脚本在预览后发生变化，已跳过；请重新检查后再修改')
        count=0
        def replacement(match):
            nonlocal count
            if match[1]==new_year or (old_year is not None and match[1]!=old_year):return match[0]
            count+=1;return '_PT'+new_year
        updated=PT_YEAR.sub(replacement,text)
        if not count:return True,'无需修改',0
        if backup:backup_file(path)
        atomic_write(path,updated.encode(encoding))
        return True,'',count
    except (OSError,ValueError,UnicodeError) as error:return False,str(error),0
