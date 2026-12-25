"""Deterministic PNG palette encoding. Keep the hardware strip exact."""
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageChops, ImageStat

def indexed(raw):
    im=Image.open(BytesIO(raw))
    if im.mode=='P':return raw
    dst=BytesIO()
    if im.mode=='RGBA':
        colors=im.getcolors(256)
        if not colors:return raw
        table=[c for _,c in colors]
        palette=Image.new('P',im.size)
        lookup={c:i for i,c in enumerate(table)}
        palette.putdata([lookup[c] for c in im.get_flattened_data()])
        palette.putpalette(bytes(v for c in table for v in c[:3]))
        palette.info['transparency']=bytes(c[3] for c in table)
    else:
        im=im.convert('RGB')
        if im.getcolors(256):
            palette=im.quantize(256,dither=Image.Dither.NONE)
        else:
            fixed=list(dict.fromkeys(list(im.crop((0,128,256,136)).get_flattened_data())+[im.getpixel((8,6)),(235,235,235)]))
            keep=256-len(fixed)
            seed=im.quantize(keep,dither=Image.Dither.NONE)
            colors=seed.getpalette()[:keep*3]+[v for c in fixed for v in c]
            seed.putpalette(colors)
            # Use original median-cut indices. Pillow's palette lookup rounds
            # close colours together, which can tint flat backgrounds.
            palette=seed
            for slot,c in enumerate(fixed):
                if c in [im.getpixel((8,6)),(235,235,235)]:
                    mask=ImageChops.difference(im,Image.new('RGB',im.size,c))
                    r,g,b=mask.split()
                    mask=ImageChops.lighter(ImageChops.lighter(r,g),b).point(lambda v:0 if v else 255)
                    palette.paste(keep+slot,(0,0,*im.size),mask)
            for y in range(128,136):
                for x in range(256):palette.putpixel((x,y),keep+fixed.index(im.getpixel((x,y))))
    palette.save(dst,'PNG',optimize=True)
    return dst.getvalue()

def optimize(path):
    path.write_bytes(indexed(path.read_bytes()))

if __name__=='__main__':
    total=after=exact=0
    peak=0
    for p in Path('assets/RP/textures').rglob('*.png'):
        if p.name.startswith('page'):continue
        raw=p.read_bytes()
        result=indexed(raw)
        a,b=[Image.open(BytesIO(v)).convert('RGBA') for v in [raw,result]]
        if a.tobytes()==b.tobytes():exact+=1
        else:
            assert a.crop((0,128,256,136)).tobytes()==b.crop((0,128,256,136)).tobytes()
            peak=max(peak,max(ImageStat.Stat(ImageChops.difference(a,b)).rms))
        total+=len(raw)
        after+=len(result)
        p.write_bytes(result)
    print(total,after,exact,peak)


def sign_png(raw):
    # 9 coverage levels including the base and shared white, 7 hardware colors.
    im=Image.open(BytesIO(raw)).convert('RGB')
    base=im.getpixel((8,6))
    ramp=[tuple(round((v*(8-i)+235*i)/8) for v in base) for i in range(9)]
    ref=Image.new('P',(1,1))
    ref.putpalette(bytes(v for c in ramp for v in c))
    out=Image.new('P',im.size)
    colors=ramp+[im.getpixel((32*i,132)) for i in range(7)]
    out.putpalette(bytes(v for c in colors for v in c))
    face=im.crop((0,0,256,128)).quantize(palette=ref,dither=Image.Dither.NONE)
    out.paste(face,(0,0))
    for i in range(8):
        out.paste(9+i if i<7 else 8,(32*i,128,32*i+32,136))
    dst=BytesIO()
    out.save(dst,'PNG',bits=4,optimize=True)
    return dst.getvalue()
