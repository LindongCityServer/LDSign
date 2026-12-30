"""Optional, build-time only. Repack the original LDSign live glyphs in a file map."""
from hashlib import sha256
from io import BytesIO
from itertools import product
import json

from PIL import Image

MODEL = 'RP/models/blocks/live.geo.json'
BLOCKS = ('BP/blocks/live.json', 'BP/blocks/live_ns.json')
SOURCE = 'cd7afce929ca4fedeacb59381903af5bb9b03cb9524ecb6cfa6ca9f383c723c8'
UV = {side: {'uv': [4, 70], 'uv_size': [2, 2]} for side in ('north', 'south')}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def masks(cubes):
    """One grid per depth. Compare the rear in its own reading direction."""
    sides = {0.7: set(), -0.78: set()}
    for cube in cubes:
        require(set(cube) == {'origin', 'size', 'uv'} and cube['uv'] == UV, 'unexpected face')
        x, y, z = cube['origin']
        w, h, depth = cube['size']
        i, j = round(x / .32), round((y - 9.05) / .32)
        a, b = round(w / .32), round(h / .32)
        expected = (.32*i, 9.05 + .32*j, .32*a, .32*b)
        require(z in sides and depth == .08 and min(a, b) > 0 and
                all(abs(u-v) < 1e-9 for u, v in zip(expected, (x, y, w, h))), 'off grid')
        for col, row in product(range(i, i+a), range(j, j+b)):
            key = (col if z > 0 else -col-1, row)
            require(key not in sides[z], 'overlapping glyph cells')
            sides[z].add(key)
    require(sides[.7] == sides[-.78], 'asymmetric layers')
    return sides[.7]


def components(mask):
    todo = set(mask)
    while todo:
        start = min(todo)
        todo.remove(start)
        group, stack = {start}, [start]
        while stack:
            x, y = stack.pop()
            for p in ((x-1, y), (x+1, y), (x, y-1), (x, y+1)):
                if p in todo:
                    todo.remove(p)
                    group.add(p)
                    stack.append(p)
        yield group


def rectangles(group, sx, sy, vertical):
    todo = set(group)
    result = []
    while todo:
        x, y = min(todo, key=lambda p: (sx*p[0], sy*p[1]))
        dx, dy = (0, sy) if vertical else (sx, 0)
        ex, ey = sx-dx, sy-dy
        a = b = 1
        while (x+a*dx, y+a*dy) in todo:
            a += 1
        while all((x+k*dx+b*ex, y+k*dy+b*ey) in todo for k in range(a)):
            b += 1
        w, h = (b, a) if vertical else (a, b)
        left, bottom = min(x, x+sx*(w-1)), min(y, y+sy*(h-1))
        todo.difference_update(product(range(left, left+w), range(bottom, bottom+h)))
        result.append((left, bottom, w, h))
    return result


def merge(cubes):
    coverage = masks(cubes)
    out = []
    for group in components(coverage):
        options = (rectangles(group, *args) for args in product((1, -1), (1, -1), (False, True)))
        for x, y, w, h in min(options, key=len):
            for col, z in ((x, .70), (-x-w, -.78)):
                out.append(dict(origin=[round(.32*col, 2), round(9.05+.32*y, 2), z],
                                size=[round(.32*w, 2), round(.32*h, 2), .08], uv=UV))
    require(masks(out) == coverage, 'glyph coverage changed')
    return out if len(out) < len(cubes) else cubes


def apply(files):
    """Call after atlas assembly. Return per-bone cube counts. Only replace MODEL on success."""
    require(sha256(files[MODEL]).hexdigest() == SOURCE, 'unsupported live geometry')
    atlas = json.loads(files['RP/textures/terrain_texture.json'])['texture_data']
    for path in BLOCKS:
        block = json.loads(files[path])['minecraft:block']
        c = block['components']
        require(not block.get('permutations') and
                c['minecraft:geometry']['identifier'] == 'geometry.ldsy_live', 'unexpected block')
        mat = c['minecraft:material_instances']
        require(set(mat) == {'*'} and mat['*']['render_method'] == 'opaque', 'unexpected material')
        texture = atlas[mat['*']['texture']]['textures']
        with Image.open(BytesIO(files['RP/' + texture + '.png'])) as im:
            require(im.size == (256, 136) and
                    im.convert('RGBA').crop((3, 69, 7, 73)).getcolors() == [(16, (255,)*4)],
                    'nonuniform glyph swatch')
    doc = json.loads(files[MODEL])
    counts = {}
    for bone in doc['minecraft:geometry'][0]['bones']:
        if bone['name'] == 'main':
            continue
        # _2 carries the common strokes. Never combine masks across bones.
        old = bone['cubes']
        bone['cubes'] = merge(old)
        counts[bone['name']] = [len(old), len(bone['cubes'])]
    files[MODEL] = json.dumps(doc, separators=(',', ':')).encode()
    return counts
