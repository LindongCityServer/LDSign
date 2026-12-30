"""GB road signs. Never renumber a published address."""
import json,re,hashlib,io
from urllib.parse import unquote
from pathlib import Path
from bus import encode,write
from gb_render import browser,MENU,GRIDS,PALETTE,validate
from PIL import Image
ROOT=Path(__file__).resolve().parent
CACHE=ROOT/'dist/gb'
INDEX=CACHE/'index.json'
def load():
    return json.loads(INDEX.read_bytes()) if INDEX.exists() else []
def entries(rows):
    return [r[0] for r in rows]
def requests(log):
    if not log.exists():return
    for line in log.open(encoding='utf8',errors='replace'):
        m=re.search(r'LDSIGN_GB (%5B[^\s\x1b]+)',line)
        if m:
            try:yield validate(json.JSONDecoder().raw_decode(unquote(m[1]))[0])
            except (ValueError,IndexError,TypeError,KeyError):print('[LDSign] invalid GB log entry')
def grid(row):
    if len(row)!=8:return GRIDS[MENU[row[0]][2]]
    size=row[7]['size']
    if size!='5×2':return GRIDS[size]
    return ([5,2],[dict(anchor=[x,y],origin16=[-8,0],size16=[16,16],
                        uv64=[64*x,64*(1-y),64,64]) for y in range(2) for x in range(5)])

def offsets(rows):
    base=1
    for idx,(row,_) in enumerate(rows):
        end=base+len(grid(row)[1])
        yield idx,base,end
        base=end

def current(rows):
    state=CACHE/'active.json'
    if not state.exists():return list(range(len(rows))),len(rows)
    a=json.loads(state.read_bytes())
    if a['count']>len(rows):raise ValueError('restore complete guide index')
    return sorted(set(a['active'])|set(range(a['count'],len(rows)))),a['revision']+len(rows)-a['count']

def revision():return current(load())[1]

def check_index(script):
    if not script.exists():return
    head,data=script.read_text('utf8').split(',rows=',1)
    saved=json.loads(data)
    history=load()
    if ',starts=' in head:
        bases=json.loads(head.split(',starts=',1)[1])
        lookup={start:history[idx][0] for idx,start,end in offsets(history)}
        valid=len(bases)==len(saved) and all(lookup.get(n)==r for n,r in zip(bases,saved))
    else:valid=entries(history)[:len(saved)]==saved
    if not valid:raise ValueError('guide slot conflict: restore compiler/dist/gb')

def reconcile(scan,log):
    rows=load()
    previous,rev=current(rows)
    if not scan.complete:
        print('[LDSign] guide scan unavailable, retaining existing plates')
        compile_rows(requests(log))
        return
    live=set()
    seen=set()
    for idx,start,end in offsets(rows):
        used=scan.slots.intersection(range(start,end))
        if used:live.add(idx);seen.update(used)
    if seen!=scan.slots:raise ValueError('missing guide slot history')
    pending={encode(validate(r)):r for r in scan.pending()}
    live.update(j for j,(r,_) in enumerate(rows) if len(r)==8 or encode(r) in pending)
    compile_rows(pending.values(),live)
    now=load()
    live.update(range(len(rows),len(now)))
    active=sorted(live)
    if active!=previous:rev+=max(1,len(now)-len(rows))
    # A fresh world may have no queued signs, so compile_rows created no cache.
    CACHE.mkdir(parents=True,exist_ok=True)
    write(CACHE/'active.json',encode(dict(active=active,count=len(now),revision=rev)))
    keep=set()
    for idx in active:
        name=now[idx][1]+'.json';keep.add(name)
        keep.update(k+'.png' for k in json.loads((CACHE/name).read_bytes())[1])
    for path in CACHE.iterdir():
        if re.fullmatch(r'[0-9a-f]{24}\.(json|png)',path.name) and path.name not in keep:path.unlink()
    skipped=sum(1 for r in requests(log) if encode(r) not in pending)
    print('[LDSign] guides active',len(active),'retired',len(set(previous)-live),'pending',len(pending),'ignored log',skipped,flush=True)

def compile_rows(new,live=None):
    from gb_bake import planes,key
    rows=load()
    # The 1.21 grid addresses are immutable. Migrate its flat images in place.
    pending={encode(validate(r)):r for r in new}
    known={encode(r) for r,k in rows} if pending else set()
    # Keep the index and slot addresses. Invalidate only pre-atlas junction faces.
    def face_key(row,data):
        if row[0] in ('1','LD') and len(row)==6 and row[5]&(1<<25):return key(b'junction-end-v2\0'+data)
        if row[0]=='AJ2':return key(b'aj2-wide-v1\0'+data)
        if row[0]=='AJ' and len(row) not in (7,8):return key(b'aj-gap-v2\0'+data)
        if len(row)==8:return key(b'studio-v1'+data)
        if len(row)==7:return key(b'custom-v1\0'+data)
        return key(b'junction-ink-v2\0'+data) if row[0] in ('1','LD') else key(data) if row[0]=='5' else key(b'field-ink-v3\0'+data)
    from functools import lru_cache
    @lru_cache(maxsize=256)
    def metadata_for(k):
        p=CACHE/(k+'.json')
        try:return p.read_bytes()
        except FileNotFoundError:return None
    def reusable(row,k):
        data=metadata_for(k)
        if data is None:return False
        if len(row)==7 or row[0]!='5':return face_key(row,data)==k
        return row[0]!='5' or len(json.loads(data)[1])==1
    work=[]
    valid=bytearray(len(rows))
    for j,(row,k) in enumerate(rows):
        if live is None or j in live:
            if reusable(row,k):valid[j]=1
            else:work.append(row)
        else:valid[j]=2
    work.extend(row for s,row in pending.items() if s not in known)
    if not work:return
    CACHE.mkdir(parents=True,exist_ok=True)
    faces={encode(r[:3]+r[5:]):k for j,(r,k) in enumerate(rows) if valid[j]==1 or (valid[j]==2 and reusable(r,k))}
    import contextlib
    from gb_render import split
    with contextlib.ExitStack() as stack:
        from gb_fast import compositor
        render=fast=None
        for row in work:
            sig=encode(row[:3]+row[5:])
            if sig not in faces:
                if len(row)==8:
                    from gb_studio import render as studio
                    composed=studio(row)
                else:
                    if not render:render=stack.enter_context(browser())
                    if fast is None and len(work)>=128:fast=compositor(render)
                    composed=fast and fast(row)
                if composed:bounds,layers=composed
                else:
                    im,_=render.scene(row)
                    bounds,layers=planes(im),split(im,row[2])
                salt=b'reflect' if len(row)==8 and row[7].get('reflect') else b''
                names=[key(salt+raw) for raw in layers]
                for k,raw in zip(names,layers):write(CACHE/(k+'.png'),raw)
                metadata=encode([bounds,names])
                signature=face_key(row,metadata)
                write(CACHE/(signature+'.json'),metadata)
                faces[sig]=signature
            if pending and encode(row) not in known:rows.append([row,faces[sig]])
    write(INDEX,encode([[r,faces.get(encode(r[:3]+r[5:]),k)] for r,k in rows]))

def tiles_for(w,h,tiles):
    # Reserve historical addresses in offsets(), but emit only the center carrier.
    if w*h<=3:
        return [dict(anchor=[0,0],origin16=[-8,0],uv64=[0,0,64*w,64*h])]
    return tiles

def mount(u=8,v=8):
    # Keep the voxel anchor away from atlas borders at every mip level.
    return dict(origin=[-.5,7.5,7],size=[1,1,1],uv={'north':dict(uv=[u,v],uv_size=[1,1],material_instance='pin')})

def pieces(boards,window):
    """Intersect separate, round-cornered sheets with one UV tile. No filler."""
    u,v,sw,sh=window
    for left,top,right,bottom,r in boards:
        l,t=max(left,u),max(top,v)
        x,y=min(right,u+sw),min(bottom,v+sh)
        if x<=l or y<=t:continue
        # A run of identical scanlines becomes one physical cuboid.
        runs=[]
        for j in range(t,y):
            edge=min(j-top,bottom-j-1)
            pad=round(r-(r*r-max(0,r-edge-.5)**2)**.5)
            a,b=max(l,left+pad),min(x,right-pad)
            if a>=b:continue
            if runs and runs[-1][0]==a and runs[-1][2]==b-a:runs[-1][3]+=1
            else:runs.append([a,j,b-a,1])
        yield from runs

def cubes(tile,w,h,z,boards=None,layers=1):
    u,v,sw,sh=tile['uv64'];ox,oy=tile['origin16']
    result=[mount(w*32,h*32)]
    for a,b,x,y in pieces(boards or [[0,0,64*w,64*h,6]],tile['uv64']):
        uv={f:dict(uv=[w*32,h*32],uv_size=[1,1]) for f in ('south','east','west','up','down')}
        uv['north']=dict(uv=[a,b],uv_size=[x,y],material_instance='face')
        origin=[ox+(a-u)/4,oy+(v+sh-b-y)/4,z]
        result.append(dict(origin=origin,size=[x/4,y/4,.75],uv=uv))
    # Secondary inks are disjoint masks. Keep them 1/128 block in front of
    # the opaque face to avoid coincident depth after client vertex rounding.
    for j in range(1,layers):
        result.append(dict(origin=[ox,oy,z-.125],size=[sw/4,sh/4,.001],
            uv={'north':dict(uv=[u,v],uv_size=[sw,sh],material_instance='ink'+str(j))}))
    return result

def route_letters(files,arts,guides,paths):
    # Same 4x4 page and packed character indices as LDSign's existing live labels.
    item=guides['5'][1]['3'][0]
    shape,names=arts[item]
    frame=Image.open(io.BytesIO(files['RP/'+paths[names[0]]+'.png']))
    frame.paste(0,(12,10,116,54))
    def emit(im,name,**kwargs):
        out=io.BytesIO();im.save(out,'PNG',bits=1,optimize=True,**kwargs)
        path='textures/guide/'+name
        files['RP/'+path+'.png']=out.getvalue()
        return path
    paths['roadframe']=emit(frame,'roadframe')
    arts[item]=[shape,['roadframe']]
    for choice in ('4','5'):
        n=guides['5'][1][choice][0]
        original=Image.open(io.BytesIO(files['RP/'+paths[arts[n][1][0]]+'.png']))
        original.paste(0,(12,10,116,54))
        name='roadblack'+choice
        paths[name]=emit(original,name)
        arts[n]=[shape,[name]]
    atlas=Image.open(ROOT/'gb/letters.png')
    for n in range(64):
        x,y=n%8*256,n//8*256
        emit(atlas.crop((x,y,x+256,y+256)),'letters'+str(n),transparency=0)
    import zipfile
    words=json.loads((ROOT/'gb/letters.json').read_bytes())
    bank=Image.open(ROOT/'gb/more.png')
    for n in range(64):
        x,y=n%8*192,n//8*192
        emit(bank.crop((x,y,x+192,y+192)),'letters'+str(64+n),transparency=0)
    with zipfile.ZipFile(ROOT/'gb/routes.zip') as z:
        words.append(z.read('index').decode())
        for file in z.namelist():
            if file.endswith('.png'):
                files['RP/textures/guide/letters'+str(128+int(file[:-4]))+'.png']=z.read(file)
    return words

def share_rails(files,pages):
    # Only private masks can be removed. Keep public atlas paths intact.
    prefix='textures/guide/'
    originals={raw:path[3:-4] for path,raw in files.items()
               if re.fullmatch(r'RP/textures/guide/(?:[0-9a-f]{24}|ui[0-9a-f]{20})\.png',path)}
    removed=set()
    for name,path in pages.items():
        if path.startswith(tuple(prefix+x for x in ('rail','clean','ink'))):
            file='RP/'+path+'.png'
            target=originals.setdefault(files[file],path)
            if target!=path:
                pages[name]=target
                removed.add(file)
    for file in removed:del files[file]

def inject(files,textures):
    rows=load()
    def put(path,obj):files[path]=encode(obj)
    def geo(name,w,h,bones):
        return dict(description=dict(identifier='geometry.ldsy_gb'+name,texture_width=w,texture_height=h,
            visible_bounds_width=12,visible_bounds_height=9,visible_bounds_offset=[0,1,0]),bones=bones)
    def png(name,colors):
        im=Image.new('P',(16,16));im.putpalette(bytes.fromhex(colors+'FFFFFF'))
        im.putpixel((15,15),1)
        buf=io.BytesIO();im.save(buf,format='PNG',bits=1)
        files['RP/textures/blocks/'+name+'.png']=buf.getvalue()
    back=Image.new('P',(16,16),1)
    back.putpalette(bytes.fromhex('00000085888A'))
    clear=Image.new('P',(16,16),0)
    clear.putpalette(bytes.fromhex('000000000000'))
    buf=io.BytesIO();clear.save(buf,'PNG',bits=1,transparency=0)
    files['RP/textures/blocks/gbpin.png']=buf.getvalue()
    textures['gbpin']=dict(textures='textures/blocks/gbpin')
    buf=io.BytesIO();back.save(buf,'PNG',bits=1,transparency=0)
    files['RP/textures/blocks/gback.png']=buf.getvalue()
    textures['gback']=dict(textures='textures/blocks/gback')
    material=lambda k:dict(texture=k,render_method='alpha_test')
    models=[];shapes={};group=0;vs={}
    active=set(current(rows)[0])
    cached={}
    starts=[];visible=[]
    def block(name,c,vs=None):
        desc=dict(identifier='ldsy:'+name,menu_category=dict(category='none'))
        b=dict(description=desc,components={'minecraft:collision_box':False,'minecraft:destructible_by_mining':dict(seconds_to_destroy=.3),**c})
        if vs:
            slots=sorted(vs)
            if len(slots)==1:slots.append(0 if slots[0] else 1)
            desc['states']={'ldsy:slot':slots}
            b['permutations']=[dict(condition=f"q.block_state('ldsy:slot') == {i}",components=delta)
                               for i,val in vs.items() if i!=min(vs)
                               if (delta:={k:v for k,v in val.items() if k not in c or c[k]!=v})]
        put('BP/blocks/'+name+'.json',{'format_version':'1.26.60','minecraft:block':b})
    vs[0]={'ldsy:guide_place':{},'minecraft:geometry':'geometry.ldsy_gb_pin','minecraft:selection_box':True,
        'minecraft:material_instances':{'*':material('gbpin'),'pin':material('gbpin')}}
    def emit_group(j,states):
        block('gb'+str(j),states[min(states)],states if j or len(states)>1 else None)
    # Active addresses increase monotonically, including across retired gaps.
    for idx,start,_ in offsets(rows):
        if idx not in active:continue
        row,key=rows[idx]
        starts.append(start);visible.append(row)
        i,_,_,d,r=row[:5]
        (w,h),tiles=grid(row)
        design=row[7] if len(row)==8 else None
        boards,names=json.loads((CACHE/(key+'.json')).read_bytes())
        for name in names:
            tex='gb'+name
            if tex not in textures:
                textures[tex]=dict(textures='textures/blocks/'+tex)
                files['RP/textures/blocks/'+tex+'.png']=(CACHE/(name+'.png')).read_bytes()
        mats={'*':material('gback'),'pin':material('gbpin'),**{('ink'+str(j) if j else 'face'):material('gb'+name) for j,name in enumerate(names)}}
        if design:
            if design.get('back'):
                mats['rear']=mats.pop('ink1')
            if design.get('reflect'):
                from gb_studio import reflective
                for name in names:reflective(files,'gb'+name)
        z=-.375 if r==16 else 16-(.625 if r==1 else r)-.75
        for offset,tile in enumerate(tiles_for(w,h,tiles)):
            if i.isdigit() and 42<=int(i)<=51 and len(row)>5 and row[5]&(1<<29) and tile['anchor'][1]==2:
                # Top 64 pixels of the legacy sheet are empty. Anchor the
                # remaining 32 in the upper half of the second voxel.
                u,_,a,_=tile['uv64']
                tile=dict(origin16=[tile['origin16'][0],8],uv64=[u,64,a,32])
            cache_key=(w,h,r,offset,len(names),encode(boards),tuple(tile['uv64']))
            if not design and cache_key in cached:
                signature=cached[cache_key]
            else:
                parts=cubes(tile,w,h,z,boards,1 if design else len(names))
                if design:
                    from gb_studio import detail
                    detail(parts,design,w,h,tile,z)
                if 1<w*h<=3:
                    # Model coordinates are final. Do not scale a full cube beyond the client bounds.
                    factor=30/(16*max(w,h))
                    for cube in parts[1:]:
                        for axis,extent,center in [(0,w,0),(1,h,8)]:
                            a=cube['origin'][axis]-center-8*(extent-1)
                            cube['origin'][axis]=center+a*factor
                            cube['size'][axis]*=factor
                signature=encode([w,h,parts])
                if signature not in shapes:
                    model=geo('_'+str(len(models)),64*w,64*h,[dict(name='plate',pivot=[0,0,0],cubes=parts)])
                    models.append(model);shapes[signature]=model['description']['identifier']
                if not design and len(cached)<512:cached[cache_key]=signature
            slot=start+offset
            if slot//16!=group:
                emit_group(group,vs)
                group=slot//16
                vs={}
            vs[slot%16]={'minecraft:geometry':shapes[signature],
                'minecraft:material_instances':mats,
                'minecraft:selection_box':dict(origin=[-8,0,-1 if r==16 else 6],size=[16,16,2]),
                'minecraft:transformation':dict(rotation=[0,[0,90,180,-90][d],0])}
    emit_group(group,vs)
    if models:put('RP/models/blocks/gb.geo.json',{'format_version':'1.12.0','minecraft:geometry':models})
    # Slot zero doubles as an invisible, selectable anchor during the live preview.
    anchor=geo('_pin',16,16,[dict(name='pin',pivot=[0,0,0],cubes=[mount()])])
    put('RP/models/blocks/gb_pin.geo.json',{'format_version':'1.12.0','minecraft:geometry':[anchor]})
    grids={k:[sz, [p['anchor'] for p in tiles_for(*sz,tiles)]] for k,(sz,tiles) in GRIDS.items()}
    grids['5×2']=[[5,2],[[x,y] for y in range(2) for x in range(5)]]
    files['BP/scripts/gb_data.js']=b'export const menu='+encode(MENU)+b',grids='+encode(grids)+b',starts='+encode(starts)+b',rows='+encode(visible)
    files['BP/scripts/gb.js']=(ROOT/'gb.js').read_bytes()
    import zipfile
    with zipfile.ZipFile(ROOT/'gb/plates.zip') as z:
        tables,layouts,examples=json.loads(z.read('designs.json'))
        ordered=[n[:-4] for n in z.namelist() if n.endswith('.png')]
        paths={}
        for name in ordered:
            path='textures/blocks/gb'+name if 'gb'+name in textures else 'textures/guide/'+name
            paths[name]=path
            raw=z.read(name+'.png')
            files['RP/'+path+'.png']=raw
    from gb_fit import assets
    tables,layouts,extra=assets()
    examples['AJ2']='aj2'
    for name,raw in extra.items():
        paths[name]='textures/guide/'+name
        files['RP/'+paths[name]+'.png']=raw
    # Items share a native block placer. The placed permutation stays at slot 0 until saved.
    cat='BP/item_catalog/crafting_item_catalog.json'
    data=json.loads(files[cat])
    groups=data['minecraft:crafting_items_catalog']['categories'][0]['groups']
    icons={};lang=[];lookup={};guides={}
    for num,label in enumerate(['市政指路牌','高快速路指路牌','旅游区指路牌']):
        group='ldsy:guide_group'+str(num)
        lang.append(group+'='+label)
        items=[]
        for i in sorted(MENU,key=lambda k:int(k) if k.isdigit() else 0):
            if (2 if i in ('旅1','旅2','T') else int(i.isdigit() and int(i)>=29))!=num:continue
            key='guide_'+i.replace('旅','tour').lower()
            iid='ldsy:'+key;icon='ldgb_'+key
            lookup[iid]=i
            alias=i in ('9','10','11','37')
            if not alias:items.append(iid)
            _,name,size,_=MENU[i]
            if i.isdigit() and 42<=int(i)<=51:size=size.replace('×3','×2')
            if i=='6':name='单行名称'
            lang.append(f'item.{iid}.name=指路牌 · {name} {size}')
            item=dict(description=dict(identifier=iid,menu_category=dict(category='construction',group=group)),
                components={'minecraft:icon':icon,'minecraft:display_name':dict(value='item.'+iid+'.name'),
                'minecraft:block_placer':dict(block='ldsy:gb0'),'minecraft:max_stack_size':64})
            if alias:item['description'].pop('menu_category')
            put('BP/items/'+key+'.json',{'format_version':'1.26.60','minecraft:item':item})
            # The small square inventory tile is generated from the actual master.
            im=Image.open(io.BytesIO(files['RP/'+paths[examples[i]]+'.png']))
            im.thumbnail((32,32),Image.Resampling.NEAREST)
            thumb=Image.new('P',(32,32));thumb.putpalette(bytes(im.getpalette()))
            thumb.paste(im,((32-im.width)//2,(32-im.height)//2))
            buf=io.BytesIO();thumb.save(buf,'PNG',bits=1)
            icons[icon]=dict(textures='textures/items/'+key)
            files['RP/textures/items/'+key+'.png']=buf.getvalue()
        groups.append(dict(group_identifier=dict(icon=items[0],name=group),items=items))
    put(cat,data)
    for locale in ('zh_CN','en_US'):files[f'RP/texts/{locale}.lang']+=('\n'.join(lang)+'\n').encode()
    put('RP/textures/item_texture.json',dict(resource_pack_name='ldsy',texture_name='atlas.items',texture_data=icons))
    # Compact shared references. No repeated per-position data or per-tick lookup.
    arts=[];fields=[]
    for i,(axes,choices) in tables.items():
        entry={}
        for choice,(layout,hashes,boxes) in choices.items():
            if boxes not in fields:fields.append(boxes)
            entry[choice]=[len(arts),fields.index(boxes)]
            arts.append([layout,hashes])
        guides[i]=[axes,entry]
    # Keep all default grade examples at full resolution. Alternative initial
    # symbol combinations are small client-only sprites, never terrain materials.
    def panel_image(hashes,model):
        path=paths[hashes[0]]
        if len(layouts[model][2])<2:return path
        # White stencil on a transparent UI background. The gap must stay clear.
        img=Image.open(io.BytesIO(files['RP/'+path+'.png']))
        img.putpalette(bytes.fromhex('000000FFFFFF'))
        buf=io.BytesIO();img.save(buf,'PNG',bits=1,transparency=0,optimize=True)
        target='textures/guide/ui'+hashlib.sha256(buf.getvalue()).hexdigest()[:20]
        files['RP/'+target+'.png']=buf.getvalue()
        return target
    meta=[lookup,guides,fields,[panel_image(n,m) for m,n in arts]]
    meta.append(route_letters(files,arts,guides,paths))
    # Keep the opaque masters for DDUI. Only a colour key, linework and
    # symbols are visible on entities; the physical board is a block.
    from gb_panels import carriers
    colors={name:[] for name in GRIDS}
    for i,(_,choices) in tables.items():
        for choice in choices:
            c=int(choice.split('/')[0])
            if c not in colors[MENU[i][2]]:colors[MENU[i][2]].append(c)
    meta.append(carriers(put,geo,material,textures,files,GRIDS,colors))
    files['BP/scripts/gb_layout.js']=(ROOT/'gb_layout.js').read_bytes()
    # Route pages follow the two character banks.
    preset={}
    meta.append(preset)
    for i in ('1','LD'):
        n=guides[i][1]['0'][0]
        preset[i]=len(arts)
        arts.append(arts[n])
        for n,label in [(n,i),(preset[i],'base'+i)]:
            with zipfile.ZipFile(ROOT/'gb/plates.zip') as z:
                meta0=json.loads(z.read('clean'+label+'.json'))
                arts[n]=[arts[n][0],meta0]
                for name in meta0:
                    paths[name]='textures/guide/clean'+name
                    files['RP/'+paths[name]+'.png']=z.read(name+'.png')
    # A black stencil shares the existing layout and field IDs.
    single=guides['6'][1]['0'][0]
    layout,(source,)=arts[single]
    paths['singleblack']=paths[source]
    arts.append([layout,['singleblack']])
    # Directional buttons use the same arrow outlines as the sign.
    icons=Image.open(ROOT/'gb/marks.png')
    for slot,index in enumerate([1,7,8,1,5,9]):
        x,y=index%8*32,index//8*32
        img=icons.crop((x,y,x+32,y+32))
        img.putpalette(bytes.fromhex('034CA5FFFFFF'))
        # Keep the blue field behind white arrows on light and dark DDUI skins.
        img.info.pop('transparency',None)
        out=io.BytesIO();img.save(out,'PNG',bits=1)
        files['RP/textures/guide/section'+str(slot)+'.png']=out.getvalue()
    seen=set()
    for _,names in arts:
        k=names[0]
        if k in seen:continue
        seen.add(k)
        src=paths[k]
        im=Image.open(io.BytesIO(files['RP/'+src+'.png']))
        im.putpalette(bytes.fromhex('FFFFFF000000' if k.startswith('roadblack') or k=='singleblack' else '000000FFFFFF'))
        buf=io.BytesIO();im.save(buf,'PNG',bits=1,transparency=0,optimize=True)
        path='textures/guide/ink'+k
        files['RP/'+path+'.png']=buf.getvalue()
        paths[k]=path
    meta.append(json.loads((ROOT/'gb/pinyin.json').read_bytes()))
    meta.append([j for j,r in enumerate(visible) if len(r)==8])
    files['BP/PINYIN-LICENSE.txt']=(ROOT/'gb/PINYIN-LICENSE.txt').read_bytes()
    files['BP/scripts/gb_art.js']=b'export const art='+encode(meta)
    preview(files,put,geo,png,arts,layouts,paths,single)

def preview(files,put,geo,png,arts,layouts,paths,single):
    bp=json.loads(files['BP/entities/label.json'])
    desc=bp['minecraft:entity']['description']
    desc['identifier']='ldsy:gb_preview'
    limits=dict(body=1023,radius=16,art=len(arts))
    for j in range(9):limits.update({'xy'+str(j):16777215,'wh'+str(j):16777215,'p'+str(j):65535})
    limits.update(word0=0,word1=0)
    limits=dict.fromkeys(limits,16777215)
    desc['properties']={'ldsy:'+k:dict(type='int',range=[0,v],default=0,client_sync=True) for k,v in limits.items()}
    put('BP/entities/gb_preview.json',bp)
    count=sum(k.startswith('RP/textures/guide/letters') for k in files)
    pages={'p'+str(n):'textures/guide/letters'+str(n) for n in range(count)}
    # Two 8x4 pages per original font page. Same texel count, no duplicate full bank.
    cn=[]
    for n in range(128):
        sheet=Image.open(io.BytesIO(files.pop('RP/'+pages.pop('p'+str(n))+'.png')))
        half=sheet.height//2
        for j in range(2):
            alias='font'+str(2*n+j)
            pages[alias]='textures/guide/'+alias
            buf=io.BytesIO()
            sheet.crop((0,j*half,sheet.width,(j+1)*half)).save(buf,'PNG',bits=1,transparency=0)
            files['RP/'+pages[alias]+'.png']=buf.getvalue()
            cn.append('Texture.'+alias)
    roads=['Texture.p'+str(n) for n in range(128,count)]
    for j,c in enumerate(PALETTE+['FFFFFF','000000']):
        png('gbcolor'+str(j),c);pages['bg'+str(j)]='textures/blocks/gbcolor'+str(j)
    pages['default']=pages['bg0']
    for n,p in paths.items():pages['a'+n]=p
    models=[];aliases={};ctrl={};refs=[]
    bones={'mount':dict(position=['v.dx','v.dy',0],scale=['v.factor','v.factor',1]),
           'panel':dict(position=[0,0,'v.z'])}
    pre=["v.body=q.property('ldsy:body');v.multi=v.body>=512 && math.mod(v.body,512)>=256;v.big=v.body>=512 && !v.multi;v.body=math.mod(v.body,v.multi?256:512);v.w=math.mod(v.body,8);v.h=math.mod(math.floor(v.body/8),8);v.i=math.mod(q.property('ldsy:art'),512);v.ink=math.mod(math.floor(v.body/64),4);",
         "v.factor=v.w*v.h<=3?math.min(1,1.875/math.max(v.w,v.h)):1;v.dx=v.w*v.h<=3?8*(1-v.w)*v.factor:0;v.dy=v.w*v.h<=3?8*(1-v.h)*v.factor:0;",
         "v.r=math.mod(q.property('ldsy:radius'),32);v.z=(v.r==16?-0.375:15.25-(v.r==1?0.625:v.r));v.main=v.body<256;v.road=v.ink==3;"]
    def add(name,bone,cubes,w=16,h=16):
        model=geo('_'+name,w,h,[dict(name='mount',pivot=[0,0,0]),dict(name=bone,parent='mount',pivot=[0,0,0],cubes=cubes)])
        aliases[name]=model['description']['identifier'];models.append(model)
        return 'Geometry.'+name
    # Share eight horizontal strips across all slots of a single-page font.
    strips={}
    badges=None
    empty_masks={}
    def rows(tex):
        nonlocal badges
        key=tex.split('.')[1]
        if key in strips:return strips[key]
        mask=key.startswith('mask')
        if mask:
            from gb_custom import badge_atlas
            if badges is None:badges=badge_atlas()
            atlas,colors=badges
            layer=int(key[4:])
            lut=[int(n==layer) for n in range(256)]
        else:
            atlas=Image.open(io.BytesIO(files['RP/'+pages[key]+'.png']))
        h=atlas.height//8
        strips[key]=[]
        for i in range(8):
            alias=f'{key}_row{i}'
            strips[key].append('Texture.'+alias)
            row=atlas.crop((0,i*h,atlas.width,(i+1)*h))
            if mask:
                # Only badge masks share entity_alphatest and transparent index 0.
                # Keep all eight controller addresses even for absent colours.
                row=row.point(lut)
                if not row.getbbox():
                    if row.size in empty_masks:
                        pages[alias]=empty_masks[row.size]
                        continue
                    empty_masks[row.size]='textures/guide/'+alias
                row.putpalette(bytes.fromhex('000000'+colors[layer-1]))
                row.info['transparency']=0
            buf=io.BytesIO()
            row.save(buf,'PNG',bits=1)
            pages[alias]='textures/guide/'+alias
            files['RP/'+pages[alias]+'.png']=buf.getvalue()
        return strips[key]
    def control(name,cond,model,tex,arr=None,cell=None,**kwargs):
        # Select the glyph in geometry. RTX can ignore material UV animation
        # and otherwise project the whole texture page onto each character.
        if cell is not None:
            def glyph(t,height=2):
                uv=dict(uv=[2*(t%8),height*(t//8)],uv_size=[2,height])
                return add(f'{name}_cell{t}',name,[dict(origin=[-8,-8,0],size=[16,16,.001],uv={'north':uv})])
            if cell.isdigit():
                model=glyph(int(cell))
            elif tex.startswith('Texture.'):
                arr=dict(textures={'Array.rows':rows(tex)},
                         geometries={'Array.cells':[glyph(t,16) for t in range(8)]})
                tex=f'Array.rows[math.mod(math.floor({cell}/8),8)]'
                model=f'Array.cells[math.mod({cell},8)]'
            else:
                arr=dict(textures={'Array.chars':cn},geometries={'Array.cells':[glyph(t,4) for t in range(32)]})
                tex=f'Array.chars[math.floor({cell}/32)]'
                model=f'Array.cells[math.mod({cell},32)]'
        k='controller.render.ldsy_gb_'+name
        refs.append({k:cond})
        ctrl[k]=dict(geometry=model,materials=[{'*':'Material.default'}],textures=[tex],**kwargs)
        if arr:ctrl[k]['arrays']=arr
    for j,(w,h,boards) in enumerate(layouts):
        parts=[dict(origin=[-8,-8,-.0625],size=[w/4,h/4,.001],uv={'north':dict(uv=[0,0],uv_size=[w,h])})]
        add('plate'+str(j),'panel',parts,w,h)
    shell=[dict(origin=[-8,-8,0],size=[16,16,.001],uv=dict(north=dict(uv=[0,0],uv_size=[16,16])))]
    pre.append(f'v.face=v.multi && v.i=={single} && v.ink==2?{len(arts)-1}:v.i;')
    for j in range(max(len(v) for _,v in arts)):
        indices=[n for n,(_,ks) in enumerate(arts) if len(ks)>j]
        # Segment texture tables to stay below 256 entries per array.
        for lo in range(0,len(arts),128):
            if not any(lo<=n<lo+128 for n in indices):continue
            subset=arts[lo:lo+128]
            cond=f'v.main && v.face>={lo} && v.face<{lo+len(subset)}'
            index=f'v.face-{lo}'
            table=dict(textures={'Array.faces':['Texture.a'+ks[j] if len(ks)>j else 'Texture.blank' for _,ks in subset]})
            if j==0:
                table['geometries']={'Array.shapes':['Geometry.plate'+str(k) for k,_ in subset]}
                model=f'Array.shapes[{index}]'
            else:
                bone='layer'+str(j)
                if bone not in aliases:
                    add(bone,bone,shell)
                    bones[bone]=dict(position=['8*(v.w-1)','8*(v.h-1)','v.z-0.125'],scale=['v.w','v.h',1])
                model='Geometry.'+bone
                cond+=' && ('+'||'.join(f'v.i=={n}' for n in indices if lo<=n<lo+128)+')'
            control(f'face{j}_{lo}',cond,model,f'Array.faces[{index}]',table)
    pages['blank']=pages['bg0']
    # A single two-colour atlas. Positions and image sizes are in eighths of a
    # source pixel, independent of the physical mounting scale.
    for j in range(9):
        bone='letter'+str(j)
        pre.extend([
            f"v.xy{j}=q.property('ldsy:xy{j}');v.wh{j}=q.property('ldsy:wh{j}');v.id{j}=q.property('ldsy:p{j}');",
            f"v.g{j}=math.mod(v.id{j},v.road?32768:16384);v.rev{j}=v.road?(v.id{j}>=32768?2:0):math.floor(v.id{j}/16384);"])
        bones[bone]=dict(position=[f'math.mod(v.xy{j},4096)/32-8',f'v.h*16-8-math.floor(v.xy{j}/4096)/32',f'v.z-(!v.road && v.g{j}==10754?0.045:(v.g{j}==0?0.055:0.075))'],
            scale=[f'math.mod(v.wh{j},4096)/512',f'math.floor(v.wh{j}/4096)/512',1])
        model=add(bone,bone,shell)
        color={k:f'v.rev{j}==2?0:(v.ink==0?{a/255:.6f}:v.ink==1?{b/255:.6f}:v.ink==2?{c/255:.6f}:{d/255:.6f})'
               for k,a,b,c,d in [('r',3,28,86,238),('g',76,126,52,45),('b',165,40,10,45)]}
        color['a']=f'v.rev{j}>0?1:0'
        arr=[]
        for t in range(64):
            arr.append(add(f'letter{j}_{t}',bone,[dict(origin=[-8,-8,0],size=[16,16,.001],
                    uv=dict(north=dict(uv=[32*(t%8),32*(t//8)],uv_size=[32,32])))],256,256))
        legacy=f'!v.multi && !v.big && !v.road && v.g{j}'
        control(bone,legacy+f'>0 && v.g{j}<8192',None,'Array.chars',cell=f'v.g{j}',overlay_color=color)
        control('legacyMark'+str(j),legacy+'>=10752',f'Array.models[math.mod(v.g{j},64)]','Texture.marks',
                {'geometries':{'Array.models':arr}},overlay_color=color)
        if j<8:
            control('road'+str(j),f'v.road && v.g{j}>=8192',f'Array.models[math.mod(v.g{j},64)]',f'Array.road[math.floor(v.g{j}/64)-128]',
                   {'geometries':{'Array.models':arr},'textures':{'Array.road':roads}},overlay_color=color)
        control('base'+str(j),f'!v.multi && !v.big && v.wh{j}>0 && v.g{j}==0',model,f'Array.bg[v.rev{j}>0?4:v.ink]',
                dict(textures={'Array.bg':['Texture.bg'+str(k) for k in range(5)]}))
    from gb_words import install
    install(files,put,pre,add,control,bones,pages)
    share_rails(files,pages)
    aliases['default']=aliases['plate0']
    put('RP/models/entity/gb.geo.json',{'format_version':'1.12.0','minecraft:geometry':models})
    put('RP/animations/gb.animation.json',dict(format_version='1.8.0',animations={'animation.ldsy.gb':dict(loop=True,bones=bones)}))
    put('RP/render_controllers/gb.json',dict(format_version='1.10.0',render_controllers=ctrl))
    put('RP/entity/gb.entity.json',{'format_version':'1.10.0','minecraft:client_entity':{'description':dict(identifier=desc['identifier'],
        materials=dict(default='entity_alphatest'),textures=pages,geometry=aliases,render_controllers=refs,animations=dict(layout='animation.ldsy.gb'),
        scripts=dict(pre_animation=pre,animate=['layout']))}})
