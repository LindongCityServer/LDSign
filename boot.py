import json,os,sys,zipfile,re
from pathlib import Path
home=Path(__file__).resolve().parent
root=home.parent
# Load the BDS runtime before importing native LevelDB/Pillow on older Windows hosts.
runtime=root/'msvcp140.dll'
if os.name=='nt' and runtime.is_file():
    import ctypes
    _bds_msvcp=ctypes.WinDLL(str(runtime))
base=home/'compiler'
if sys.argv[1:]==['--smoke']:
    root=home/'smoke'
    base=root/'compiler'
elif sys.argv[1:]:
    raise ValueError('unexpected argument')
sys.path[:0]=[str(base),str(home/'engine')]
os.environ['LDSIGN_CN']=str(home/'engine/cn.ttf')
from freeze import append,requests,ORDER
from pack import build

def write(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists() and p.read_bytes()==data:return
    t=p.with_name(p.name+'.pending')
    t.write_bytes(data)
    t.replace(p)

world=root/'worlds/Lindong'
packs=[]
for kind,key,uid in [('behavior','BP','cbb6be12-6b37-4448-9522-662cd94aa300'),('resource','RP','cbb6be12-6b37-4448-9522-662cd94aa301')]:
    folder=world/(kind+'_packs')/'LDSignDDUI'
    cfg=world/('world_'+kind+'_packs.json')
    entries=json.loads(cfg.read_bytes())
    entry,=[e for e in entries if e['pack_id']==uid]
    h=json.loads((folder/'manifest.json').read_bytes())['header']
    if h['uuid']!=uid:raise ValueError('wrong manifest')
    packs.append((key,folder,cfg,entries,entry,h))
old=json.loads(ORDER.read_bytes())
live=json.loads((packs[0][1]/'scripts/index.js').read_text('utf8').split('=',1)[1])
if old[:len(live)]!=live:raise ValueError('index conflict')
log=root/'logs/console-latest.log'
added=0
if log.exists():
    with log.open(encoding='utf8',errors='replace') as lines:
        added=append(requests(line for line in lines if 'LDSIGN_QUEUE ' in line))
rows=json.loads(ORDER.read_bytes())
from bus import compile_bus,version as bus_version
from bus import load
installed=packs[0][1]/'scripts/bus_index.js'
if installed.exists():
    saved=json.loads(installed.read_text('utf8').split('=',1)[1])['slots']
    if load()['slots'][:len(saved)]!=saved:raise ValueError('bus slot conflict: restore compiler/dist/bus')
from bus_refs import GuideScan
guides=GuideScan()
compile_bus(root,log,'Lindong',guides)
import gb_pack
installed_gb=packs[0][1]/'scripts/gb_data.js'
gb_pack.check_index(installed_gb)
gb_pack.reconcile(guides,log)
import fascia
fascia.compile_names(log,guides.fascia,packs[0][1]/'scripts/fascia_index.js')
del guides  # Release scanned anchors and preview rows before building packs.
version=bus_version()
if any(max(e['version'],h['version'])>version for *_,e,h in packs):raise ValueError('downgrade')
if added or live!=rows or any(e['version']!=version or h['version']!=version for *_,e,h in packs):
    build()
    with zipfile.ZipFile(base/'dist/LDSign-Glyphs.mcaddon') as z:
        for key,folder,cfg,entries,entry,h in packs:
            nh=json.loads(z.read(key+'/manifest.json'))['header']
            if nh['uuid']!=entry['pack_id'] or nh['version']!=version:raise ValueError('version')
        for key,folder,cfg,entries,entry,h in packs:
            names=set(z.namelist())
            for name in z.namelist():
                if name.startswith(key+'/') and name!=key+'/manifest.json':
                    write(folder/name[3:],z.read(name))
            for pat in (['textures/blocks/ldbus_*.png','textures/blocks/lsb*.png','textures/blocks/gb*.png','textures/guide/*.png','models/blocks/gb.geo.json'] if key=='RP' else ['blocks/bus*_*.json','blocks/gb*.json']):
                for f in folder.glob(pat):
                    if pat.endswith('/lsb*.png') and not re.fullmatch(r'lsb[0-9a-f]+',f.stem):continue
                    if key+'/'+f.relative_to(folder).as_posix() not in names:f.unlink()
            write(folder/'manifest.json',z.read(key+'/manifest.json'))
            entry['version']=version
            write(cfg,json.dumps(entries,ensure_ascii=False,separators=(',',':')).encode())
print('[LDSign] added',added,'total',len(rows),'version',version)

