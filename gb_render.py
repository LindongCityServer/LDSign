"""Offline only. One Edge session per compilation, never hosted by BDS."""
from pathlib import Path
from contextlib import contextmanager
import base64,json,io,copy,hashlib
from PIL import Image
D=Path(__file__).resolve().parent/'gb'
def data(n):return json.loads((D/n).read_bytes())
MENU=data('menu.json')
SPEC=data('templates.json')
GRIDS=data('grid.json')
PALETTE=['034CA5','1C7E28','56340A','EE2D2D','F4EB35','FFFFFF']
TOUR=data('tour.json')
def example(i):
    return [i,[x[1] for x in MENU[i][3]],2 if i in ('旅1','旅2','T') else 3 if i=='5' else int(i.isdigit() and int(i)>=29),0,1]
def validate(row):
    if len(row)==8:
        from gb_studio import verify
        return verify(row)
    i,vals,c,d,r=row[:5]
    if not (isinstance(vals,list) and (len(vals)==len(MENU[i][3]) or i=='5' and len(vals)==2 and vals[1] in ('S','X','Y') or i in ('1','LD') and len(vals)==len(MENU[i][3])+7) and all(type(s)==str and len(s)<=32 and not any(ord(x)<32 for x in s) for s in vals)
            and all(type(x)==int for x in (c,d,r)) and d in range(4) and r in (1,2,3,8,16)
            and c in (([0,1,2] if i in ('旅1','旅2','T') else [0,1]) if len(row)==7 else [0,5] if i=="6" else [0,1] if i=="4" or i.isdigit() and int(i)>=29 else [4 if vals[1]=='S' else 5] if i=='5' and len(vals)==2 else [example(i)[2]])):raise ValueError('invalid guide sign')
    if len(row)>7 or len(row)>=6 and (type(row[5])!=int or not 0<=row[5]<2**30):raise ValueError('bad visibility')
    if len(row)==7:
        a=row[6]
        if not (isinstance(a,list) and (len(a)==10 or len(a) in (11,12) and (len(a)==11 or type(a[11])==str and len(a[11])<=32) and type(a[10])==int and 0<=a[10]<=3) and all(type(a[j])==int and 0<=a[j]<n for j,n in [(0,3),(1,6),(6,12),(9,6)]) and
                all(type(a[j])==str and len(a[j])<=64 for j in (2,3,4,5,7,8)) and a[4] in ('','东','南','西','北') and a[5] in ('','东','南','西','北')):
            raise ValueError('invalid custom sign')
        validate(row[:2]+[a[9]]+row[3:6])
    if i=='5' and (len(vals[0])!=3 or not vals[0].isascii() or not vals[0].isdigit()):raise ValueError('G road numbers require three digits')
    if not vals[0] or any(len(field)>2 and '距离' not in field[0] and v not in field[2] for field,v in zip(MENU[i][3],vals)):
        raise ValueError('invalid sign field')
    return row
def params(i,values):
    if i=='5':
        a=values[1] if len(values)>1 else 'G'
        kind={'G':'national','S':'provincial','X':'county','Y':'township'}[a]
        return 'ordinary-road',dict(kind='ordinary-'+kind,digits=values[0],code=a+values[0]),['G15','S17','G105']
    template,config,paths=copy.deepcopy(SPEC[i])
    codes=['G15','S17','G105']
    for p,v in zip(paths,values,strict=True):
        if p.startswith('@'):
            codes[int(p[1])]=v
            continue
        parts=p.split('.')
        target=config
        for part in parts[:-1]:target=target[int(part) if part.isdigit() else part]
        k=parts[-1]
        old=target.get(k)
        if type(old)==bool:v=v in ('1','true','是')
        elif type(old) in (float,int):v=float(v)
        target[k]=v
    if i=='41' and config['suffix']:config['layout']='right-wide'
    return template,config,codes

@contextmanager
def browser(masters=False):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b=pw.chromium.launch(channel='msedge',headless=True)
        try:
            page=b.new_page()
            page.route('**/*',lambda r:r.abort())
            page.set_content('<div id="out"></div>')
            fonts={k:base64.b64encode((D/f'jtbz_{k.upper()}.ttf').read_bytes()).decode() for k in 'abc'}
            page.evaluate('(fonts)=>window.fonts64=fonts',fonts)
            page.add_script_tag(path=str(D/'render.js'))
            page.add_script_tag(content=(D.parent/'gb_layout.js').read_text('utf8').replace('export ',''))
            page.add_script_tag(path=str(D/'draw.js'))

            ink_ready=False
            def scene(row):
                nonlocal ink_ready
                i,vals,c,d,r=validate(row)[:5]
                hide=row[5] if len(row)>5 else 0
                w,h=GRIDS[MENU[i][2]][0];w*=64;h*=64
                overlay=None
                custom=row[6] if len(row)>6 else None
                if custom or i!='5' and (not masters or i in ('1','LD')):
                    if not ink_ready:
                        from gb_words import raster_script
                        page.add_script_tag(content=raster_script())
                        ink_ready=True
                    result=page.evaluate('args=>junctionInk(...args)',[i,vals,hide,c,w//64,h//64,custom])
                    if 'error' in result:
                        if custom:raise ValueError(result['error'])
                        # Pre-upgrade rows could contain arbitrary lengths. Never truncate them.
                        print('[LDSign] legacy typesetting:',result['error'],flush=True)
                    else:
                        overlay=Image.open(io.BytesIO(base64.b64decode(result['png']))).convert('RGBA')
                        if custom:
                            from gb_custom import compose as custom_plate
                            return custom_plate(overlay,c,i.isdigit() and 42<=int(i)<=51),None
                        if i not in ('1','LD'):
                            from gb_fields import compose
                            return compose(row,overlay),None
                args=params(i,vals) if i in SPEC else None
                png=page.evaluate('opts=>drawBoard(opts)',[i,vals,args,w,h,(D/'aj.svg').read_text('utf8') if i=='AJ' else '', PALETTE[c],TOUR if i in ('旅1','旅2','T') else None,-1 if overlay is not None else hide])
                info=page.evaluate(r"""()=>{
 const svg=document.querySelector('#out svg')
 const [,,w,h]=svg.getAttribute('viewBox').split(/\s+/).map(Number)
 const inverse=svg.getScreenCTM().inverse()
 return [window.frame,h,Array.from(svg.querySelectorAll('path[data-char]'),e=>{
   const r=e.getBoundingClientRect()
   const p=new DOMPoint(r.x,r.y).matrixTransform(inverse),q=new DOMPoint(r.right,r.bottom).matrixTransform(inverse)
   return [e.dataset.char,p.x,p.y,q.x,q.y,e.getAttribute('fill'),e.dataset.face]
 })]
}""") if args else None
                im=Image.open(io.BytesIO(base64.b64decode(png))).convert('RGBA').resize((w,h),Image.Resampling.LANCZOS)
                if overlay is not None:im.alpha_composite(overlay)
                if hide&0xfffff and i not in ('1','LD'):
                    from gb_bake import boxes
                    fields=boxes(i,vals,info)
                    delta=page.evaluate('([i,f,m])=>shifts(i,f,m)',[i,fields,hide])
                    moved=[]
                    original=im.copy()
                    for idx,x,y,a,b,inv,*_ in fields:
                        hidden=any(hide&(1<<int(n)) for n in str(idx).split('+'))
                        shift=delta.get(str(idx))
                        if not hidden and not shift:continue
                        region=(x,y,x+a,y+b)
                        if not hidden:moved.append((original.crop(region),(x+shift[0],y+shift[1])))
                        im.paste('#FFFFFF' if inv else '#'+PALETTE[c],region)
                    for part,xy in moved:im.paste(part,xy)
                return im,info
            def render(row):return split(scene(row)[0],row[2])[0]
            render.scene=scene
            render.page=page
            yield render
        finally:b.close()

def split(im,c):
    base=PALETTE[c]
    rgb=Image.new('RGB',im.size,'#'+base)
    rgb.paste(im,mask=im.getchannel('A'))
    im=rgb
    if c>=4:
        mask=im.convert('L').point(lambda v:int(v<120)).convert('P')
        mask.putpalette(bytes.fromhex(base+'000000'))
        buf=io.BytesIO();mask.save(buf,'PNG',bits=1,optimize=True)
        return [buf.getvalue()]
    used={bytes(k).hex().upper() for n,k in im.getcolors(im.width*im.height) if n>=2}
    # Thin red rings may have no pure center pixel after downsampling.
    if any(n>=2 and r>196 and g<76 and b<82 for n,(r,g,b) in im.getcolors(im.width*im.height)):
        used.add('EE2D2D')
    colors=[base,'FFFFFF']+[s for s in ('EE2D2D','000000','F4EB35','FF8700','ADAFB1','359B47','2C64AD','034CA5','1C7E28') if s in used and s!=base]
    pal=Image.new('P',(1,1));pal.putpalette(bytes.fromhex(''.join(colors)))
    idx=im.quantize(palette=pal,dither=Image.Dither.NONE)
    # Do not select yellow for antialiased white on green.
    if 'F4EB35' in colors:
        yellow=colors.index('F4EB35')
        for y in range(im.height):
            for x in range(im.width):
                if idx.getpixel((x,y))==yellow:
                    r,g,b=im.getpixel((x,y))
                    if min(r,g)-b<64:idx.putpixel((x,y),int(r+g+b>=470))
    def save(mask,palette,alpha=False):
        mask.putpalette(bytes.fromhex(palette));out=io.BytesIO()
        mask.save(out,'PNG',bits=1,optimize=True,**(dict(transparency=0) if alpha else {}))
        return out.getvalue()
    primary=idx.point([int(n==1 or (n<len(colors) and colors[n]=='F4EB35')) for n in range(256)])
    result=[save(primary,colors[0]+'FFFFFF')]
    for j,color in enumerate(colors[2:],2):
        mask=idx.point([int(n==j) for n in range(256)])
        if mask.getbbox():result.append(save(mask,'000000'+color,True))
    return result

