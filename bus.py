"""Compile the last local LDPublicData snapshot and append-only sign requests."""
import json, re, os, hashlib
from pathlib import Path
from urllib.parse import unquote
from collections import Counter
ROOT=Path(__file__).resolve().parent
CACHE=ROOT/'dist/bus'
def encode(x):
    return json.dumps(x,ensure_ascii=False,separators=(',',':')).encode()
def write(p,b):
    if p.exists() and p.read_bytes()==b:return
    t=p.with_suffix('.pending')
    t.write_bytes(b)
    t.replace(p)
def norm(s):
    return re.sub('(地铁站|公交站|站)$','',s.strip()) or s.strip()
def catalog(rows):
    rows=[r for r in rows if not re.fullmatch(r'\d+号线',r['name']) and len(r['stations'])>=2]
    counts=Counter(r['name'] for r in rows)
    result={}
    for r in rows:
        name=r['name']
        seq=r['stations']
        if not all(isinstance(x,str) and x.strip() for x in seq):raise ValueError(name)
        for rev in range(1 if counts[name]>1 else 2):
            stops=seq[::-1] if rev else seq
            key=encode([name,stops[0],stops[-1]]).hex()
            if key in result and result[key][1]!=stops:
                key+='-'+hashlib.sha256(encode(stops)).hexdigest()[:10]
            # Times follow the two termini. Keep line-wide hours separate.
            times=list((r.get('times') or [])[:2])
            if rev:times=(times+['']*(2-len(times)))[::-1]
            span=r.get('firstLastBus') or {}
            first,last=span.get('first',''),span.get('last','')
            hours=f'{first}-{last}' if first and last else ('首班 '+first if first else '末班 '+last if last else '')
            result[key]=[name,stops,times,hours,str(r['fare']) if r.get('fare') is not None else '']
    return {hashlib.sha256(k.encode()).hexdigest()[:16]:v for k,v in sorted(result.items())}
def load():
    p=CACHE/'index.json'
    return json.loads(p.read_bytes()) if p.exists() else dict(routes={},slots=[['',[]]],hashes=[],revision=0)
def save_indexed(im,target,transparent=True):
    used=sorted(i for count,i in im.getcolors())
    palette=im.getpalette()
    lut=[0]*256
    for i,old in enumerate(used):lut[old]=i
    out=im.point(lut)
    out.putpalette(bytes(v for i in used for v in palette[3*i:3*i+3]))
    bits=next(b for b in (1,2,4,8) if len(used)<=2**b)
    alpha={'transparency':0} if transparent and 0 in used else {}
    out.save(target,format='PNG',compress_level=9,optimize=True,bits=bits,**alpha)

def layer_owners(slots,legacy,start):
    # Stable across route refreshes and removal of the first pole using a pair.
    seen={}
    owners=[]
    for j,row in enumerate(slots):
        items=row[1]
        city=row[2:]==['intercity']
        ids=[]
        for layer in (1,2,3):
            if j<legacy:owner=j
            elif not city and len(items)<=3-layer:owner=0
            elif j<start:owner=j
            else:
                pair=items if city else items[3-layer::3]
                owner=seen.setdefault((layer,city,row[0],encode(pair)),j)
            ids.append(owner)
        owners.append(ids)
    return owners

def layout(slots,tiles,active,previous,registered=None,prior=None):
    # Pack only registered layer pairs. A live pair keeps its existing address
    # across incremental builds, even when the original donor disappears.
    live=set(active)
    used=sorted(live if registered is None else registered)
    retained=set(prior.get('registered',())) if prior and not prior.get('compact') else set(used)
    raw=layer_owners(slots,1,1)
    owners=[[-j]*3 for j in range(len(slots))]
    panels=[[0]*3 for _ in slots]
    for i in range(3):
        for city in (False,True):
            groups={}
            for j in used:
                if (slots[j][2:]==['intercity'])!=city:continue
                owner=raw[j][i]
                if owner:groups.setdefault(owner,[]).append(j)
                else:owners[j][i]=0
            pools={}
            pending=[]
            for pair,members in groups.items():
                addr=None
                if prior and 'panels' in prior:
                    for j in members:
                        if j in retained and j<len(prior['owners']) and prior['owners'][j][i]>0:
                            addr=prior['owners'][j][i],prior['panels'][j][i]
                            break
                if addr:
                    leader,pos=addr
                    pools.setdefault(leader,{})[pos]=members
                else:pending.append((pair,members))
            free=[(leader,k) for leader,pool in pools.items() for k in range(8) if k not in pool]
            free.reverse()
            for pair,members in pending:
                if not free:
                    # A former leader may reappear after its old pool was
                    # filled by other pairs. Use an unclaimed layer ID.
                    leader=pair if pair not in pools else next(k for k in groups if k not in pools)
                    pools[leader]={}
                    free=[(leader,k) for k in reversed(range(8))]
                leader,pos=free.pop()
                pools[leader][pos]=members
            for leader,pool in pools.items():
                for pos,members in pool.items():
                    for j in members:
                        owners[j][i]=leader
                        panels[j][i]=pos
    heads=[]
    shared={}
    assigned={}
    for j,row in enumerate(slots):
        city=row[2:]==['intercity']
        # Keep the first ID when its original donor disappears. Split a
        # previously shared head if a route refresh changes its appearance.
        old=previous[j] if j<len(previous) else None
        if j not in live or not j:
            heads.append(j if old is None else old)
            continue
        key=(city,*tiles[str(j)][6 if city else 24:])
        if old is None:head=shared.setdefault(key,j)
        else:
            head=old if assigned.setdefault(old,key)==key else j
            shared.setdefault(key,head)
        assigned[head]=key
        heads.append(head)
    if len({(*o,*p) for o,p in zip(owners,panels)})!=len(slots):
        raise ValueError('ambiguous bus panel identity')
    return owners,panels,heads

def compile_bus(server,log,world=None,guides=None):
    CACHE.mkdir(parents=True,exist_ok=True)
    state=load()
    routes=state['routes']
    # Preserve the original base on 1.15 installations with a single fully
    # populated pole. All three layer IDs are unchanged in this layout.
    legacy=state.get('legacy',1)
    if 'panels' not in state and state.get('registered')==[0,1] and len(state['slots'])==2 and len(state['slots'][1][1])>=3:
        legacy=2
    previous=routes
    src=Path(server)/'mods/LDPublicData/lines.json'
    if src.exists():
        stale=src.with_suffix('.json.stale')
        cfg=src.with_name('settings.json')
        if (stale.exists() and stale.read_text().strip()=='denied') or (cfg.exists() and not json.loads(cfg.read_bytes()).get('enabled',True)):
            raise ValueError('LDPublicData disabled or denied')
        routes=catalog(json.loads(src.read_bytes())['data'])
        if not routes:raise ValueError('Empty bus catalog')
    slots=state['slots']
    from bus_refs import scan
    replaced=[]
    locations={}
    refs,pending=scan(Path(server),world,replaced,locations,*([guides] if guides is not None else [])) if world else (None,[])
    if refs is not None:
        refs.update(i for i,row in enumerate(slots) if row in pending)
        if max(refs)>=len(slots):raise ValueError('missing bus slot history')
    # A saved request may outlive the console log (rotation, truncation, filtered warnings).
    def requests():
        yield from pending
        if log.exists():
            with log.open(encoding='utf8',errors='replace') as f:
                for line in f:
                    m=re.search(r'LDSIGN_BUS (%5B[^\s\x1b]+)',line)
                    if m:
                        # Console wrappers can append ANSI codes or a closing tag without a space.
                        try:yield json.JSONDecoder().raw_decode(unquote(m[1]))[0]
                        except ValueError:continue

    before=len(slots)
    markers=src.with_name('places.json')
    points=[]
    if markers.exists() and not markers.with_suffix('.json.stale').exists():
        try:
            names={norm(stop):stop for line in routes.values() for stop in line[1]}
            for m in json.loads(markers.read_bytes())['data']:
                if m.get('category')!='bus-stop' or m.get('approx'):continue
                xy=m.get('point')
                if not isinstance(xy,list) or len(xy)!=2 or not all(type(z) in (float,int) and abs(z)<30000000 for z in xy):continue
                name=next((names[norm(t)] for t in [m['dest'],*(m.get('aliases') or [])] if isinstance(t,str) and norm(t) in names),None)
                if name:points.append([*xy,name])
        except (KeyError,ValueError,TypeError,AttributeError):
            points=[]
            print('[LDSign] invalid places cache')
    points=sorted(set(map(tuple,points)))
    points=list(map(list,points))
    for row in requests():
        try:
            if not isinstance(row,list) or len(row) not in (2,3):continue
            name,ids=row[:2]
            if len(row)==3 and (row[2]!='intercity' or len(ids)>2):continue
            if not isinstance(name,str) or not isinstance(ids,list) or not 1<=len(ids)<=6:continue
            if len({k for k,i,start in ids})!=len(ids):continue
            def valid(db):
                return all(k in db and type(i)==int and 0<=i<len(db[k][1]) and type(start)==bool
                           and norm(db[k][1][i])==norm(name) for k,i,start in ids) and any(
                           name in db[k][1] for k,i,start in ids)
            if not (valid(routes) or valid(previous)):continue
        except (ValueError,KeyError,IndexError,TypeError):continue
        if row not in slots:slots.append(row)
        if refs is not None:refs.add(slots.index(row))
    if refs is not None:
        for slot,row in replaced:
            if row not in slots:refs.add(slot)
            else:refs.add(slots.index(row))
    from bus_render import Renderer,font_path,fare_width,card_fonts
    digest=hashlib.sha256(b'regions-b-v1')
    for p in [ROOT/'bus_render.py',ROOT/'bus/buspai_01.png',ROOT/'glyphs.json',font_path(),*card_fonts()]:
        digest.update(p.read_bytes())
    hashes=[]
    dual=[]
    active=sorted(refs) if refs is not None else list(range(len(slots)))
    tiles={}
    keep=set()
    available={p.stem for p in CACHE.glob("*.png") if p.is_file()}
    def store(im):
        key=hashlib.sha256(encode(im.size)+bytes(im.getpalette())+im.tobytes()).hexdigest()[:24]
        path=CACHE/(key+'.png')
        if not path.exists():
            tmp=path.with_suffix('.tmp')
            save_indexed(im,tmp)
            tmp.replace(path)
        return key
    renderer=Renderer(store,fare_width(routes))
    digest.update(encode(renderer.fare_width))
    live=set(active)
    for j,slot in enumerate(slots):
        name,ids=slot[:2]
        city=slot[2:]==['intercity']
        if j not in live:
            hashes.append(None)
            dual.append(False)
            continue
        cards=[]
        for key,i,start in ids:
            cards.append(None)
            if key not in routes:continue
            line,seq,times,*details=routes[key]
            matches=[n for n,x in enumerate(seq) if norm(x)==norm(name)]
            if matches:
                at=i if i in matches else min(matches,key=lambda n:abs(n-i))
                cards[-1]=[line,seq,at,at==0,times,*details]
        dual.append(not city and len({c[2] in (0,len(c[1])-1) for c in cards if c})==2)
        h=hashlib.sha256(digest.digest()+encode([name,cards,city])).hexdigest()
        hashes.append(h)
        keys=state.get('tiles',{}).get(str(j),[])
        if state['hashes'][j:j+1]!=[h] or not keys or not available.issuperset(keys):
            keys=renderer.panels(name,cards,city)
        tiles[str(j)]=keys
        keep.update(keys)
    renderer.close()
    registered=sorted(set(active)|{slot for slot,row in replaced})
    owners,panels,heads=layout(slots,tiles,active,state.get('heads',[]),registered,state)
    repairs=sorted([*base,j,old] for base,(j,old) in locations.items() if j in live and heads[j]!=old)
    revision=state['revision']+int(not state.get('compact') or owners!=state.get('owners') or panels!=state.get('panels') or heads!=state.get('heads') or repairs!=state.get('repairs') or points!=state.get('points',[]) or registered!=state.get('registered') or routes!=state['routes'] or hashes!=state['hashes'] or tiles!=state.get('tiles'))
    write(CACHE/'index.json',encode(dict(compact=True,pool_start=1,owners=owners,panels=panels,heads=heads,repairs=repairs,legacy=legacy,points=points,routes=routes,slots=slots,dual=dual,active=active,registered=registered,tiles=tiles,hashes=hashes,revision=revision)))
    for path in CACHE.glob('*.png'):
        if re.fullmatch(r'(?:[0-9]+|[0-9a-f]{24})',path.stem) and path.stem not in keep:
            path.unlink()
    print('[LDSign] bus added',len(slots)-before,'active',len(active)-1,'pending',len(pending),'tiles',len(keep),flush=True)
    return revision
def version():
    from gb_pack import revision as guides
    return [1,22,11+guides()+len(json.loads((ROOT/'order.json').read_bytes()))-160+load()['revision']]
