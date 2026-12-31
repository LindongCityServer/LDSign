"""Final resource pass for LDSignDDUI. Run after fascia.inject and sign_metal.apply."""
from io import BytesIO
import json
import re
from PIL import Image

ATLAS = "textures/terrain_texture.json"
KEY = re.compile(r"ldf(?:[ghe]|i[0-9]+)")


def encode(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def png(img):
    out = BytesIO()
    kw = {"bits": 4, "transparency": 0} if img.mode == "P" else {}
    img.save(out, format="PNG", optimize=True, **kw)
    return out.getvalue()


def edges(header, start, end):
    area = header.crop((210, start, 728, end))
    result = []
    for minimum in (1, 8, 9):
        bounds = area.point(lambda v: 255 if v >= minimum else 0).getbbox()
        if not bounds:
            raise ValueError("Missing fascia line")
        result.append((210 + bounds[0], 209 + bounds[2]))
    return result


def align(header):
    # Input from fascia.models: letter.png[60:788,16:172]. No resampling of ink.
    if header.size != (728, 156):
        raise ValueError("Unexpected ldfh crop")
    zh = edges(header, 0, 111)
    en = edges(header, 111, 156)
    if zh == en:
        return header
    if zh != [(237,724),(253,724),(257,720)] or en != [(243,674),(250,674),(253,670)]:
        raise ValueError("Unknown fascia letter layout, check artwork before reflow")
    out = header.copy()
    out.paste(0, (210, 111, 728, 156))
    # Keep letter stems and internal kerning intact. Redistribute the two word spaces.
    for lo, hi, dx in [(253,342,4), (353,535,27), (545,675,50)]:
        out.paste(header.crop((lo,111,hi,156)), (lo + dx,111))
    # Match the depth of the Chinese line's left bevel and its 4px rim.
    for lo, hi, left, right in [(243,250,237,253), (250,253,253,257)]:
        strip = header.crop((lo,111,hi,156))
        out.paste(strip.resize((right-left,45),Image.Resampling.NEAREST), (left,111))
    if edges(out, 111, 156) != zh:
        raise ValueError("Unaligned fascia")
    return out


def channel_mask(header):
    alpha=header.point([0 if i<8 else 255 for i in range(256)],mode='L')
    # Coarsen the outer rim only. Never cut coloured strokes from the face.
    from PIL import ImageChops
    ink=header.point([0 if i<9 else 255 for i in range(256)],mode='L')
    rim=alpha.resize((182,39),Image.Resampling.BOX).point(lambda n:255 if n>=128 else 0)
    core=ink.resize(rim.size,Image.Resampling.BOX).point(lambda n:255 if n else 0)
    # Balance the two white margins around the original centre at x=372.
    rim.paste(0,(0,0,5,rim.height))
    return smooth_rim(ImageChops.lighter(rim,core))


def smooth_rim(mask):
    """Straighten short steps without removing ink or joining outlines."""
    filled={(x,y) for y in range(mask.height) for x in range(mask.width) if mask.getpixel((x,y))}
    ring=[(1,0),(1,1),(0,1),(-1,1),(-1,0),(-1,-1),(0,-1),(1,-1)]
    def corners(x,y):
        # Vertices with one or three occupied quadrants turn the contour.
        return sum(
            sum((i+u,j+v) in filled for u,v in ((0,0),(0,1),(1,0),(1,1)))%2
            for i in (x-1,x) for j in (y-1,y))
    # Flood only the exterior. Preserve every enclosed hole pixel for pixel.
    from PIL import ImageOps, ImageDraw
    exterior=ImageOps.expand(mask,1,0)
    ImageDraw.floodfill(exterior,(0,0),128)
    left,top,right,bottom=mask.getbbox()
    candidates={(x+dx,y+dy) for x,y in filled for dx,dy in ring[::2]
                if left<=x+dx<right and top<=y+dy<bottom
                and exterior.getpixel((x+dx+1,y+dy+1))==128}
    starts=sorted(candidates)
    for length in (1,2,3):
        for x,y in starts:
            for dx,dy in ((1,0),(0,1)):
                added=[]
                gain=0
                for step in range(length):
                    i,j=x+step*dx,y+step*dy
                    if (i,j) in filled or (i,j) not in candidates:break
                    around=[(i+u,j+v) in filled for u,v in ring]
                    # A single connected arc keeps holes and islands intact.
                    if sum(a!=b for a,b in zip(around,around[1:]+around[:1]))!=2:break
                    if not 2<=sum(around[::2])<=3:break
                    gain+=2*corners(i,j)-4
                    filled.add((i,j))
                    added.append((i,j))
                if gain<=0 or len(added)!=length:filled.difference_update(added)
                else:
                    for pt in added:mask.putpixel(pt,255)
    return mask


def mer(img, on, steel=False):
    # Shared 16-index palette. 0 clear, 1-3 steel slats, 4-7 returns,
    # 8 white rim, 9-12 blue lettering, 13-15 red logo or custom caption.
    emission = [0] * 9 + [114,114,84,48,114,84,48]
    rgb = [(0,0,255)] + [(56,0,185)]*3 + [(31,0,205)]*4 + [(0,0,224)]
    rgb += [(0,emission[i] if on else 0,215) for i in range(9,16)]
    if steel:
        # Satin stainless tubing and slightly brighter channel returns.
        rgb[1:4]=[(232,0,107)]*3
        rgb[6]=(232,0,99)
    # MER is opaque data. In particular, index zero must not inherit color alpha.
    colors=list(dict.fromkeys(rgb[i] for _,i in img.getcolors()))
    lut=bytes([colors.index(c) if c in colors else 0 for c in rgb]+[0]*240)
    indexed=Image.frombytes('P',img.size,img.tobytes().translate(lut))
    indexed.putpalette(bytes(n for c in colors for n in c))
    out=BytesIO()
    indexed.save(out,'PNG',bits=1 if len(colors)<=2 else 2 if len(colors)<=4 else 4,optimize=True)
    return out.getvalue()


def apply(bp, rp, only=None):
    """Mutate only RP, with keys relative to pack root. Return processed base names."""
    atlas = json.loads(rp[ATLAS])
    data = atlas["texture_data"]
    keys = sorted(k for k in data if KEY.fullmatch(k))
    if not {"ldfg","ldfe","ldfh"}.issubset(keys):
        raise ValueError("Missing base fascia textures")
    updates = {}
    for name in keys:
        if only is not None and name not in only:continue
        path = "textures/blocks/" + name
        if data[name]["textures"] != path:
            raise ValueError("Unexpected fascia texture path: " + name)
        raw = rp[path + ".png"]
        with Image.open(BytesIO(raw)) as original:
            if original.mode != "P" or original.info.get("transparency") != 0 or original.getextrema()[1] >= 16:
                raise ValueError("Require indexed fascia palette: " + name)
            image = align(original) if name == "ldfh" else original
            if name=='ldfg':
                image=original.copy()
                colors=image.getpalette()
                colors[3:12]=[182,187,191,201,206,210,219,223,226]
                colors[18:21]=[208,212,216]
                image.putpalette(colors)
            if name=='ldfh':
                # Shadows are now cast by the channel walls.
                # Snap only the white rim to the wall grid, retaining full-resolution ink.
                mask=channel_mask(image).resize(image.size,Image.Resampling.NEAREST)
                image=image.point([max(8,i) for i in range(256)])
                image.paste(0,mask=mask.point(lambda n:255-n))
            if image is not original:
                raw = png(image)
                updates[path + ".png"] = raw
            for on in (False, True):
                suffix = "_on" if on else ""
                tag = name + suffix
                dest = path + suffix
                if on:
                    data[tag] = dict(data[name], textures=dest)
                    updates[dest + ".png"] = raw
                updates[dest + "_mer.png"] = mer(image,on,name=='ldfg')
                updates[dest + ".texture_set.json"] = encode({
                    "format_version":"1.16.100",
                    "minecraft:texture_set":{"color":tag, "metalness_emissive_roughness":tag + "_mer"}
                })
    updates[ATLAS] = encode(atlas)
    rp.update(updates)
    return keys


def apply_files(files):
    """Adapter for city_shell.finish(files, fast=False), on both build paths."""
    rp = {k[3:]:v for k,v in files.items() if k.startswith("RP/")}
    keys = apply(None, rp)
    files.update({"RP/" + k:v for k,v in rp.items()})
    return keys
