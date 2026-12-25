"""Incremental, append-only pending sign compiler. Run before pack.py."""
import json, re, os, sys
from pathlib import Path
from urllib.parse import unquote
ROOT=Path(__file__).resolve().parent
T=ROOT/'assets/RP/textures/blocks'
ORDER=ROOT/'order.json'
COLORS=['#004796','#1E892C','#5D390B','#5D390B']
AXES=['e','n','be','bn']
ABC=" ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-'&/"

def render(row,path):
    from PIL import Image,ImageDraw,ImageFont
    name,en,axis=row
    im=Image.open(T/f'custom_{axis}.png').convert('RGB')
    for txt,font,y,height,width,color in [
        (name,os.environ['LDSIGN_CN'],24,29,162,'white'),
        (en,'ariblk.ttf',54,12,172,COLORS[AXES.index(axis)])]:
        f=ImageFont.truetype(font,height*4)
        mask=Image.new('L',(4096,200))
        ImageDraw.Draw(mask).text((4,4),txt,font=f,fill=255)
        mask=mask.crop(mask.getbbox())
        w=min(width,round(mask.width*height/mask.height))
        mask=mask.resize((w,height),Image.Resampling.LANCZOS)
        for dy in [0,64]:
            im.paste(color,(128-w//2,y+dy-height//2,128-w//2+w,y+dy-height//2+height),mask)
    im.save(path,'PNG')

def append(rows):
    data=json.loads(ORDER.read_bytes())
    known=set(map(tuple,data))
    before=len(data)
    for name,en,axis in rows:
        row=(name,en,axis)
        if row in known:continue
        if not (axis in AXES and re.fullmatch('[一-鿿0-9]{2,6}',name) and en.strip() and len(en)<=24 and all(c in ABC for c in en)):continue
        path=T/f'ldy_{len(data)}.png'
        tmp=path.with_suffix('.tmp')
        render(row,tmp)
        tmp.replace(path)
        data.append(row)
        known.add(row)
    if len(data)>before:
        tmp=ORDER.with_suffix('.tmp')
        tmp.write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
        tmp.replace(ORDER)
    return len(data)-before

def requests(log):
    for line in log:
        match=re.search(r'\[Scripting\].*?LDSIGN_QUEUE (%5B\S+?%5D)',line)
        if match:
            try:
                row=json.loads(unquote(match[1]))
                if isinstance(row,list) and len(row)==3 and all(isinstance(v,str) for v in row):yield row
            except ValueError:pass

if __name__=='__main__':
    with open(sys.argv[1],encoding='utf8',errors='replace') as f:print(append(requests(f)))
