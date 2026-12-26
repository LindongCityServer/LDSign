"""Exercise the entire GB compiler using temporary state, including reuse and UV coverage."""
from tempfile import TemporaryDirectory
from pathlib import Path
from urllib.parse import quote
import io,json
from PIL import Image
import gb_pack as gb
from gb_render import GRIDS, MENU, example
from unittest.mock import patch

def verify_center_mounts():
    """Keep the old slot addresses, even when a full panel now uses one carrier."""
    catalog={'minecraft:crafting_items_catalog':{'categories':[{'groups':[]}]}}
    files={'BP/item_catalog/crafting_item_catalog.json':json.dumps(catalog).encode(),
           'RP/texts/zh_CN.lang':b'', 'RP/texts/en_US.lang':b''}
    files['RP/entity/label.entity.json']=json.dumps({'minecraft:client_entity':{'description':{'textures':{'p0':'test'}}}}).encode()
    with patch.object(gb,'preview'):
        gb.inject(files,{})
    models={m['description']['identifier']:m['bones'][0]['cubes']
            for m in json.loads(files['RP/models/blocks/gb.geo.json'])['minecraft:geometry']}
    slots={}
    for name,raw in files.items():
        if not name.startswith('BP/blocks/gb'):continue
        block=json.loads(raw)['minecraft:block']
        values=block['description']['states']['ldsy:slot']
        for slot in values:
            c=block['components']
            for p in block.get('permutations',[]):
                if p['condition'].endswith('== '+str(slot)):c={**c,**p['components']}
            slots[16*int(name.split('gb')[1].split('.')[0])+slot]=c
    rows=gb.load()
    for j,start,end in gb.offsets(rows):
        (i,_,_,d,r),_=rows[j]
        (w,h),tiles=GRIDS[MENU[i][2]]
        if w*h>3:continue
        assert len(gb.tiles_for(w,h,tiles))==1
        assert not any(k in slots for k in range(start+1,end))
        c=slots[start]
        t=c['minecraft:transformation']
        assert 'scale' not in t and t['rotation']==[0,[0,90,180,-90][d],0]
        cubes=models[c['minecraft:geometry']][1:]
        for axis,center in [(0,0),(1,8)]:
            low=min(q['origin'][axis] for q in cubes)
            high=max(q['origin'][axis]+q['size'][axis] for q in cubes)
            assert high-low<=30.0001 and abs((low+high)/2-center)<.26,(i,axis,low,high)
        assert max(q['origin'][2]+q['size'][2] for q in cubes)==16-(.625 if r==1 else r)

def verify():
    for (w,h),tiles in GRIDS.values():
        pixels=set()
        for tile in tiles:
            u,v,a,b=tile['uv64']
            x,y=tile['anchor']
            left,bottom=tile['origin16']
            assert x*64+4*(left+8)==u and 64*h-(y*64+4*bottom+b)==v
            assert -16<=left and left+a//4<=16 and -8<=bottom and bottom+b//4<=24
            for r in (.625,2,3,8):
                cubes=gb.cubes(tile,w,h,16-r-.75)
                assert cubes[0]['origin'][2]==7 and cubes[0]['uv']['north']['material_instance']=='pin'
                for cube in cubes[1:]:
                    assert cube['origin'][2]+cube['size'][2]==16-r and cube['size'][2]==.75
            for i in range(u,u+a):
                for j in range(v,v+b):
                    assert (i,j) not in pixels
                    pixels.add((i,j))
        assert len(pixels)==w*h*4096
    with TemporaryDirectory() as tmp,patch.object(gb,'CACHE',Path(tmp)),patch.object(gb,'INDEX',Path(tmp)/'index.json'):
        examples=list(map(example,MENU))
        extra=[example('AJ')[:3]+[d,r] for d,r in [(1,2),(2,3),(3,8)]]
        log=Path(tmp)/'log'
        log.write_text('WARN LDSIGN_GB '+quote(json.dumps(examples[0]))+'\n','utf8')
        assert list(gb.requests(log))==examples[:1]
        gb.compile_rows(examples+extra+examples[:1])
        rows=gb.load()
        assert gb.entries(rows)==examples+extra
        keys={key for _,key in rows}
        assert len(keys)<=len(examples)
        assert len({k for r,k in rows if r[0]=='AJ'})==1
        for row,k in rows:
            boards,hashes=json.loads((Path(tmp)/(k+'.json')).read_bytes())
            if row[0] in ('42','43','44','45','46','47','48','49','50','51','LD'):
                if row[0]=='LD':assert len(boards)==2 and boards[0][3]<boards[1][1]
                else:assert len(boards)==1 and boards[0][1]>=64
            for name in hashes:
                assert (Path(tmp)/(name+'.png')).read_bytes()[24:26]==bytes([1,3])
            raw=(Path(tmp)/(hashes[0]+'.png')).read_bytes()
            im=Image.open(io.BytesIO(raw))
            assert im.size==tuple(64*x for x in GRIDS[MENU[row[0]][2]][0])
            assert raw[24:26]==bytes([1,3]) and len(im.getpalette())==6
            assert len(im.getcolors())==2
        verify_center_mounts()
        before=gb.INDEX.read_bytes()
        with patch.object(gb,'browser',side_effect=AssertionError):gb.compile_rows(examples)
        assert gb.INDEX.read_bytes()==before
        from bus_refs import GuideScan
        scan=GuideScan();scan.complete=True
        scan.slots.add(1)
        gb.reconcile(scan,log)
        assert gb.current(gb.load())[0]==[0]
        scan.slots.clear()
        gb.reconcile(scan,log)
        assert gb.current(gb.load())[0]==[] and not list(Path(tmp).glob('*.png'))
        scan.anchors.add((1,2,3))
        scan.actors.append(((1,2,3),examples[0]))
        gb.reconcile(scan,log)
        assert gb.current(gb.load())[0]==[0] and gb.INDEX.read_bytes()==before
        print('GB OK',len(examples),'templates',len(keys),'textures',len(GRIDS),'sizes')
if __name__=='__main__':verify()
