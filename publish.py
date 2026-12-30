"""Publish only LDSign into a stopped test instance, preserving other world entries."""
from pathlib import Path
import json, shutil, tempfile, zipfile, time
from freeze import ROOT, append, requests
from pack import build
import city_shell
CITY_RELEASE=106

def install(server,world,archive):
    server=Path(server).resolve()
    backup=server.parent/('rollback-'+server.name+'-'+str(time.time_ns()))
    backup.mkdir()
    plans=[]
    with zipfile.ZipFile(archive) as z:
        if z.testzip():raise ValueError('invalid zip')
        for kind,key in [('behavior','BP'),('resource','RP')]:
            target=server/(kind+'_packs')/'LDSignDDUI'
            cfg=server/'worlds'/world/('world_'+kind+'_packs.json')
            entries=json.loads(cfg.read_bytes())
            h=json.loads(z.read(key+'/manifest.json'))['header']
            assert json.loads((target/'manifest.json').read_bytes())['header']['uuid']==h['uuid']
            e,=[x for x in entries if x['pack_id']==h['uuid']]
            if e['version']>h['version']:raise ValueError('downgrade blocked')
            e['version']=h['version']
            shutil.copy2(cfg,backup/cfg.name)
            stage=backup/('stage'+key)
            for n in z.namelist():
                if n.startswith(key+'/'):
                    f=stage/n[3:]
                    f.parent.mkdir(parents=True,exist_ok=True)
                    f.write_bytes(z.read(n))
            plans.append((key,target,cfg,stage,entries))
    done=[]
    try:
        for key,target,cfg,stage,entries in plans:
            target.rename(backup/key)
            done.append((key,target,cfg))
            shutil.copytree(stage,target)
            assert all((target/f.relative_to(stage)).read_bytes()==f.read_bytes() for f in stage.rglob('*') if f.is_file())
            cfg.write_text(json.dumps(entries,indent=2),encoding='utf8')
    except Exception:
        for key,target,cfg in reversed(done):
            if target.exists():target.rename(backup/('failed'+key))
            (backup/key).rename(target)
            shutil.copy2(backup/cfg.name,cfg)
        raise
    print('LDSign',h['version'],backup,flush=True)

def before_start(server,world):
    city_shell.validate(server,world)
    print('[LDSign] checking roads, bus stops, guides and fascia before startup',flush=True)
    log=server/'city.log'
    rows=[]
    if log.exists():
        with log.open(encoding='utf8',errors='replace') as f:
            rows=list(requests(f))
    added=append(rows)
    cfg=server/'behavior_packs/LDSignDDUI/manifest.json'
    from bus import compile_bus,version
    import gb_pack
    scripts=server/'behavior_packs/LDSignDDUI/scripts'
    live=json.loads((scripts/'index.js').read_text('utf8').split('=',1)[1])
    if json.loads((ROOT/'order.json').read_bytes())[:len(live)]!=live:raise ValueError('road slot conflict')
    from bus import load
    old=json.loads((scripts/'bus_index.js').read_text('utf8').split('=',1)[1])['slots']
    if load()['slots'][:len(old)]!=old:raise ValueError('bus slot conflict')
    gb_pack.check_index(scripts/'gb_data.js')
    from bus_refs import GuideScan
    guides=GuideScan()
    compile_bus(server,log,world,guides)
    gb_pack.reconcile(guides,log)
    import fascia
    live=scripts/'fascia_index.js'
    state=fascia.compile_names(log,guides.fascia,live)
    previous=json.loads(live.read_bytes().split(b'=',1)[1])
    del guides  # Release scanned anchors and preview rows before building packs.
    current=json.loads(cfg.read_bytes())['header']['version']
    delta=state['revision']-previous['revision']
    if not added and delta>0 and current==[1,22,version()[2]-delta] and previous.get('format')==2:
        publish_names(server,world,previous)
    elif added or current<version():
        build()
        install(server,world,ROOT/'dist/LDSign-Glyphs.mcaddon')
    city_shell.validate(server,world,strict=True)
    print('[LDSign] ready',version(),flush=True)

def before_fascia(server,world):
    city_shell.validate(server,world)
    """Fast path for CityTest restarts that intentionally skip other LDSign queues."""
    import sys,fascia
    from bus import version
    from bus_refs import GuideScan
    scan=GuideScan()
    log=server/'city.log'
    dbdir=server/'worlds'/world/'db'
    if (dbdir/'CURRENT').exists():
        try:
            lib=server.parent.parent/'EastGarden/lib'
            if lib.is_dir() and str(lib) not in sys.path:sys.path.append(str(lib))
            import leveldb
            db=leveldb.LevelDB(str(dbdir.resolve()),create_if_missing=False)
            try:
                try:payload=db.get(b'DynamicProperties')
                except KeyError:payload=b''
                scan.observe(b'DynamicProperties',payload,None)
                if payload:log=None
            finally:db.close(compact=False)
        except (ImportError,OSError,RuntimeError) as exc:
            print('[LDSign] using fascia log fallback',exc,flush=True)
    bp=server/'behavior_packs/LDSignDDUI'
    rp=server/'resource_packs/LDSignDDUI'
    live=bp/'scripts/fascia_index.js'
    state=fascia.compile_names(log,scan.fascia,live)
    if (live.exists() and json.loads(live.read_text('utf8').split('=',1)[1])==state
            and json.loads((bp/'manifest.json').read_bytes())['header']['version']==version()):return
    # Only update the fascia in this path. Preserve PBR, other queues and all existing slots.
    files={}
    for key,folder in [('BP',bp),('RP',rp)]:
        files.update({key+'/'+p.relative_to(folder).as_posix():p.read_bytes() for p in folder.rglob('*') if p.is_file()})
    atlas=json.loads(files['RP/textures/terrain_texture.json'])
    files['BP/scripts/main.js']=files['BP/scripts/main.js'].replace(b'import "./fascia.js"\n',b'')
    # The old version baked a full 128 x 256 atlas for each position.
    import re
    for name in list(atlas['texture_data']):
        if re.fullmatch(r'ldfas[0-9]+',name):
            files.pop('RP/textures/blocks/'+name+'.png',None)
            del atlas['texture_data'][name]
    fascia.inject(files,atlas['texture_data'])
    files['RP/textures/terrain_texture.json']=json.dumps(atlas,indent=1).encode()
    for key in ['BP','RP']:
        fn=key+'/manifest.json'
        m=json.loads(files[fn])
        if m['header']['version']>=version():raise ValueError('LDSign version conflict')
        m['header']['version']=version()
        if key=='BP':
            dep,=[x for x in m['dependencies'] if x.get('uuid')=='cbb6be12-6b37-4448-9522-662cd94aa301']
            dep['version']=version()
        files[fn]=json.dumps(m,ensure_ascii=False,indent=2).encode()
    archive=ROOT/'dist/LDSign-Fascia.mcaddon'
    city_shell.finish(files,fast=True)
    city_shell.output(files,archive)
    install(server,world,archive)


def publish_names(server,world,previous):
    # Reuse every installed resource except newly referenced letter tiles.
    import fascia,fascia_power,fascia_surface
    from bus import version
    files={}
    for side,kind in [('BP','behavior'),('RP','resource')]:
        folder=server/(kind+'_packs')/'LDSignDDUI'
        for path in folder.rglob('*'):
            if path.is_file():files[side+'/'+path.relative_to(folder).as_posix()]=path.read_bytes()
    atlas_path='RP/'+fascia_surface.ATLAS
    atlas=json.loads(files[atlas_path])
    textures=atlas['texture_data']
    old=set(textures)
    patch={}
    fascia.inject(patch,textures,previous)
    for name,data in patch.items():
        if name.startswith('BP/blocks/'):
            doc=json.loads(data)
            fascia_power._lit(doc['minecraft:block'])
            data=fascia_surface.encode(doc)
        files[name]=data
    new=set(textures)-old
    if new:
        rp={k[3:]:v for k,v in patch.items() if k.startswith('RP/')}
        rp[fascia_surface.ATLAS]=fascia_surface.encode(atlas)
        fascia_surface.apply(None,rp,only=new)
        files.update({'RP/'+k:v for k,v in rp.items()})
    v=version()
    for side in ('BP','RP'):
        name=side+'/manifest.json'
        doc=json.loads(files[name])
        head=doc['header']
        head['name']=head['name'].rsplit(' ',1)[0]+' '+'.'.join(map(str,v))
        head['version']=v
        for module in doc['modules']:module['version']=v
        if side=='BP':doc['dependencies'][0]['version']=v
        files[name]=fascia_surface.encode(doc)
    print('[LDSign] names only, new texture tiles',len(new),flush=True)
    archive=ROOT/'dist/LDSign-Fascia.mcaddon'
    city_shell.output(files,archive)
    install(server,world,archive)
