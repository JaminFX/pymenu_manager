"""Read-only inventory and redacted secret scan of project text and zip backups."""
from pathlib import Path
import hashlib,json,os,re,zipfile,subprocess
from project_paths import ROOT,SRC,DEV,ENV,BUILD,SECURITY
PATTERNS={
    'private-key':rb'-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----',
    'aws-key':rb'(?<![A-Z0-9])(?:AKIA|ASIA)[A-Z0-9]{16}(?![A-Z0-9])',
    'github-token':rb'\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})',
    'api-secret':rb'(?<!\w)sk-[A-Za-z0-9_-]{24,}',
    'slack-token':rb'\bxox[baprs]-[A-Za-z0-9-]{20,}',
    'credential-url':rb'\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis)://[^\s:/]+:[^\s@]+@',
}
TEXT={'.py','.ps1','.iss','.txt','.md','.json','.xml','.svg','.yml','.yaml','.ini','.cfg','.toml','.lock','.env','.pem','.key','.bat','.cmd'}


def main():
    matches=[];scanned=0;archive_members=0;environment_files=[];files=[]
    def scan(name,data):
        nonlocal scanned
        scanned+=1
        for kind,pattern in PATTERNS.items():
            for match in re.finditer(pattern,data):
                matches.append({'path':name,'line':data[:match.start()].count(b'\n')+1,'type':kind,'value':'[REDACTED]'})
    for base,dirs,names in os.walk(ROOT,followlinks=False):
        dirs[:]=[d for d in dirs if not d.startswith(('.venv','.python-build','.git')) and d not in ('__pycache__','_internal','reviewed-wheels','environments')]
        for name in names:
            path=Path(base)/name;relative=str(path.relative_to(ROOT))
            if path.is_symlink():continue
            if path.name.startswith('.env'):environment_files.append(relative)
            if path.suffix.lower() in TEXT or path.name=='.gitignore':
                if path.stat().st_size<=8*1024*1024:scan(relative,path.read_bytes())
            if path.suffix.lower()=='.zip' and path.stat().st_size<=128*1024*1024:
                with zipfile.ZipFile(path) as archive:
                    budget=0
                    for member in archive.infolist():
                        if member.file_size>8*1024*1024 or Path(member.filename).suffix.lower() not in TEXT:continue
                        budget+=member.file_size
                        if budget>64*1024*1024:break
                        scan(relative+'!'+member.filename,archive.read(member));archive_members+=1
    for path in sorted(SRC.glob('*.py')):
        files.append({'path':str(path.relative_to(ROOT)),'lines':len(path.read_text(encoding='utf-8').splitlines()),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
    report={'date':'2026-12-12','runtime_third_party_python_packages':{'windows':0,'macos':1},'root_python_modules':files,
            'text_items_scanned':scanned,'zip_text_members_scanned':archive_members,'high_confidence_secret_candidates':matches,
            'environment_files':environment_files,'git_metadata_available':(ROOT/'.git').exists(),
            'limits':'Read-only pattern scan, text <=8 MiB and zip budget <=64 MiB. Environments/native binaries excluded; not a proof of absence. Git history is checked separately in git-secret-scan-4.4.2.json.'}
    target=ROOT/'dev/security/security-inventory-4.4.2.json';target.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'root_modules':len(files),'text_items':scanned,'zip_text_members':archive_members,'secret_candidates':len(matches),'environment_files':environment_files},ensure_ascii=True))


if __name__=='__main__':main()
