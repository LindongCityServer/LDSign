"""Publish only LDSign into a stopped test instance, preserving other world entries."""
from pathlib import Path
import json, shutil, tempfile, zipfile, time
from freeze import ROOT, append, requests
from pack import build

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
    del guides  # Release scanned anchors and preview rows before building packs.
    if added or json.loads(cfg.read_bytes())['header']['version']<version():
        build()
        install(server,world,ROOT/'dist/LDSign-Glyphs.mcaddon')
