"""Optional atlas regeneration on Windows. pip install Pillow==13.0.0 pypinyin==0.56.0"""
from PIL import Image, ImageDraw, ImageFont
from pypinyin import lazy_pinyin
import json
from pathlib import Path

root = Path(__file__).parent
chars = ''.join(bytes([a,b]).decode('gb2312','ignore') for a in range(176,216) for b in range(161,255))
chars += ''.join(r[0] for r in json.loads((root/'order.json').read_text('utf8')))
entries = dict.fromkeys(chars+'0123456789')
pairs = [(c,lazy_pinyin(c)[0].upper()) for c in entries]
pairs += [('重','CHONG'),('长','CHANG'),('乐','YUE'),('行','HANG'),('厦','XIA'),('沈','SHEN'),('单','SHAN')]
pairs = list(dict.fromkeys(pairs))
assert len(pairs)<4096
(root/'glyphs.json').write_text(json.dumps(pairs,ensure_ascii=False),encoding='utf8')
im = Image.new('1',(2048,2048))
cn = ImageFont.truetype('msyhbd.ttc',21)
for i,(c,py) in enumerate(pairs,1):
    x,y=i%64*32,i//64*32
    d=ImageDraw.Draw(im)
    d.text((x+16,y+11),c,font=cn,anchor='mm',fill=1)
    font=ImageFont.truetype('arialbd.ttf',8)
    tile=Image.new('1',(48,10))
    ImageDraw.Draw(tile).text((24,5),py,font=font,anchor='mm',fill=1)
    tile=tile.crop(tile.getbbox())
    w=min(30,tile.width)
    im.paste(tile.resize((w,7)),(x+16-w//2,y+24))
out=Image.new('RGBA',im.size,'white')
out.putalpha(im.convert('L'))
folder=root/'assets/RP/textures/entity'
folder.mkdir(exist_ok=True)
out.save(folder/'glyphs.png',optimize=True)
for axis,color,left,right in [('e','#0052a2','西','东'),('n','#00845b','南','北')]:
    tex=Image.open(root/'assets/RP/textures/blocks/nanshuncheng.png').convert('RGB')
    tex=tex.resize((256,136))
    d=ImageDraw.Draw(tex)
    for y,a,b in [(0,left,right),(64,right,left)]:
        d.rectangle((0,y,255,y+63),fill=color,outline='white',width=2)
        for x,t in [(18,a),(238,b)]:
            d.text((x,y+31),t,font=cn,anchor='mm',fill='white')
    tex.save(root/f'assets/RP/textures/blocks/custom_{axis}.png')
print(len(pairs))

