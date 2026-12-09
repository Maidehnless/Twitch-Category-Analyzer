import os, json, ctypes as c, tempfile
from pathlib import Path
from ctypes import wintypes as w

home=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'TwitchCompare'
settings=home/'preferences.json'
vault=home/'credentials.dat'

def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(data)
    try: os.replace(f.name,path)
    finally: Path(f.name).unlink(missing_ok=True)

class Blob(c.Structure):
    _fields_=[('size',w.DWORD),('data',c.c_void_p)]

def protect(value,decode=False):
    if os.name!='nt': raise OSError('Windows encryption unavailable')
    dll=c.WinDLL('crypt32',use_last_error=True)
    func=dll.CryptUnprotectData if decode else dll.CryptProtectData
    ptr=c.POINTER(Blob)
    func.argtypes=[ptr,c.c_void_p,ptr,c.c_void_p,c.c_void_p,w.DWORD,ptr]
    func.restype=w.BOOL
    buf=c.create_string_buffer(value)
    src=Blob(len(value),c.cast(buf,c.c_void_p))
    dst=Blob()
    if not func(c.byref(src),None,None,None,None,1,c.byref(dst)):
        raise c.WinError(c.get_last_error())
    try: return c.string_at(dst.data,dst.size)
    finally:
        free=c.WinDLL('kernel32').LocalFree
        free.argtypes=[c.c_void_p]
        free.restype=c.c_void_p
        free(dst.data)

def save_login(pair):
    if pair: write(vault,protect(json.dumps(pair).encode()))
    else: vault.unlink(missing_ok=True)

def load_login():
    return json.loads(protect(vault.read_bytes(),True)) if vault.exists() else ('','')
