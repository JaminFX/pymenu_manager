"""Repeatable, isolated UI measurements; never uses personal data or registry."""
from pathlib import Path
import argparse,cProfile,io,json,pstats,statistics,sys,tempfile,time
from unittest.mock import patch
from project_paths import ROOT,SRC,DEV,ENV,BUILD,SECURITY

import pymenu_manager as app


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--label',required=True);args=parser.parse_args()
    output=ROOT/'dev/security/performance';output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='pymenu-profile-') as directory:
        base=Path(directory);entries=[]
        for i in range(15):
            path=base/f'script-{i}.py';path.write_text('# never executed\n')
            entries.append(dict(path=str(path),label=f'Performance fixture {i}',reg_key=app.make_reg_key(str(path)),targets=[app.TARGETS[i%4]] if hasattr(app,'TARGETS') else [['文件'],['文件夹'],['文件夹空白'],['桌面空白']][i%4]))
        with patch.multiple(app,CONFIG_FILE=base/'config.json',SETTINGS_FILE=base/'settings.json',ICON_DIR=base/'icons',LIBRARY_DIR=base/'scripts',check_registry_exists=lambda e:True,is_admin=lambda:True):
            app.save_config(entries,strict=True)
            window=app.PyMenuManager();window.update();old_tree=window.tree;timings=[]
            destroyed=[];window.bind_all('<Destroy>',lambda e:destroyed.append(str(e.widget)),add='+')
            profile=cProfile.Profile();profile.enable()
            for i in range(10):
                start=time.perf_counter();window._toggle_theme();window.update()
                timings.append(round((time.perf_counter()-start)*1000,3))
            profile.disable()
            report={'fixture_scripts':15,'samples_ms':timings,'median_ms':round(statistics.median(timings),3),'max_ms':max(timings),'destroy_events':len(destroyed),'same_tree_object':window.tree is old_tree,'note':'Local source GUI toggle plus event processing; isolated files and mocked registry.'}
            stream=io.StringIO();pstats.Stats(profile,stream=stream).sort_stats('cumulative').print_stats(28)
            (output/(args.label+'-profile.txt')).write_text(stream.getvalue(),encoding='utf-8')
            (output/(args.label+'.json')).write_text(json.dumps(report,indent=2),encoding='utf-8')
            window.destroy();print(json.dumps(report))


if __name__=='__main__':main()
