"""Static text boxes derived from the same designs.json used by the item catalogue."""
from pathlib import Path
import json,zipfile
from functools import lru_cache

def expand(slots,sheet,boards):
    """Grow into plain space. Stop at arrows, borders and adjacent fields."""
    out=[]
    pixels=sheet.load()
    for j,(x,y,w,h,inv) in enumerate(slots):
        limits=next((b for b in boards if b[0]<=x and b[2]>=x+w and b[1]<=y and b[3]>=y+h),None)
        if not limits:
            out.append((x,y,w,h,inv));continue
        lo,hi=limits[0]+6,limits[2]-6
        for n,(a,b,l,t,_) in enumerate(slots):
            if n==j or b+t<=y or b>=y+h:continue
            if a+l<=x:lo=max(lo,(x+a+l+1)//2+1)
            if a>=x+w:hi=min(hi,(x+w+a)//2-1)
        def clear(a):return all(pixels[a,b]==int(bool(inv)) for b in range(y,y+h))
        l=x;r=x+w
        while l>lo and clear(l-1):l-=1
        while r<hi and clear(r):r+=1
        grow=max(0,min(x-l,r-x-w)-2)
        out.append((x-grow,y,w+2*grow,h,inv))
    return out

@lru_cache(maxsize=1)
def catalog():
    with zipfile.ZipFile(Path(__file__).parent/'gb/plates.zip') as z:
        from gb_fit import assets
        tables,layouts,extra=assets()
        import io
        from PIL import Image
        sheets={h[0]:Image.open(io.BytesIO(extra.get(h[0]) or z.read(h[0]+'.png'))) for _,choices in tables.values() for _,h,_ in choices.values()}
    keys={};items=[];groups={}
    for i,(axes,choices) in tables.items():
        ids={}
        for choice,(layout,images,fields) in choices.items():
            design=len(items)
            ids[choice]=[design,design]
            items.append(fields)
            if i in ('LD','1','5'):continue
            slots=[]
            for index,x,y,w,h,inv,*_ in fields:
                if (i=='7' and index in (1,2)) or (i in ('AJ','AJ2') and index==2):
                    top=(h+1)//2
                    slots.extend([(x,y,w,top,inv),(x,y+top,w,h-top,inv)])
                else:slots.append((x,y,w,h,inv))
            grown=expand(slots,sheets[images[0]],layouts[layout][2])
            # Reserve the arrow gap even for very long bilingual names.
            slots=[slots[0],(54,39,119,17,0),*slots[2:]] if i=='AJ' else slots if i=='AJ2' else grown
            assert len(slots)<=9
            groups.setdefault(tuple(slots),[]).append(design)
        keys[i]=[axes,ids]
    return keys,items,groups,tables,layouts

def fields(pre,plane,word,bits):
    # Each field references one rectangle in the template. Only changed or
    # hidden fields clear the original stencil. Reflow shifts the new glyphs.
    def emit(s):pre.append('v.multi ? {'+s+'};')
    for j in range(9):
        emit(f'v.mx{j}=0;v.my{j}=0;v.mw{j}=1;v.mh{j}=1;v.rev{j}=0;')
    for slots,ids in catalog()[2].items():
        if not slots:continue
        cond=' || '.join('v.i=='+str(i) for i in ids)
        for a in range(0,len(slots),4):
            assignments=''
            for j,(x,y,w,h,inv) in enumerate(slots[a:a+4],a):
                assignments+=f'v.mx{j}={x+w/2};v.my{j}={y+h/2};v.mw{j}={w};v.mh{j}={h};v.rev{j}={inv};'
            pre.append('v.multi && ('+cond+') ? {'+assignments+'};')
    # White single-line signs reuse the blue stencil and the spare brown
    # ink code on this design. Reverse mode 2 clears to white and writes black.
    single=catalog()[0]['6'][1]['0'][0]
    emit(f'v.i=={single} && v.ink==2 ? {{v.rev0=2;}};')
    for j in range(9):
        u=word(j//3*2);v=word(j//3*2+1)
        tag=[bits(u,0,65536),bits(u,16,256)+'+256*'+bits(v,0,256),bits(v,8,65536)][j%3]
        last='0' if j==0 else f'v.end{j-1}'
        emit(f'v.tag{j}={tag};v.a{j}=math.max(0,math.mod(v.tag{j},64)-1);v.end{j}={last}+v.a{j};')
        emit(f'v.tag{j}>0 ? {{v.off{j}='+bits(f'v.tag{j}',6,256)+f'-128;v.dx{j}='+bits(f'v.tag{j}',14,2)+f'*v.off{j};v.y{j}=v.my{j}+v.off{j}-v.dx{j};'
             f'v.step{j}=math.min(v.mw{j}/math.max(1,v.a{j}),v.mh{j}*(v.tag{j}>=32768?0.76:1.12));'
             f'v.start{j}=v.mx{j}+v.dx{j}-v.step{j}*({last}+v.a{j}*0.5-0.5);'
             f'v.sw{j}=math.max(1,math.floor(v.step{j}*(v.tag{j}>=32768?0.94:0.96)+0.5));v.sh{j}=v.mh{j};}};')
        visible=f'v.tag{j}>0'
        if j in (4,5):visible+=f" && v.i!={catalog()[0]['AJ2'][1]['0'][0]}"
        plane('wipe'+str(j),f'v.mx{j}',f'v.my{j}',f'v.mw{j}',f'v.mh{j}','.1875',visible,
              f'Array.bg[v.rev{j}>0?4:v.ink]',arr=dict(textures={'Array.bg':['Texture.bg'+str(k) for k in [0,1,2,3,5]]}),uvsize=(8,8,1,1))
    # AJ2 shares existing glyph slots. Two runs of a label use the same
    # metrics, centred independently on x=160. Reserve a whole pixel gutter.
    aj=catalog()[0]['AJ2'][1]['0'][0]
    for j in (0,1,4,5):
        first=j%4
        more=first+4
        maximum,compact,ratio=(17,11,1.72) if first else (46,26,1.03)
        height,short=(26,18) if first else (44,25)
        emit(f'v.i=={aj} && v.a{j}>0 ? {{'
             f'v.step{j}=math.min(v.a{more}>0?{compact}:{maximum},160/math.max(v.a{first},v.a{more}));'
             f'v.sw{j}=math.max(1,math.min(math.floor(v.step{j})-1,math.floor(v.step{j}*.94)));'
             f'v.sh{j}=math.min(v.a{more}>0?{short}:{height},math.floor(v.sw{j}*{ratio}+.5));'
             f'v.start{j}=160-v.step{j}*(v.end{j}-.5*v.a{j}-.5);}};')
    emit('v.end9=v.end8;')
    for j in range(46):
        flag=bits("q.property('ldsy:body')",10+j,2) if j<14 else bits("q.property('ldsy:radius')",5+j-14,2) if j<33 else bits("q.property('ldsy:art')",9+j-33,2)
        code=bits(word(6+j//2),j%2*12,4096)+'+4096*'+flag
        emit(f'v.han{j}={j}<v.end9?({code}):0;')

def compose(row,overlay):
    """Full-resolution stencil and spot inks, with no second font rasterization."""
    from PIL import Image,ImageDraw
    import io
    i,values,c=row[:3]
    tables,layouts=catalog()[3:]
    axes,choices=tables[i]
    white=i=='6' and c==5
    key='/'.join(['0' if white else str(c)]+[values[n] for n in axes])
    if key not in choices:raise ValueError('Unknown guide variant: '+i)
    layout,hashes,_=choices[key]
    from gb_fit import assets
    overrides=assets()[2]
    with zipfile.ZipFile(Path(__file__).parent/'gb/plates.zip') as z:
        layers=[Image.open(io.BytesIO(overrides.get(k) or z.read(k+'.png'))) for k in hashes]
    if white:layers[0].putpalette(bytes.fromhex('FFFFFF000000'))
    plate=layers[0].convert('RGBA')
    for extra in layers[1:]:plate.alpha_composite(extra.convert("RGBA"))
    plate.alpha_composite(overlay)
    alpha=Image.new('L',plate.size)
    pen=ImageDraw.Draw(alpha)
    for x,y,r,b,corner in layouts[layout][2]:
        # Only the alpha bounds and inset of the first row are read by planes().
        pen.rectangle((x,y,r-1,b-1),fill=255)
        inset=round(corner/1.5)
        if inset:
            for line in (y,b-1):
                pen.line((x,line,x+inset-1,line),fill=0)
                pen.line((r-inset,line,r-1,line),fill=0)
    plate.putalpha(alpha)
    return plate
