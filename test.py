import json
import subprocess
import tempfile
import zipfile
from pathlib import Path
from pack import build, ROOT

build()
with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(ROOT/'dist/LDSign-Glyphs.mcaddon') as z:
    z.extractall(tmp)
    subprocess.run(['node','--check','BP/scripts/main.js'], cwd=tmp, check=True)
    subprocess.run(['node','--input-type=module','-e',"""
import assert from 'node:assert/strict'
import {compose} from './BP/scripts/compose.js'
import {roads} from './BP/scripts/index.js'
for(const [name,py] of Object.entries({'临东大道':'LIN DONG DA DAO','重庆路':'CHONG QING LU','音乐街':'YIN YUE JIE','长安街':'CHANG AN JIE'}))
 assert.equal(compose(name).py,py)
for(const s of ['','路','A路','龘路','一二三四五六七'])assert.ok(compose(s).error)
for(const [s] of roads)if(s.length>=2&&s.length<=6)assert.equal(compose(s).slots.length,s.length)
"""], cwd=tmp, check=True)
    (Path(tmp)/'BP/scripts/ui-test.mjs').write_bytes((ROOT/'ui-test.mjs').read_bytes())
    subprocess.run(['node','BP/scripts/ui-test.mjs'],cwd=tmp,check=True)
    models=json.loads(z.read('RP/models/entity/label.geo.json'))['minecraft:geometry']
    for axis in range(2):
        for length in range(2,7):
            slots=[models[16*(11*axis+6+2*i-length)+1]['bones'][0] for i in range(length)]
            assert all(b['rotation'][1]==-90*axis for b in slots)
            assert (slots[0]['cubes'][0]['origin'][0]>slots[-1]['cubes'][0]['origin'][0]) == bool(axis)
            for bone in slots:
                for cube in bone['cubes']:
                    face=next(iter(cube['uv'].values()))
                    assert face['uv_size']==[(-32 if axis else 32),64] and face['uv'][0]==32*(1+axis)
            for a,b in zip(slots,reversed(slots)):
                assert a['cubes'][0]['origin'][0]==b['cubes'][1]['origin'][0]
print('OK')
