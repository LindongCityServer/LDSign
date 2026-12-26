"""Read only an offline backup, opening LevelDB on a disposable copy."""
import argparse,collections,io,json,re,shutil,struct,sys,tempfile,zipfile,warnings
from pathlib import Path
from PIL import Image
import gb_pack as g
from gb_render import MENU
from bus_refs import palette_refs

def snapshot(folder):
    import leveldb,amulet_nbt as nb
    source=folder/'db'
    if not (source/'CURRENT').exists():raise ValueError('Expected backup directory containing db/CURRENT')
    blocks={};actors=[]
    with tempfile.TemporaryDirectory() as tmp,warnings.catch_warnings():
        warnings.simplefilter('ignore',FutureWarning)
        db=leveldb.LevelDB(str(shutil.copytree(source,Path(tmp)/'db')),create_if_missing=False)
        try:
            for k,v in db.items():
                if b'ldsy:gb' not in v and b'ldsy:panel' not in v:continue
                if len(k) in (10,14) and k[-2]==47:
                    x,z=struct.unpack_from('<ii',k)
                    y=struct.unpack('b',k[-1:])[0]
                    dim=struct.unpack_from('<i',k,8)[0] if len(k)==14 else 0
                    for slot,pos in palette_refs(v,nb,True):
                        blocks[dim,x*16+pos//256,y*16+pos%16,z*16+pos//16%16]=slot
                elif k.startswith(b'actorprefix') and b'ldsy:gb_preview' in v:
                    import math
                    obj=nb.load(v,compressed=False,little_endian=True,string_decoder=nb.utf8_escape_decoder).compound
                    if obj['identifier'].py_str!='ldsy:gb_preview':continue
                    pos=tuple(math.floor(a.py_float) for a in obj['Pos'])
                    try:
                        props=obj['DynamicProperties']['cbb6be12-6b37-4448-9522-662cd94aa300']
                        row=g.validate(json.loads(props['ldsy:gbrow'].py_str))
                    except (KeyError,TypeError,ValueError,IndexError):row=None
                    dim=getattr(obj.get('DimensionId'),'py_int',0)
                    actors.append(((dim,*pos),row))
        finally:db.close(compact=False)
    return blocks,actors

def shift(pos,d,x,y):
    dim,a,b,c=pos
    return dim,a+[-1,0,1,0][d]*x,b+y,c+[0,1,0,-1][d]*x

def audit(cache,archive,world=None):
    g.CACHE=cache;g.INDEX=cache/'index.json'
    history=g.load();active=set(g.current(history)[0]);slots={};textures={};faces=set();errors=[];data=[]
    if active-set(range(len(history))):raise ValueError('Invalid active index')
    with zipfile.ZipFile(archive) as z:
        art=json.loads(z.read('BP/scripts/gb_art.js').split(b'=',1)[1])
        m=art[5]
        head,rows=z.read('BP/scripts/gb_data.js').split(b',rows=',1)
        indexed=dict(zip(json.loads(head.split(b',starts=')[1]),json.loads(rows),strict=True))
        for j,base,end in g.offsets(history):
            if j not in active:continue
            row,k=history[j]
            if indexed.pop(base,None)!=row:errors.append(['索引不一致',base])
            (w,h),tiles=g.grid(row)
            offsets=[q['anchor'] for q in g.tiles_for(w,h,tiles)]
            if row[0].isdigit() and 42<=int(row[0])<=51 and len(row)>5 and row[5]&(1<<29):
                offsets=[[x,min(y,1)] for x,y in offsets]
            for a,(x,y) in enumerate(offsets):slots[base+a]=(row,base,x,y,offsets)
            try:
                names=json.loads((cache/(k+'.json')).read_bytes())[1];faces.add(tuple(names))
                for name in names:
                    if not re.fullmatch('[a-f0-9]{24}',name):raise ValueError(name)
                    if name in textures:continue
                    raw=z.read('RP/textures/blocks/gb'+name+'.png')
                    if raw!=(cache/(name+'.png')).read_bytes() or raw[24:26]!=bytes([1,3]):raise ValueError(name)
                    im=Image.open(io.BytesIO(raw))
                    if im.size!=(w*64,h*64) or len(im.getpalette() or [])!=6:raise ValueError(name)
                    Image.open(io.BytesIO(raw)).verify()
                    textures[name]=(len(raw),im.width*im.height*4)
            except (OSError,KeyError,ValueError,IndexError,SyntaxError,RuntimeError) as ex:errors.append(['异常贴图',base,str(ex)])
            if not world:data.append(['索引',base,None,row])
        for i in indexed:errors.append(['多余槽位',i])
    if world:
        blocks,actors=snapshot(world)
        visited=set()
        for pos,n in blocks.items():
            if not n:continue
            if n not in slots:errors.append(['失效槽位',n,pos]);continue
            row,base,x,y,offsets=slots[n]
            origin=shift(pos,row[3],-x,-y)
            if origin in visited:continue
            visited.add(origin)
            if any(blocks.get(shift(origin,row[3],u,v))!=base+j for j,(u,v) in enumerate(offsets)):
                errors.append(['固化缺块',base,origin])
            data.append(['固化',base,origin,row])
        covered=set();seen=set()
        for pos,row in actors:
            if not row or blocks.get(pos)!=0 or pos in seen:errors.append(['残留或异常实体',0,pos]);continue
            seen.add(pos)
            i,vs,c,d=row[:4];size=MENU[i][2]
            try:
                if len(row)==7:
                    if i.isdigit() and 42<=int(i)<=51:size=size.replace('×3','×2')
                    k=size+'/'+str(c)
                    parts=m['pool'][m['custom'][k]] if k in m['custom'] else m[k]
                else:
                    axes,designs=art[1][i];choice='/'.join([str(0 if i=='6' and c==5 else c)]+[vs[j] for j in axes])
                    ref=m['map'][designs[choice][0]]
                    parts=m['pool'][ref] if ref>=0 else m[('LD' if i=='LD' else size)+'/'+str(c)]
                for x,y,_ in parts:
                    p=shift(pos,d,x,y);covered.add(p)
                    if blocks.get(p)!=0:errors.append(['预览缺块',0,p])
            except (KeyError,IndexError,TypeError):errors.append(['待核对旧版预览',0,pos])
            data.append(['预览',0,pos,row])
        for p,n in blocks.items():
            if n==0 and p not in covered:errors.append(['疑似孤立底板',0,p])
    return dict(active=len(active),unique=len(faces),textures=len(textures),png=sum(x for x,y in textures.values()),
                rgba=sum(y for x,y in textures.values()),errors=errors,signs=data)

def save(result,out):
    out.mkdir()
    raw=json.dumps(result,ensure_ascii=False,separators=(',',':'))
    (out/'report.json').write_text(raw,'utf8')
    template=Path(__file__).with_name('gb_report.html').read_text('utf8')
    (out/'index.html').write_text(template.replace('/*DATA*/',raw.replace('<',r'\u003c')),'utf8')
    print('signs',len(result['signs']),'issues',len(result['errors']))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('out',type=Path)
    p.add_argument('--backup',type=Path)
    p.add_argument('--cache',type=Path,default=g.CACHE)
    p.add_argument('--pack',type=Path,default=Path('dist/LDSign-Glyphs.mcaddon'))
    a=p.parse_args()
    save(audit(a.cache,a.pack,a.backup),a.out)
