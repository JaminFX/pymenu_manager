"""Validated batch registration and reversible managed-library removal."""
from pathlib import Path
import os
from security_core import script_path,validate_entry,make_key
from script_library import _plain_path,MigrationError

MAX_BATCH=100


def library_has_contents(library):
    root=_plain_path(library.root)
    if not root.exists():return False
    if not root.is_dir():raise MigrationError('内部脚本库位置不是文件夹')
    return next(root.iterdir(),None) is not None


def recycle_library(entries,library,remove_registry,write_registry,persist,recycle,was_registered):
    """Recycle the entire owned library, including unregistered leftover resources."""
    root=_plain_path(library.root)
    if not library_has_contents(library):raise MigrationError('内部脚本库为空，没有可清除的内容')
    for item in root.rglob('*'):_plain_path(item)
    affected=[e for e in entries if Path(os.path.abspath(e['path'])).is_relative_to(root)]
    remaining=[e for e in entries if e not in affected]
    registered=[e for e in affected if was_registered(e)]
    attempted=[]
    def restore_menus():
        errors=[]
        for entry in attempted:
            if entry in registered:
                try:
                    ok,message=write_registry(entry)
                    if not ok:errors.append(message)
                except Exception as error:errors.append(str(error))
        return errors
    try:
        for entry in affected:
            attempted.append(entry)
            ok,error=remove_registry(entry)
            if not ok:raise MigrationError('移除内部脚本菜单失败：'+error)
        persist(remaining)
    except Exception as error:
        errors=restore_menus()
        raise MigrationError(str(error)+('；菜单恢复失败：'+'；'.join(errors) if errors else '')) from error
    try:recycle(root)
    except Exception as error:
        if root.exists():
            errors=[]
            try:persist(entries)
            except Exception as restore:errors.append('配置恢复失败：'+str(restore))
            errors+=restore_menus()
            raise MigrationError('移入回收站失败，内部库已保留：'+str(error)+('；'+'；'.join(errors) if errors else '')) from error
        return remaining,'内部库已移走，但 Windows 返回异常，请检查回收站：'+str(error)
    return remaining,''


def collect_scripts(paths,existing=()):
    if len(paths)>MAX_BATCH:raise ValueError('一次最多加载 100 个脚本，请分批处理')
    seen={os.path.normcase(str(Path(e['path']).resolve())) for e in existing}
    accepted=[];issues=[]
    for value in paths:
        try:
            path=script_path(str(Path(value).resolve()),must_exist=True)
            key=os.path.normcase(path)
            if key in seen:raise ValueError('重复路径或已在管理列表中')
            seen.add(key);accepted.append(path)
        except (OSError,ValueError,TypeError) as error:issues.append(f'{Path(value).name}：{error}')
    return accepted,issues


def register_batch(existing,drafts,write_registry,remove_registry,persist):
    if len(drafts)>MAX_BATCH:raise ValueError('一次最多注册 100 个脚本')
    updated=list(existing);results=[]
    for draft in drafts:
        candidate=None;attempted=False
        try:
            candidate=validate_entry(draft,must_exist=True)
            if any(os.path.normcase(str(Path(e['path']).resolve()))==os.path.normcase(str(Path(candidate['path']).resolve())) for e in updated):
                raise ValueError('该脚本已在管理列表中')
            candidate['reg_key']=candidate.get('reg_key') or make_key(candidate['path'])
            if candidate['enabled']:
                attempted=True
                ok,error=write_registry(candidate)
                if not ok:raise ValueError(error)
            persist(updated+[candidate])
            updated.append(candidate);results.append((True,''))
        except Exception as error:
            recovery=''
            if candidate is not None and attempted:
                # A failed registry call may have already written some targets.
                ok,message=remove_registry(candidate)
                if not ok:recovery='；部分菜单清理失败：'+message
            results.append((False,str(error)+recovery))
    return updated,results
