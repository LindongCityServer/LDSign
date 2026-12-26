from gb_render import browser,D,MENU
from PIL import Image
from pathlib import Path
import json,io,base64
def atlas():
    g=json.loads((D.parent/'glyphs.json').read_bytes())
    names=''.join(v[1] for a in MENU.values() for v in a[3])
    words=''.join(dict.fromkeys(''.join(map(chr,range(32,127)))+''.join(r[0] for r in g)+names+'凌州大道临东爱景街（）·—、'))
    with browser() as render:
        png,keys,ratios,metrics=render.page.evaluate('words=>gbLetters(words)',words)
        more,other,values,_=render.page.evaluate('known=>moreGB(known)',keys[0])
    if len(other[0])>4095:raise ValueError('supplementary atlas overflow')
    keys.append(other[0])
    ratios=ratios+[4096]*(4096-len(ratios))+values[:len(other[0])]
    extra=Image.open(io.BytesIO(base64.b64decode(more))).getchannel('A').resize((1536,1536),Image.Resampling.LANCZOS)
    extra=extra.point([int(i>=112) for i in range(256)]).convert('P')
    extra.putpalette(bytes.fromhex('000000FFFFFF'))
    extra.save(D/'more.png','PNG',transparency=0,bits=1,optimize=True)
    im=Image.open(io.BytesIO(base64.b64decode(png))).getchannel('A')
    im=im.point([int(i>=112) for i in range(256)]).convert('P')
    im.putpalette(bytes.fromhex('000000FFFFFF'))
    im.save(D/'letters.png','PNG',transparency=0,bits=1,optimize=True)
    # Only ASCII bearings and advances vary enough to need a full table.
    packed=''.join(chr(0x2000+v) for v in ratios)
    assert all(ord(c)<0xd800 for c in packed)
    (D/'letters.json').write_text(json.dumps([keys,packed,metrics],ensure_ascii=False,separators=(',',':')),'utf8')
    print('GB glyphs',list(map(len,keys)),im.getcolors(),len(metrics))
if __name__=='__main__':atlas()

