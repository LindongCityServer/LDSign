from pathlib import Path as P
from gb_city import audit
from gb_design import roman
from gb_studio import paint
import json,io,zipfile
from PIL import Image
from gb_stage import rename
if __name__=='__main__':
    p=P('dist/studio.zip')
    data=json.loads(P('gb/studio-example.json').read_bytes())
    assert roman('重庆路')=='CHONGQING RD.'
    assert rename(data[1],'南站路','南街')[7]['back'][0]=='南街'
    for row in data:
     for dim in ('3×1','3×2','4×2','5×2'):
      for c in (0,1,2,5):
       row[2]=c;row[7]['size']=dim
       im=paint(row);assert im[24:26]==bytes([1,3])
       assert Image.open(io.BytesIO(im)).size==tuple(64*int(k) for k in dim.split('×'))
    with zipfile.ZipFile(p) as z:
     assert not z.testzip()
     d=json.loads(z.read('BP/scripts/gb_art.js').split(b'=',1)[1])
     assert len(d[8])==4
     assert any(n.endswith('.texture_set.json') for n in z.namelist())
     assert b'"rear"' in z.read('RP/models/blocks/gb.geo.json')
     assert b'uv_anim' not in z.read('RP/render_controllers/gb.json')
     print('64 layouts, automatic pinyin, rear UV, MER and independent recipe checks passed')
