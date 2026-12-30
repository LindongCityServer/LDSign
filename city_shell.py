"""Offline runtimeFare postprocessor for both LDSign publishing paths."""
import hashlib, io, json, os, runpy, zipfile
from pathlib import Path
import legacy_glyphs, sign_metal
from bus import version, ROOT

BRAND = {'design.py':'5e04cae7a17ad5a00c309bbe7691e35f3aca1bc3a29475dcc467e6568cb5aee2',
         'identity.svg':'504d2699ab5499d8b5fd0812ea2d1b189a376ca94b94622e734a7cee7aadd7d8'}
LIVE = 'a00d432d824186ddcaa2dc13b1defa2a2c6c4040786da10989ec4471d0382130'


def check_layout():
    import gb_pack
    data=gb_pack.load()
    if any(row[0]=='AJ2' for row,key in data) and not (ROOT/'city_aj2_v4.marker').is_file():
        raise ValueError('Check existing AJ2 slots before rebuilding')


def finish(files, fast=False):
    v = version()
    if v < [1,22,119]:
        raise ValueError('Restore CityTest histories')
    if fast:
        if hashlib.sha256(files[legacy_glyphs.MODEL]).hexdigest()!=LIVE or b'ldsy:guide_place' not in files['BP/scripts/gb.js']:
            raise ValueError('Full CityTest 1.22.119 installation required')
    else:
        legacy_glyphs.apply(files)
    sign_metal.apply(files)
    import fascia_bundle
    fascia_bundle.apply(files)
    brand=Path(os.environ.get('LDSIGN_BRAND',ROOT.parents[1]/'_artifacts/ld-blocks-1229/results/ICON-04'))
    art=None
    for key,digest in (BRAND.items() if brand.exists() else ()):
        if hashlib.sha256((brand/key).read_bytes()).hexdigest()!=digest:
            raise ValueError('Unexpected brand source '+key)
    if brand.exists():art=runpy.run_path(str(brand/'design.py'))
    label='.'.join(map(str,v))
    for side in ['BP','RP']:
        mn=side+'/manifest.json'
        m=json.loads(files[mn])
        if m['header']['version']!=v:
            raise ValueError('Version conflict')
        m['header']['name']=f'临东 · 道路标牌 {side} LDSign DDUI {label}'
        for module in m['modules']:
            module['version']=v
        files[mn]=(json.dumps(m,ensure_ascii=False,indent=2)+'\n').encode()
        if art is None:
            files[side+'/pack_icon.png']=(ROOT/'fascia'/(side+'.png')).read_bytes()
            continue
        key='sign.'+side.lower()
        buf=io.BytesIO()
        art['index_art'](art['icon'](key,*art['TITLES'][key],label),side=='BP').save(buf,format='PNG',optimize=True)
        files[side+'/pack_icon.png']=buf.getvalue()


def output(files, path):
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:
        for k,b in sorted(files.items()):
            if k.endswith('.json'):
                json.loads(b)
            info=zipfile.ZipInfo(k,(2026,12,29,0,0,0))
            info.create_system=0
            z.writestr(info,b,compress_type=zipfile.ZIP_DEFLATED,compresslevel=7)
    with zipfile.ZipFile(buf) as z:
        if z.testzip() or len(z.namelist())!=len(files):
            raise ValueError('Archive check failed')
    tmp=path.with_suffix('.pending')
    tmp.write_bytes(buf.getvalue())
    tmp.replace(path)


def validate(server,world,strict=False):
    """Reject wrong shells, divergent slots and broken paired world references before refreshing."""
    import gb_pack, fascia, bus
    bp=server/'behavior_packs/LDSignDDUI'
    rp=server/'resource_packs/LDSignDDUI'
    def read(p):return json.loads(p.read_bytes())
    def index(k):return json.loads((bp/'scripts'/(k+'.js')).read_bytes().split(b'=',1)[1])
    def require(ok,msg):
        if not ok:raise ValueError('LDSign: '+msg)
    manifests=[read(p/'manifest.json') for p in (bp,rp)]
    current=manifests[0]['header']['version']
    require([1,22,119]<=current<=version() and (not strict or current==version()),'cache and installed version')
    for m,kind,end in zip(manifests,['behavior','resource'],['0','1']):
        head=m['header']
        require(head['uuid']=='cbb6be12-6b37-4448-9522-662cd94aa30'+end and head['version']==current,'manifest UUID or version')
        refs=read(server/'worlds'/world/('world_'+kind+'_packs.json'))
        require([a['version'] for a in refs if a['pack_id']==head['uuid']]==[current],'world stack')
    require(manifests[0]['dependencies'][0]==dict(uuid=manifests[1]['header']['uuid'],version=current),'resource dependency')
    require('pbr' in manifests[1]['capabilities'],'PBR')
    require(hashlib.sha256((rp/'models/blocks/live.geo.json').read_bytes()).hexdigest()==LIVE,'live model')
    require('ldsy:guide_place' in read(bp/'blocks/gb0.json')['minecraft:block']['components'],'guide permission')
    for name in ('gb','bus','fascia','compose','gb_layout'):
        installed=(bp/'scripts'/(name+'.js')).read_bytes()
        # Allow only the known previous editor during the one-time UI upgrade.
        previous=(not strict and name=='fascia' and current<version() and
                  hashlib.sha256(installed).hexdigest()=='6df1c7e0c2e791974e247bcc4ab78f241e8f62c4d135310cde40c7729b620a1a')
        require(previous or installed==(ROOT/(name+'.js')).read_bytes(),'script '+name)
    require((bp/'scripts/main.js').read_bytes()==(ROOT/'main.js').read_bytes()+b'\nimport "./bus.js"\nimport "./gb.js"\nimport "./fascia.js"\n','main')
    for name in ('head','gback','pole','ldbus_frame'):
        require((rp/'textures/blocks'/('ldsy_'+name+'_mer.png')).is_file(),'MER '+name)
    check_layout()
    gb_pack.check_index(bp/'scripts/gb_data.js')
    guides=(bp/'scripts/gb_data.js').read_bytes()
    require(json.loads(guides.split(b'menu=')[1].split(b',grids=')[0])['AJ2'][2]=='4×2','AJ2')
    roads=index('index')
    require(read(ROOT/'order.json')[:len(roads)]==roads,'roads')
    saved=index('bus_index')
    state=bus.load()
    require(state['slots'][:len(saved['slots'])]==saved['slots'],'bus slots')
    fascia.check(fascia.load(),bp/'scripts/fascia_index.js')
    if strict:
        require(len(roads)==len(read(ROOT/'order.json')),'road count')
        require(index('fascia_index')==fascia.load(),'fascia state')
        for key in ('owners','panels','slots','active','legacy','heads','points','repairs'):
            require(saved[key]==state[key],'bus '+key)
        require(saved['routes']=={k:v[:2] for k,v in state['routes'].items()},'routes')
        rows=gb_pack.load()
        ids=set(gb_pack.current(rows)[0])
        require(json.loads(guides.split(b',rows=')[1])==[row for i,(row,_) in enumerate(rows) if i in ids],'guide rows')
