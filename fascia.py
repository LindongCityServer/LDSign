"""Two independent name libraries. Tile numbers are world data, never reordered."""
import hashlib, io, json, re
from itertools import chain, groupby
from pathlib import Path
from urllib.parse import unquote
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from bus import encode, write, ROOT

ART = ROOT / 'fascia'
CACHE = ROOT / 'dist/fascia'
# default.png remains the original artwork for historical slots.
ART_NAMES = ('临东公共交通有限公司', '237路车队')
DEFAULT = ('临东客运集团有限公司', '237路车队')
FIELDS = ('companies','fleets')


def load():
    p = CACHE / 'index.json'
    return json.loads(p.read_bytes()) if p.exists() else None


def revision():
    state = load()
    return state['revision']+(state.get('format')!=2) if state else 2


def valid(row):
    return (isinstance(row,list) and (len(row)==2 or (len(row)==5
            and all(type(i)==int for i in row[2:]) and ((7<=row[2]<=12 and 0<=row[3]<=row[2]-2) or (1<=row[2]<=5 and row[3]==0)) and row[4] in (0,1))) and
            all(isinstance(v,str) and len(v)<=n and not re.search(r'[\x00-\x1f§\ud800-\udfff]',v)
                for v,n in zip(row,(24,12))))


def requests(log, pending):
    yield from pending
    if log and log.is_file():
        with log.open(encoding='utf8',errors='replace') as f:
            for line in f:
                m = re.search(r'LDSIGN_FASCIA (%5B[^\s\x1b]+?%5D)(?=\s|\x1b|$)',line)
                if m:
                    try: yield json.loads(unquote(m[1]))
                    except ValueError: pass


def caption(image, value, x, width, font, height=43):
    if not value:return
    # Coordinates share the reference sheet's 1024 x 384 design grid.
    left,top,right,bottom = font.getbbox(value)
    if right<=left or bottom<=top:return
    mask = Image.new('L',(right-left,bottom-top))
    ImageDraw.Draw(mask).text((-left,-top),value,font=font,fill=255)
    scale=min(height/mask.height,width*.875/mask.width)
    w=mask.width*scale/.875
    h=max(1,round(mask.height*scale))
    x = round((x+(width-w)/2)*.875)
    mask = mask.resize((max(1,round(w*.875)),h),Image.Resampling.LANCZOS)
    pad = Image.new('L',(mask.width+6,49))
    pad.paste(mask,(3,3+(43-h)//2))
    outline = pad.filter(ImageFilter.MaxFilter(5)).point(lambda v:255 if v>=96 else 0)
    for j in range(7,-1,-1):
        image.paste(8 if j==0 else 7 if j<3 else 6 if j<5 else 5,(x-3-j,194+(j>3)),outline)
    for cut,idx in [(40,15),(112,14),(192,13)]:
        image.paste(idx,(x,197+(43-h)//2),mask.point(lambda v:255 if v>=cut else 0))


def layout(row):
    # Same integer advance estimates as the in-game editor, half a cell for ASCII.
    width,split,reverse=row[2:] if len(row)>2 else (7,4,0)
    if width<=5:
        for i in (reverse,1-reverse):yield [i,row[i],width,0,width]
        return
    usable=width-1
    if not split:
        a,b=[sum(1 if ord(c)<128 else 2 for c in s) for s in row[:2]]
        split=(max(1,min(usable-1,(2*usable*a+a+b)//(2*(a+b)))) if a and b
               else usable if a or not b else 0)
    start=1
    for i in (reverse,1-reverse):
        count=usable-split if i else split
        if count:
            yield [i,row[i],width,start,count]
            start+=count


def png(im):
    buf=io.BytesIO()
    im.save(buf,format='PNG',bits=4,transparency=0,optimize=True)
    return buf.getvalue()


def check(state,installed):
    if not installed or not installed.exists():return
    live=json.loads(installed.read_text('utf8').split('=',1)[1])
    if not state or state['fixed']!=live['fixed']:raise ValueError('restore dist/fascia')
    if live.get('format')!=2 and state.get('format')==2:
        if state.get('legacy')!=hashlib.sha256(encode(live)).hexdigest():
            raise ValueError('unknown legacy fascia mapping')
        return
    for k in (('tiles','parts') if live.get('format')==2 else ('tiles',*FIELDS)):
        if state[k][:len(live[k])]!=live[k]:raise ValueError('fascia slot conflict: '+k)


# Normalise the seven- and eight-column cores around the visible logo centre.
def geometry_key(w,x,lower):
    u=432+(2*x-w)*64
    return (u if -68<u<788 else None,lower,x==0,x==w-1)

GEOS=list(dict.fromkeys(geometry_key(w,x,y) for w in range(7,13)
                       for x in range(w) for y in (False,True)))

SMALL=[(w,x) for w in range(1,6) for x in range(w)]
SMALL_START=16+len(GEOS)

def centered_ids(state,parts,tile,default):
    from bus_render import font_path
    w=parts[0][2]
    font=ImageFont.truetype(str(font_path()),220)
    names=[k[1] for k in parts if k[1]]
    ratios=[]
    for name in names:
        a,b,c,d=font.getbbox(name)
        ratios.append((c-a)/max(1,d-b))
    height=min(29 if w<=5 else 43,(128*w-16*len(names)-8)/max(1,sum(ratios)))
    if w>5:
        for key in parts:
            if key[1]:
                height=min(height,(128*key[4]-16)/max(.01,ratios[names.index(key[1])]))
    height=max(1,int(height))
    images=[]
    for name in names:
        # Cache each name independently at its natural aspect ratio.
        digest=hashlib.sha256(encode([name,height,'proportional-v1'])).hexdigest()[:24]
        path=CACHE/('band-'+digest+'.png')
        if not path.exists():
            band=Image.new('P',(1600,256))
            band.putpalette(default.getpalette())
            caption(band,name,0,1600/.875,font,height)
            box=band.getbbox()
            if not box:continue
            write(path,png(band.crop((box[0],192,box[2],244))))
        with Image.open(path) as im:images.append(im.copy())
    strip=Image.new('P',(128*w,52))
    strip.putpalette(default.getpalette())
    pos=(strip.width-sum(im.width for im in images)-4*max(0,len(images)-1))//2
    for im in images:
        strip.paste(im,(pos,0))
        pos+=im.width+4
    if w<=5:
        return [tile(SMALL_START+SMALL.index((w,x)),strip.crop((128*x,0,128*x+128,52))) for x in range(w)]
    return [tile(16+GEOS.index(geometry_key(w,x,lower)),
                 strip.crop((128*x,0,128*x+128,52)) if lower else None)
            for lower in (False,True) for x in range(w)]

def compile_names(log=None,pending=(),installed=None):
    old=load()
    check(old,installed)
    fresh=not old or old.get('format')!=2
    state=(dict(format=2,tiles=[],fixed=[],parts=[],extend=None,revision=old['revision'] if old else 1)
           if fresh else old)
    known={tuple(k) for k,_ in state['parts']}
    todo=[]
    # Six widths share blank tiles and cached bands; no full-board textures.
    previews=([*names,w,0,0] for w in (*range(1,6),*range(7,13)) for names in (DEFAULT,('','')))
    centered=state.setdefault('centered',[])
    jobs=[]
    if 'wideCaptions' not in state:
        state['wideCaptions']=list(centered)
        jobs=[group for group,_ in centered]
        centered.clear()
    keys={tuple(map(tuple,k)) for k,_ in centered+state['wideCaptions']}
    for row in chain((list(DEFAULT),list(ART_NAMES)),previews,requests(log,pending)):
        if valid(row):
            group=list(layout(row))
            signature=tuple(map(tuple,group))
            if signature not in keys:
                jobs.append(group)
                keys.add(signature)
            for k in group:
                if tuple(k) not in known:
                    known.add(tuple(k))
                    todo.append(k)
    if not todo and not jobs:return state
    CACHE.mkdir(parents=True,exist_ok=True)
    default=Image.open(ART/'default.png')
    index={tuple(t):n for n,t in enumerate(state['tiles'])}
    def tile(shape,ink=None,texture=''):
        # Position and ink are independent. Only the 52-pixel name band changes.
        if ink is not None and ink.getbbox():
            texture=hashlib.sha256(ink.tobytes()).hexdigest()[:24]
            path=CACHE/(texture+'.png')
            if not path.exists():write(path,png(ink))
        item=(shape,texture)
        if item not in index:
            index[item]=len(state['tiles'])
            state['tiles'].append(list(item))
        return index[item]
    if fresh:
        state['fixed']=[tile(n) for n in range(8)]
    if old and fresh:
        state['legacy']=hashlib.sha256(encode(old)).hexdigest()
        positions={j:n for n,j in enumerate(old['fixed'])}
        for i,field in enumerate(FIELDS):
            for name,ids in old[field]:
                k=[i,name,7,5 if i else 1,len(ids)]
                state['parts'].append([k,ids])
                known.add(tuple(k))
                for n,j in enumerate(ids):positions[j]=(12 if i else 8)+n
        for j,h in enumerate(old['tiles']):
            with Image.open(CACHE/(h+'.png')) as im:
                n=tile(positions[j],im.crop((0,64,128,116)) if j>=8 else None)
                if n!=j:raise ValueError('legacy tile changed')
        todo=[k for k in todo if tuple(k) not in known]
    # Position changes the block shape, never the name pixels. Existing slots
    # stay immutable. Prefer the original standard artwork when available.
    bands={}
    for (i,name,w,start,count),ids in state['parts']:
        if w<=5:continue
        key=(i,name,count)
        if key not in bands or (w,start,count)==((7,5,2) if i else (7,1,4)):
            bands[key]=[state['tiles'][j][1] for j in ids]
    font=None
    for k in todo:
        i,s,w,start,count=k
        if w<=5:
            state['parts'].append([k,[]])
            continue
        left=(w-7)//2
        if w>7 and state['extend'] is None:
            state['extend']=[tile(14),tile(15)]
        shapes=[7+x-left if left<=x<left+7 else 15 for x in range(start,start+count)]
        band=bands.get((i,s,count))
        if band is not None:
            assert len(band)==count
            state['parts'].append([k,[tile(n,texture=h) for n,h in zip(shapes,band)]])
            continue
        sheet=Image.new('P',(w*128,256))
        sheet.putpalette(default.getpalette())
        standard=(w,start,count)==((7,5,2) if i else (7,1,4))
        if standard and s==ART_NAMES[i]:
            sheet=default
        elif s:
            if font is None:
                from bus_render import font_path
                font=ImageFont.truetype(str(font_path()),220)
            if standard and not i:caption(sheet,s,262,464,font)
            elif standard and re.fullmatch('[0-9]{1,5}路车队',s):
                caption(sheet,s[:-2],744,127,font)
                sheet.paste(default.crop((768,192,896,244)),(768,192))
            elif standard:caption(sheet,s,744,223,font)
            else:
                caption(sheet,s,(128*start+14)/.875,(128*count-24)/.875,font)
        ids=[]
        for x in range(start,start+count):
            shape=7+x-left if left<=x<left+7 else 15
            ids.append(tile(shape,sheet.crop((128*x,192,128*x+128,244))))
        bands[i,s,count]=[state['tiles'][j][1] for j in ids]
        state['parts'].append([k,ids])
    for group in jobs:
        centered.append([group,centered_ids(state,group,tile,default)])
    state['revision']+=1
    write(CACHE/'index.json',encode(state))
    print('[LDSign] fascia parts',len(todo),'slots',len(index))
    return state


def models(files,textures):
    def art(name,image):
        textures[name]=dict(textures='textures/blocks/'+name)
        files['RP/textures/blocks/'+name+'.png']=png(image)
    header=Image.open(ART/'letter.png').crop((60,16,788,172))
    art('ldfh',header)
    bars=Image.open(ART/'bars.png')
    # Store the unobstructed column and each distinct support strip just once.
    strips=Image.new('P',(64,256))
    strips.putpalette(bars.getpalette())
    strips.paste(bars.crop((20,0,24,256)),(0,0))
    posts=[(2,12),(284,293),(572,581),(809,818),(887,896)]
    for i,(x,end) in enumerate(posts):
        strips.paste(bars.crop((x,0,end,256)),(4+i*12,0))
    # Solid swatches outside the inventory icon strips.
    strips.paste(2,(56,0,64,8))
    strips.paste(6,(56,8,64,16))
    art('ldfg',strips)
    from fascia_surface import align,channel_mask
    # Four artwork pixels per cell. Test neighbours across tile seams.
    mask=Image.new('L',(226,66))
    mask.paste(channel_mask(align(header)),(16,5))
    cells=mask.load()
    clear=Image.new('P',(4,4))
    clear.putpalette(bars.getpalette())
    art('ldfe',clear)
    shapes=[]
    for shape in range(16+len(GEOS)):
        x,y=(shape%7*128,shape//7*128) if shape<14 else (128,(shape-14)*128)
        first,last=shape in (0,7),shape in (6,13)
        mark=shape<14
        if shape>=16:
            x,lower,first,last=GEOS[shape-16]
            mark=x is not None
            if not mark:x=0
            y=128 if lower else 0
        cubes=[]
        def plane(a,b,c,d,z,mat,u,v,du,dv,tw,th):
            if a>=c or b>=d:return
            def uv(t,w):
                return dict(uv=[round(128*t/tw,6),round(128*v/th,6)],
                    uv_size=[round(128*w/tw,6),round(128*dv/th,6)],material_instance=mat)
            cubes.append(dict(origin=[-8+(a-x)/8,16-(d-y)/8,z],size=[(c-a)/8,(d-b)/8,.125],
                              uv={'north':uv(u,du),'south':uv(u+du,-du)}))
        def solid(faces,steel=True):
            # Bedrock model X is mirrored relative to world east/west.
            swap={'east':'west','west':'east'}
            return {swap.get(f,f):dict(uv=[114,1 if steel else 5],uv_size=[12,2],material_instance='*') for f in faces}
        # Square tubes, no internal caps across tiles.
        for h in ((0,24,48,72,96,119) if y else (0,26,52,78,104)):
            faces=['north','south','up','down']
            if first:faces.append('west')
            if last:faces.append('east')
            cubes.append(dict(origin=[-8,14.875-h/8,5.75],size=[16,1.125,1.125],uv=solid(faces)))
        # Split each bay equally, including the narrower end bay.
        for px in ([-8,-.5625,6.875] if last else [-8,0]):
            cubes.append(dict(origin=[px,0,6.875],size=[1.125,16,1.125],
                uv=solid(['north','south','east','west','down' if y else 'up'])))
        if mark:
            a,b,c,d=max(60,x),max(16,y),min(788,x+128),min(172,y+128)
            plane(a,b,c,d,4.25,'mark',a-60,b-16,c-a,d-b,728,156)
            cubes[-1]['size'][2]=1.5
            # Merge adjacent exposed edges. A corner can share one cuboid.
            walls={}
            for face,dx,dy in [('up',0,-1),('down',0,1),('west',-1,0),('east',1,0)]:
                for i in range(32):
                    first=None
                    for j in range(33):
                        col,row=(i,j) if dx else (j,i)
                        u,v=x//4+col+1,y//4+row+1
                        if j<32 and 1<=u<=224 and cells[u,v] and not cells[u+dx,v+dy]:
                            if first is None:first=j
                        elif first is not None:
                            rect=(i,first,1,j-first) if dx else (first,i,j-first,1)
                            walls.setdefault(rect,[]).append(face)
                            first=None
            from fascia_mesh import pack
            for (col,row,w,h),faces in pack(walls):
                cubes.append(dict(origin=[-8+col/2,16-(row+h)/2,4.25],
                    size=[w/2,h/2,1.5],uv=solid(faces,False)))
        if y:plane(x,192,x+128,244,5.5,'ink',0,0,128,52,128,52)
        shapes.append(dict(description=dict(identifier='geometry.ldsy_fascia'+str(shape),
            texture_width=128,texture_height=128,visible_bounds_width=2,visible_bounds_height=2,
            visible_bounds_offset=[0,.5,0]),bones=[dict(name='board',pivot=[0,0,0],cubes=cubes)]))
    from fascia_small import compact
    compact(shapes,SMALL,GEOS,geometry_key,solid)
    # Quantize exported coordinates well below a texel. Keep material bindings explicit.
    def quantize(values):
        return [int(n) if n==int(n) else round(n,5) for n in values]
    for model in shapes:
        for bone in model['bones']:
            for cube in bone['cubes']:
                for key in ('origin','size'):cube[key]=quantize(cube[key])
                for face in cube['uv'].values():
                    for key in ('uv','uv_size'):face[key]=quantize(face[key])
    def emit(name,group):
        data=encode({'format_version':'1.12.0','minecraft:geometry':group})
        files['RP/models/blocks/'+name+'.geo.json']=data
    emit('fascia',shapes[:SMALL_START])
    for width in range(1,6):
        emit('fascia_small_'+str(width),[shapes[SMALL_START+j] for j,(w,x) in enumerate(SMALL) if w==width])


def inject(files,textures,previous=None):
    state=compile_names()
    if previous is None:models(files,textures)
    existing=len(previous['tiles']) if previous else 0
    old_keys={key for _,key in state['tiles'][:existing]}
    labels={}
    def visual(n):
        shape,key=state['tiles'][n]
        def mat(name):return dict(texture=name,render_method='alpha_test')
        mats={'*':mat('ldfg')}
        if shape>=SMALL_START or shape<14 or (shape>=16 and GEOS[shape-16][0] is not None):mats['mark']=mat('ldfh')
        if shape>=SMALL_START or shape in range(7,14) or shape==15 or (shape>=16 and GEOS[shape-16][1]):mats['ink']=mat(labels.get(key,'ldfe'))
        return {'minecraft:geometry':'geometry.ldsy_fascia'+str(shape),
                'minecraft:material_instances':mats}
    for shape,key in state['tiles']:
        if not key or key in labels:continue
        name='ldfi'+str(len(labels))
        labels[key]=name
        if key in old_keys:continue
        textures[name]=dict(textures='textures/blocks/'+name)
        files['RP/textures/blocks/'+name+'.png']=(CACHE/(key+'.png')).read_bytes()
    for start in range(0,len(state['tiles']),16):
        if min(start+16,len(state['tiles']))<=existing:continue
        name='fascia'+str(start//16)
        count=min(16,len(state['tiles'])-start)
        states={'ldsy:dir':[0,1,2,3]}
        if count>1:states['ldsy:slot']=list(range(count))
        desc=dict(identifier='ldsy:'+name,menu_category=dict(category='none'),states=states)
        comp={**visual(start),'minecraft:selection_box':dict(origin=[-8,0,4.25],size=[16,16,3.75]),
              'minecraft:collision_box':False,'minecraft:destructible_by_mining':False,
              'minecraft:destructible_by_explosion':False}
        perms=[dict(condition=f"q.block_state('ldsy:dir') == {d}",
                    components={'minecraft:transformation':dict(rotation=[0,a,0])})
               for d,a in enumerate([0,90,180,-90]) if d]
        for j in range(1,count):
            perms.append(dict(condition=f"q.block_state('ldsy:slot') == {j}",components=visual(start+j)))
        files['BP/blocks/'+name+'.json']=encode({'format_version':'1.26.60',
            'minecraft:block':dict(description=desc,components=comp,permutations=perms)})
    files['BP/scripts/fascia_index.js']=b'export const fascia='+encode(state)
    if previous is not None:return
    files['BP/scripts/fascia.js']=(ROOT/'fascia.js').read_bytes()
    files['BP/scripts/main.js']+=b'import "./fascia.js"\n'
