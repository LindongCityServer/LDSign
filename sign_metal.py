"""Opt-in pack assembly for the LDSign hardware surfaces. No world access."""
from collections import Counter
from io import BytesIO
import json
import re

from PIL import Image

# RGB8 = metalness, emissive, roughness. Do not tint albedo or change emission.
MATTE = (0, 0, 255)
ZINC = (66, 0, 182)
ALUMINUM = (62, 0, 185)
DARK = (16, 0, 206)
RING = (22, 0, 193)
FOOT = (24, 0, 201)
COATED = (18, 0, 198)
FASTENER = (78, 0, 174)
DIR = 'RP/textures/blocks/'


def profile(key):
    if key == 'ldsy_pole':
        return 'pole'
    if key in ('ldbus_frame', 'gback'):
        return key
    if re.fullmatch(r'ldy_\d+|ldsy_(?:live(?:_ns)?|nanshuncheng|qingniannan)|custom_b?[en](?:_[ewns])?', key):
        return 'head'


def mask(group, color):
    """Entire uniform palette cells, including their gutters, belong to the same UV."""
    image = Image.new('RGB', color.size, MATTE)

    def paint(box, rgb, allowed):
        samples = color.crop(box).getcolors()
        if not samples or len(samples) != 1 or samples[0][1] not in allowed:
            raise ValueError(f'unknown hardware palette {group} {box}')
        image.paste(rgb, box)

    if group in ('head', 'pole') and color.size == (256, 136):
        # Both 256x64 printed sides, including the live glyph swatch, stay matte.
        paint((32,128,64,136), ZINC, {(144,148,152,255),(133,142,151,255)})
        if group == 'pole':
            paint((96,128,128,136), FOOT, {(215,219,221,255)})
        else:
            paint((0,128,32,136), DARK, {(96,96,96,255)})
            paint((160,128,192,136), RING, {(235,181,34,255),(219,199,150,255)})
    elif group == 'ldbus_frame' and color.size == (32, 32):
        # bus_pack.geometry: 16 swatches, each 20.625 model UV units = 2 pixels.
        for index, value, source in [
                (1, ZINC, (174,174,174)), (4, COATED, (29,119,104)),
                (9, DARK, (51,44,41)), (10, COATED, (189,70,52)),
                (11, FASTENER, (174,174,174)), (14, DARK, (51,44,41))]:
            paint((2*index,0,2*index+2,32), value, {source+(255,)})
    elif group == 'gback' and color.size == (16, 16):
        # This material is exclusively used by backs, metal cut edges and studio brackets.
        paint((0,0,16,16), ALUMINUM, {(133,136,138,255)})
    else:
        raise ValueError(f'unsupported metal texture {group} {color.size}')
    return image


def apply(files):
    """Add shared MER layers to a complete BP/RP mapping, after terrain atlas assembly."""
    atlas = json.loads(files['RP/textures/terrain_texture.json'])['texture_data']
    manifest = json.loads(files['RP/manifest.json'])
    if manifest['header']['min_engine_version'] < [1, 21, 120]:
        raise ValueError('PBR requires a compatible resource pack')
    pending, owners, maps = {}, {}, {}
    for key, spec in atlas.items():
        group = profile(key)
        if not group:
            continue
        name = spec['textures'].removeprefix('textures/blocks/')
        if not re.fullmatch('[a-z0-9_]+', name):
            raise ValueError(f'unexpected atlas path {name}')
        with Image.open(BytesIO(files[DIR+name+'.png'])) as albedo:
            image = mask(group, albedo.convert('RGBA'))
        if group not in maps:
            maps[group] = image
        elif maps[group].tobytes() != image.tobytes():
            raise ValueError('inconsistent shared mask')
        if owners.setdefault(name, group) != group:
            raise ValueError('conflicting material assignment')
        desc = dict(color=name, metalness_emissive_roughness='ldsy_'+group+'_mer')
        pending[DIR+name+'.texture_set.json'] = json.dumps(
            {'format_version':'1.16.100','minecraft:texture_set':desc}, separators=(',', ':')).encode()
    if set(maps) != {'head','pole','ldbus_frame','gback'}:
        raise ValueError('incomplete hardware atlas')
    for group, image in maps.items():
        buf = BytesIO()
        image.save(buf, 'PNG', optimize=True)
        pending[DIR+'ldsy_'+group+'_mer.png'] = buf.getvalue()
    for name, data in pending.items():
        if name in files and files[name] != data:
            raise ValueError('existing PBR layer would be lost: '+name)
    caps = manifest.setdefault('capabilities', [])
    if 'pbr' not in caps and 'raytraced' not in caps:
        caps.append('pbr')
    pending['RP/manifest.json'] = (json.dumps(manifest, ensure_ascii=False, indent=2)+'\n').encode()
    files.update(pending)
    return dict(Counter(owners.values()))
