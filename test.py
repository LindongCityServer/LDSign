import json
import subprocess
import tempfile
import zipfile
from pathlib import Path
from pack import build, ROOT

from layout import face
for name,expected in [('临东304巷','0 0 0 -3.64 -3.64 0'),('12路34','0 -9.0 0 0 -9.0')]:
    svg=face([name,'TEST 304','e'],'east_west')
    assert svg.count(' dx="')==1 and f'dx="{expected}"' in svg
assert ' dx="' not in face(['临东3巷','TEST 304','e'],'east_west')

build()
with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(ROOT/'dist/LDSign-Glyphs.mcaddon') as z:
    z.extractall(tmp)
    subprocess.run(['node','--check','BP/scripts/main.js'], cwd=tmp, check=True)
    subprocess.run(['node','--input-type=module','-e',"""
import assert from 'node:assert/strict'
import {compose} from './BP/scripts/compose.js'
import {roads} from './BP/scripts/index.js'
for(const [name,py] of Object.entries({
 '临东大街':'LINDONG DAJIE','临东路':'LINDONG LU','复兴门内大街':'FUXINGMENNEI DAJIE',
 '建业街':'JIANYE JIE','临东大马路':'LINDONG DAMALU','临东大道':'LINDONG DADAO',
 '临东巷':'LINDONG XIANG','临东304巷':'LINDONG 304 XIANG','南五马路':'NANWU MALU',
 '星河大马路':'XINGHE DAMALU','北三马路':'BEISAN MALU','青山52巷':'QINGSHAN 52 XIANG',
 '星河大道':'XINGHE DADAO','新城大街':'XINCHENG DAJIE'
}))assert.equal(compose(name).py,py)
for(const s of ['','路'.repeat(25)])assert.ok(compose(s).error)
for(const s of ['路','A路','龘路','临东'.repeat(12),'Airport Rd.'])assert.equal(compose(s).slots.length,s.length)
for(const [s] of roads)assert.equal(compose(s).slots.length,s.length)
"""], cwd=tmp, check=True)
    (Path(tmp)/'BP/scripts/ui-test.mjs').write_bytes((ROOT/'ui-test.mjs').read_bytes())
    subprocess.run(['node','BP/scripts/ui-test.mjs'],cwd=tmp,check=True)
    models=json.loads(z.read('RP/models/entity/label.geo.json'))['minecraft:geometry']
    assert len(models)==832
    for m in models:
        front,back=m['bones']
        for bone in (front,back):
            cube=bone['cubes'][0]
            side,uv=next(iter(cube['uv'].items()))
            assert uv['uv_size']==([-32,32] if side in ('east','west') else [32,32])
            assert 0<=uv['uv'][0]+uv['uv_size'][0]<=m['description']['texture_width']
    from layout import fit
    assert fit('南五马路','roadName')==(9,1)
    assert fit('路'*24,'roadName')==(0,.228)
    assert fit('W'*32,'roadNamePinyin')==(0,.634)
    categories=json.loads(z.read('BP/item_catalog/crafting_item_catalog.json'))['minecraft:crafting_items_catalog']['categories']
    group,*guides=categories[0]['groups']
    assert len(guides)==3
    from gb_render import MENU
    ids=set()
    for catalog in guides:
        for item in catalog['items']:
            path='BP/items/'+item.split(':')[1]+'.json'
            data=json.loads(z.read(path))['minecraft:item']
            assert data['description']['identifier']==item
            assert data['description']['menu_category']['group']==catalog['group_identifier']['name']
            assert data['components']['minecraft:block_placer']['block']=='ldsy:gb0'
            ids.add(item)
    aliases={'ldsy:guide_'+i for i in ('9','10','11','37')}
    assert len(MENU)==58 and len(ids)==54
    assert 'ldsy:guide_6' in ids and 'ldsy:guide_41' in ids and ids.isdisjoint(aliases)
    for old in aliases:
        data=json.loads(z.read('BP/items/'+old.split(':')[1]+'.json'))['minecraft:item']
        assert data['description']['identifier']==old and 'menu_category' not in data['description']
    visible=set()
    for n in z.namelist():
        if n.endswith('.png'):assert z.read(n)[25]==3,n
        if n.startswith('BP/blocks/'):
            desc=json.loads(z.read(n))['minecraft:block']['description']
            menu=desc['menu_category']
            if menu['category']!='none':
                assert menu['group']==group['group_identifier']['name']
                visible.add(desc['identifier'])
    assert visible==set(group['items'])=={'ldsy:bus0_0','ldsy:pole','ldsy:custom_e','ldsy:custom_n','ldsy:custom_be'}
    from PIL import Image
    from layout import dim
    from freeze import COLORS,AXES
    from PIL.ImageColor import getrgb
    paths={f'ldy_{i}':a for i,(_,_,a,*_) in enumerate(json.loads((ROOT/'order.json').read_bytes()))}
    paths.update({'custom_'+a:a for a in AXES},nanshuncheng='e',qingniannan='n')
    # Arrow tips at y=22 differ from the narrower circular end marker.
    for a in AXES:
        front='sn' if a.endswith('n') else 'ew'
        for end in front:
            k=f'custom_{a}_{end}'
            paths[k]=a
            im=Image.open(Path(tmp)/f'RP/textures/blocks/{k}.png').convert('RGB')
            for y,order in [(22,front),(86,front[::-1])]:
                for x,direction in [(13,order[0]),(242,order[1])]:
                    assert (im.getpixel((x,y))[0]<150)==(direction==end),(k,x,y)
    for k,a in paths.items():
        im=Image.open(Path(tmp)/f'RP/textures/blocks/{k}.png').convert('RGB')
        # Fixed base signs use the 5-step ramp. Check the visible ink on both sides.
        if k.startswith('ldy_') and int(k[4:])<160:
            indexed=Image.open(Path(tmp)/f'RP/textures/blocks/{k}.png')
            for y in (0,64):
                for top,bottom,bg in [(2,42,0),(46,63,4)]:
                    line=indexed.crop((38,y+top,218,y+bottom))
                    ink=line.point(lambda v:255 if abs(v-bg)>=2 else 0).getbbox()
                    assert ink and abs(ink[0]+ink[2]-180)<=1,(k,y,top,ink)
        for y in (0,64):
            for x in (9,217):
                marker=im.crop((x,y+46,x+30,y+64)).getchannel('R').point(lambda v:255 if v<130 else 0)
                rect=marker.getbbox()
                assert rect and rect[3]==13 and rect[1]<=3,(k,x,y,rect)
        color=getrgb(dim(COLORS[AXES.index(a)]))
        # The 4x resampling kernel also covers the sharp color/white transition.
        scale=4
        strip=Image.new('RGB',(1,64*scale),color)
        strip.paste((235,235,235),(0,44*scale,1,64*scale))
        strip=strip.resize((1,64),Image.Resampling.LANCZOS)
        for y in [0,64]:
            assert all(im.getpixel((x,y))==color for x in range(256)),k
            for j in range(64):
                for x in (0,255):
                    assert max(abs(c-d) for c,d in zip(im.getpixel((x,y+j)),strip.getpixel((0,j))))<=30,(k,j)
        assert im.getpixel((8,132))==(96,96,96)
        assert im.getpixel((40,132))==(144,148,152)
    for key in ('head','live'):
        cubes=json.loads(z.read(f'RP/models/blocks/{key}.geo.json'))['minecraft:geometry'][0]['bones'][0]['cubes']
        for i,cube in enumerate(cubes[:7]):
            assert all(face['uv']==([168,130] if i in (1,2) else [40,130]) for face in cube['uv'].values())
    print('OK',len(paths),'borderless textures')
