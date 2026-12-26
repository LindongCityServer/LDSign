"""Named, offline-compiled road signs. Never read or modify a live world."""
from pathlib import Path
import json,io,random,re
from functools import lru_cache
from PIL import Image,ImageDraw

ROOT=Path(__file__).resolve().parent
SIZES=('3×1','3×2','4×2','5×2')
BASE={0:'034ca5',1:'1c7e28',2:'56340a',5:'ffffff'}
def verify(row):
    i,v,c,d,r,hidden,custom,o=row
    assert_type=(i=='AJ' and type(c)==int and c in BASE and type(d)==int and d in range(4)
        and type(r)==int and r in (1,2,3,8,16) and hidden==0 and custom is None and isinstance(o,dict))
    if not assert_type or not isinstance(v,list) or len(v)!=3:raise ValueError('Invalid studio row')
    for a in [v,o.get('back')]:
        if a is None:continue
        if not isinstance(a,list) or len(a)!=3 or not all(type(t)==str and len(t)<=40 and all(ch.isprintable() for ch in t) for t in a) or not a[0].strip() or a[2] not in ('','东','南','西','北'):raise ValueError('Check names and compass')
    if not isinstance(o.get('name'),str) or not 1<=len(o['name'])<=40 or o.get('size') not in SIZES:raise ValueError('Invalid name or size')
    for k in ('x','y','arrow','gap'):
        if type(o.get(k,0))!=int or abs(o.get(k,0))>32:raise ValueError(k)
    if not re.fullmatch(r'(?:[GSXY][0-9]{1,4})?',o.get('route','')):raise ValueError('编号应为 G、S、X、Y 开头和 1 至 4 位数字')
    if o.get('finish','new') not in ('new','faded','dirty'):raise ValueError('finish')
    if o.get('hardware') and (o.get('back') or r!=16):raise ValueError('背面支架仅用于独立单面牌')
    return row

@lru_cache(maxsize=1)
def bank():
    sets,_,metrics=json.loads((ROOT/'gb/letters.json').read_bytes())
    ids={ch:j+1 for j,ch in enumerate(sets[0])}
    ids.update({ch:j+4097 for j,ch in enumerate(sets[3]) if ch not in ids})
    ids.update({ch:metrics[j][0] for j,ch in enumerate(sets[0][:94])})
    return ids,[Image.open(ROOT/('gb/'+k+'.png')) for k in ('letters','more')]

@lru_cache(maxsize=512)
def glyph(ch):
    ids,sheets=bank()
    if ch not in ids:raise ValueError('字库缺字 '+ch)
    n=ids[ch];sheet=sheets[n//4096];s=sheet.width//64
    x=n%64*s;y=n%4096//64*s
    return sheet.crop((x,y,x+s,y+s)).convert('RGBA').getchannel('A')

def paint(row,back=False):
    verify(row)
    o=row[7];c=row[2]
    title,latin,heading=o['back'] if back else row[1]
    w,h=(64*int(k) for k in o['size'].split('×'))
    image=Image.new('P',(w,h))
    color=BASE[c]
    if o.get('finish')=='faded':color={0:'4575a2',1:'528761',2:'856649',5:'d9d7ce'}[c]
    image.putpalette(bytes.fromhex(color+('000000' if c==5 else 'ffffff')))
    draw=ImageDraw.Draw(image)
    draw.rounded_rectangle((2,2,w-3,h-3),radius=7,outline=1,width=2 if h==64 else 3)
    def line(text,x,y,width,height,ink):
        if not text:return
        step=min(width/len(text),height*(.70 if text.isascii() else 1.04))
        if step<4:raise ValueError('牌面过窄，请加宽或精简文字')
        height=min(height,max(4,round(step*(1.85 if text.isascii() else 1.32))))
        left=x-len(text)*step/2
        for j,ch in enumerate(text):
            if ch==' ':continue
            if ch=='.':
                r=max(1,round(step*.19))
                a=round(left+(j+.5)*step);b=round(y+height/2-r)
                draw.ellipse((a-r,b-r,a+r,b+r),fill=ink)
                continue
            mask=glyph(ch).resize((max(1,round(step*.94)),height),Image.Resampling.NEAREST)
            image.paste(ink,(round(left+step*j),round(y-height/2),round(left+step*j)+mask.width,round(y-height/2)+height),mask)
    start=9
    if heading:
        a=25 if h==64 else 36
        a+=o.get('arrow',0)
        b=h//2
        u=7 if h==64 else 12
        if a-2*u<7:raise ValueError('箭头越界')
        draw.polygon([(a,b-3*u),(a+2*u,b-u),(a+2*u,b+u//2),(a+u,b-u//2),(a+u,b+3*u),(a-u,b+3*u),(a-u,b-u//2),(a-2*u,b+u//2),(a-2*u,b-u)],fill=1)
        line(heading,a,b,2*u,2*u-1,0)
        line(dict(zip('东南西北','ESWN'))[heading],a,b+2*u,2*u,2*u-1,0)
        start=a+2*u+10+o.get('gap',0)
        if start<a+2*u+3:raise ValueError('箭头间距过小')
    x=(start+w-9)/2+o.get('x',0);y=h/2+o.get('y',0)
    width=w-start-9-2*abs(o.get('x',0))
    height=h-16-2*abs(o.get('y',0))
    if height<18 or width<20:raise ValueError('文字越界')
    if o.get('route'):
        code=o['route'];bh=min(26,height//3);bw=min(width,round(bh*(.67*len(code)+.6)))
        left,top=round(x-bw/2),round(y-height/2)
        if bh<13 or bw<7*len(code):raise ValueError('编号区域不足')
        draw.rounded_rectangle((left,top,left+bw,top+bh),radius=3,outline=1,width=1 if bh<20 else 2)
        line(code,x,top+bh/2,bw-5,bh-5,1)
        height-=bh+3;y+=(bh+3)/2
    if latin:
        line(title,x,y-height*.21,width,round(height*.55),1)
        line(latin,x,y+height*.31,width,round(height*.34),1)
    else:line(title,x,y,width,round(height*.85),1)
    if o.get('finish')=='dirty':
        rng=random.Random(17)
        for _ in range(w*h//115):
            x=rng.randrange(2,w-2);y=rng.choice((rng.randrange(2,7),rng.randrange(h-7,h-2)))
            image.putpixel((x,y),1-image.getpixel((x,y)))
    buf=io.BytesIO();image.save(buf,'PNG',bits=1)
    return buf.getvalue()

def render(row):
    o=row[7];w,h=(64*int(t) for t in o['size'].split('×'))
    return [[0,0,w,h,6]],[paint(row)]+([paint(row,True)] if o.get('back') else [])

def detail(parts,o,w,h,tile,z):
    if o.get('back'):
        for cube in parts[1:]:
            face=cube['uv']['north']
            x,y=face['uv'];dx,dy=face['uv_size']
            cube['uv']['south']=dict(uv=[64*w-x-dx,y],uv_size=[dx,dy],material_instance='rear')
    elif o.get('hardware'):
        u,v,sw,sh=tile['uv64'];ox,oy=tile['origin16']
        def metal(x,y,a,b,depth):
            left=max(x,u);right=min(x+a,u+sw);top=max(y,v);bottom=min(y+b,v+sh)
            if left>=right or top>=bottom:return
            uv={k:dict(uv=[8,8],uv_size=[1,1]) for k in ('north','south','east','west','up','down')}
            parts.append(dict(origin=[ox+(left-u)/4,oy+(v+sh-bottom)/4,z+.75],
                              size=[(right-left)/4,(bottom-top)/4,depth],uv=uv))
        mid=w*32
        metal(mid-3,6,6,h*64-12,1.2)
        for cy in (16,64*h-16):
            metal(8,cy-2,w*64-16,4,1)
            metal(mid-9,cy-4,18,8,2)
            for x in (mid-9,mid+6):metal(x,cy-3,3,6,3)

def reflective(files,key):
    # Low roughness retroreflective-style sheeting, zero emissive channel.
    prefix='RP/textures/blocks/'+key
    buf=io.BytesIO()
    im=Image.new('P',(16,16));im.putpalette(bytes([30,0,44,30,0,44]));im.save(buf,'PNG',bits=1)
    files[prefix+'_mer.png']=buf.getvalue()
    files[prefix+'.texture_set.json']=json.dumps({'format_version':'1.16.100','minecraft:texture_set':{
        'color':key,'metalness_emissive_roughness':key+'_mer'}}).encode()
