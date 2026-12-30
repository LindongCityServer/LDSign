"""Align stencil edges and shared preview plates in the 64 px/block grid."""
from functools import lru_cache
from pathlib import Path
from PIL import Image
import hashlib,io,json,zipfile

def fitted(i,w,h,board):
    x,y,r,b,k=board
    if i in ('LD','1','F','5'):return board
    if i=='68':return [x,21,r,43,k]
    if i=='26':return [x,5,r,59,k]
    if w*h<=3*4096:return board
    # The upper 64 px on exit layouts belong to a separate item.
    origin=64 if i.isdigit() and 42<=int(i)<=51 else 0
    if (x and r==w-x) or i in ('48','50'):
        cut=56 if x>=56 else 13 if x>=13 else 0
        return [cut,y,w-cut-(cut==13),b,k]
    if y>origin+2:
        cut=17 if y-origin>=17 else 0
        return [x,origin+cut,r,h-cut,k]
    return board

def extend(im,i,source,target):
    # Copy only the outer rails. Duplicate an empty scanline inside the rail
    # and let the existing corners travel with it. No scaling of the artwork.
    x,y,r,b,k=source
    a,t,c,d,_=target
    vertical=x==a and r==c
    region=im.crop((x,y,r,b))
    if not vertical:region=region.transpose(Image.Transpose.TRANSPOSE)
    top,end=(y-t,d-b) if vertical else (x-a,c-r)
    assert min(top,end)>=0
    width,height=region.size
    edge={'4':13,'68':3,'26':5,'49':4,'51':5,'39':5,'48':6,'24':3}.get(i,min(9,max(5,k-2)))
    def grow(pic,n):
        if not n:return pic
        w,h=pic.size
        out=pic.crop((0,0,w,h+n))
        out.paste(pic,(0,n))
        # At the corners take the sample past the end of the curve.
        corner=min(w//4,k+1)
        for l,u,count in ((0,corner,k+2),(corner,w-corner,edge),(w-corner,w,k+2)):
            count=min(count,h//2)
            out.paste(pic.crop((l,0,u,count)),(l,0))
            out.paste(pic.crop((l,count,u,count+1)).resize((u-l,n),Image.Resampling.NEAREST),(l,count))
        return out
    flip=Image.Transpose.FLIP_TOP_BOTTOM
    region=grow(grow(region,top).transpose(flip),end).transpose(flip)
    if not vertical:region=region.transpose(Image.Transpose.TRANSPOSE)
    im.paste(region,(a,t))

@lru_cache(maxsize=1)
def assets():
    with zipfile.ZipFile(Path(__file__).parent/'gb/plates.zip') as z:
        tables,layouts,_=json.loads(z.read('designs.json'))
        originals=list(layouts)
        extra={}
        for i,(_,choices) in tables.items():
            for entry in choices.values():
                layout,images,boxes=entry
                w,h,boards=originals[layout]
                new=[fitted(i,w,h,v) for v in boards]
                if new==boards and i!='AJ':continue
                if i=='AJ':
                    # Move the compass with its arrow, keeping both road-name lines fixed.
                    boxes[2][1]-=13
                # Preserve immutable masters, including reused colour masks.
                adjusted=[]
                for name in images:
                    im=Image.open(io.BytesIO(z.read(name+'.png')))
                    if i=='AJ':
                        arrow=im.crop((27,14,54,50))
                        im.paste(0,(27,14,54,50))
                        im.paste(arrow,(14,14))
                    for before,after in zip(boards,new):
                        if before!=after:extend(im,i,before,after)
                    buf=io.BytesIO()
                    im.save(buf,'PNG',bits=1,optimize=True)
                    raw=buf.getvalue()
                    token='rail'+hashlib.sha256(raw).hexdigest()[:20]
                    extra[token]=raw
                    adjusted.append(token)
                item=[w,h,new]
                if item not in layouts:layouts.append(item)
                entry[0]=layouts.index(item)
                entry[1]=adjusted
        # AJ2 uses four 64 px columns. Both label rows centre on x=160,
        # the compass on x=40. Keep [64,80) clear even with long names.
        from PIL import ImageDraw
        src=Image.open(io.BytesIO(extra[tables['AJ'][1]['0'][1][0]]))
        face=Image.new('P',(256,128))
        face.putpalette(src.getpalette())
        pen=ImageDraw.Draw(face)
        pen.rounded_rectangle((2,2,253,125),radius=9,outline=1,width=2)
        pen.polygon([(39,22),(40,22),(63,48),(63,67),(52,56),(52,105),
                     (27,105),(27,56),(16,67),(16,48)],fill=1)
        fields=[[0,80,22,160,44,0],[1,80,78,160,28,0],[2,29,44,22,56,1]]
        # Do not crop the old 3x1 shaft: its left edge leaks into the compass.
        from gb_studio import glyph
        from gb_render import MENU
        def line(text,cx,cy,step,w,h,ink):
            for k,ch in enumerate(text):
                if ch==' ':continue
                x=int(cx+(k-(len(text)-1)/2)*step-w/2+.5)
                y=cy-h//2
                mask=glyph(ch).resize((w,h),Image.Resampling.NEAREST)
                face.paste(ink,(x,y,x+w,y+h),mask)
        cn,en,heading=[f[1] for f in MENU['AJ2'][3]]
        line(cn,160,44,46,43,44,1)
        line(en,160,92,17,15,26,1)
        line(heading,40,58,22,20,28,0)
        line(dict(东='E',南='S',西='W',北='N')[heading],40,86,22,19,28,0)
        buf=io.BytesIO()
        face.save(buf,'PNG',bits=1,optimize=True)
        extra['aj2']=buf.getvalue()
        tables['AJ2']=[[],{'0':[len(layouts),['aj2'],fields]}]
        layouts.append([256,128,[[0,0,256,128,10]]])
        return tables,layouts,extra
