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
folder=root/'assets/RP/textures/entity'
folder.mkdir(exist_ok=True)
cn=ImageFont.truetype('msyhbd.ttc',28)
font=ImageFont.truetype('arialbd.ttf',13)
for axis,base,color in [('e','nanshuncheng','#004796'),('n','qingniannan','#1E892C')]:
    tex=Image.open(root/f'assets/RP/textures/blocks/{base}.png').convert('RGB')
    d=ImageDraw.Draw(tex)
    for y in [0,64]:
        d.rectangle((44,y+4,211,y+43),fill=color)
        d.rectangle((39,y+44,216,y+63),fill='white')
    tex.save(root/f'assets/RP/textures/blocks/custom_{axis}.png')
for start in range(0,len(pairs)+1,16):
    sheet=Image.new('RGBA',(128,512))
    for i,(c,py) in enumerate(pairs[max(0,start-1):start+15],int(start==0)):
        x,y=i%4*32,i//4*64
        for dy,color in [(0,'#004796'),(256,'#1E892C')]:
            d=ImageDraw.Draw(sheet)
            d.text((x+16,y+dy+23),c,font=cn,anchor='mm',fill='white')
            mask=Image.new('L',(80,18))
            ImageDraw.Draw(mask).text((40,9),py,font=font,anchor='mm',fill=255)
            mask=mask.crop(mask.getbbox())
            w=min(30,mask.width)
            sheet.paste(color,(x+16-w//2,y+dy+49,x+16-w//2+w,y+dy+59),mask.resize((w,10)))
    sheet.quantize(colors=16).save(folder/f'page{start//16}.png',optimize=True)

