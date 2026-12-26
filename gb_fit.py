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
                    boxes[2][1]-=9
                # Preserve immutable masters, including reused colour masks.
                adjusted=[]
                for name in images:
                    im=Image.open(io.BytesIO(z.read(name+'.png')))
                    if i=='AJ':
                        arrow=im.crop((27,14,54,50))
                        im.paste(0,(27,14,54,50))
                        im.paste(arrow,(18,14))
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
        # Taller bilingual face has its own frame and arrow. Reuse just the
        # default ink from the original master. Edited fields use live glyphs.
        from PIL import ImageDraw
        src=Image.open(io.BytesIO(extra[tables['AJ'][1]['0'][1][0]]))
        face=Image.new('P',(192,128))
        face.putpalette(src.getpalette())
        pen=ImageDraw.Draw(face)
        pen.rounded_rectangle((2,2,189,125),radius=9,outline=1,width=3)
        pen.polygon([(34,23),(57,49),(57,68),(46,57),(46,103),
                     (22,103),(22,57),(11,68),(11,49)],fill=1)
        fields=[[0,68,24,112,42,0],[1,68,78,112,25,0],[2,24,46,21,54,1]]
        for (_,x,y,w,h,_),box in zip(fields,[(54,9,174,37),(55,39,172,56),(25,20,37,49)]):
            crop=src.crop(box)
            if x==68:
                crop=crop.crop(crop.getbbox())
                scale=min(w/crop.width,h/crop.height)
                size=(round(crop.width*scale),round(crop.height*scale))
            else:size=(w,h)
            face.paste(crop.resize(size,Image.Resampling.NEAREST),(x+(w-size[0])//2,y+(h-size[1])//2))
        buf=io.BytesIO()
        face.save(buf,'PNG',bits=1,optimize=True)
        extra['aj2']=buf.getvalue()
        tables['AJ2']=[[],{'0':[len(layouts),['aj2'],fields]}]
        layouts.append([192,128,[[0,0,192,128,10]]])
        return tables,layouts,extra

