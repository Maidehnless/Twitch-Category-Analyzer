"""Install verified runtime files from one GitHub commit. Run this file to build the manifest."""
from pathlib import Path
import json, hashlib, re, tempfile, shutil, os
from urllib.request import Request,urlopen
from urllib.error import HTTPError

VERSION='4.4.0'
REPO='Maidehnless/Twitch-Category-Analyzer'
URL='https://github.com/'+REPO
ROOT=Path(__file__).resolve().parent
FILES=('analytics.py','compare.py','storage.py','twitch.py','placement.py','updater.py')
MANIFEST='update.json'

def digest(data):
    return hashlib.sha256(data.replace(b'\r\n',b'\n')).hexdigest()

def version(s):
    if not re.fullmatch(r'\d+\.\d+\.\d+',s):raise ValueError('Invalid version')
    return tuple(map(int,s.split('.')))

def build(folder=ROOT):
    version(VERSION)
    result=dict(version=VERSION,files={f:digest((folder/f).read_bytes()) for f in FILES})
    (folder/MANIFEST).write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')

def fetch(url):
    req=Request(url,headers={'User-Agent':'Twitch-Category-Analyzer/'+VERSION})
    with urlopen(req,timeout=8) as r:
        data=r.read(2000001)
    if len(data)>2000000:raise ValueError('File too large')
    return data

def check(folder=ROOT,get=fetch):
    ref=json.loads(get('https://api.github.com/repos/'+REPO+'/commits/main'))['sha']
    if not re.fullmatch('[a-f0-9]{40}',ref):raise ValueError('Invalid commit')
    base=f'https://raw.githubusercontent.com/{REPO}/{ref}/'
    try:blob=get(base+MANIFEST)
    except HTTPError as e:
        if e.code==404:return 'No published update: '+VERSION
        raise
    target=json.loads(blob)
    ver=target['version']
    if version(ver)<=version(VERSION):return 'Up To Date: '+VERSION
    if set(target['files'])!=set(FILES):raise ValueError('Incompatible file list')
    local=json.loads((folder/MANIFEST).read_bytes())
    def clean():
        return all(not (folder/f).is_symlink() and digest((folder/f).read_bytes())==local['files'][f] for f in FILES)
    if not clean():return 'Local changes • update skipped: '+VERSION
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        stage=Path(temp)
        for name in FILES:
            data=get(base+name)
            if digest(data)!=target['files'][name]:raise ValueError('Checksum mismatch')
            compile(data,name,'exec')
            if name=='updater.py' and not re.search(r"""(?m)^VERSION\s*=\s*['"]"""+re.escape(ver)+r"""['"]\s*$""",data.decode()):
                raise ValueError('Version mismatch')
            (stage/name).write_bytes(data)
        (stage/MANIFEST).write_bytes(blob)
        if not clean():return 'Local changes • update skipped: '+VERSION
        backup=Path(tempfile.mkdtemp(dir=folder,prefix='.backup-'+VERSION+'-'))
        for name in (*FILES,MANIFEST):shutil.copy2(folder/name,backup/name)
        changed=[]
        try:
            for name in (*FILES,MANIFEST):
                os.replace(stage/name,folder/name)
                changed.append(name)
        except Exception:
            for name in reversed(changed):shutil.copy2(backup/name,folder/name)
            raise
    return 'Restart to use '+ver

def status():
    try:return check()
    except Exception:return 'Update check failed: '+VERSION

if __name__=='__main__':build()
