"""Offline texture benchmark. Never replace the installed or production assets."""
from pathlib import Path
from statistics import median
import time,json,csv,zipfile
from PIL import Image,ImageDraw,ImageFont,ImageChops,ImageStat
from layout import renderer
root=Path(__file__).resolve().parent
out=root/'dist'/'ssaa'
out.mkdir(parents=True,exist_ok=True)
rows=json.loads((root/'order.json').read_bytes())
ids=[85,57,156]
levels=[1,2,4,8]
stats=[]
images={}
for k in levels:
    with renderer(k) as draw:
        def render(i):
            target=out/f'{i}-{k}x.png'
            start=time.perf_counter()
            draw(rows[i],target)
            return (time.perf_counter()-start)*1000
        render(85)
        times=[render(i) for _ in range(3) for i in ids]
    total=0
    for i in ids:
        path=out/f'{i}-{k}x.png'
        im=Image.open(path)
        assert im.mode=='P' and im.size==(256,136)
        rgb=im.convert('RGB')
        original=Image.open(root/f'assets/RP/textures/blocks/ldy_{i}.png').convert('RGB')
        assert rgb.crop((0,128,256,136)).tobytes()==original.crop((0,128,256,136)).tobytes()
        images[k,i]=rgb.crop((0,0,256,64))
        total+=path.stat().st_size
        if k==1:print('baseline',i,original.tobytes()==rgb.tobytes())
    stats.append([k,total,round(median(times),1)])
    print(stats[-1],flush=True)
with (out/'metrics.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['scale','three_png_bytes','median_ms_per_texture']);w.writerows(stats)
def chart(name,columns,zoom):
    width=sum((box[2]-box[0])*zoom+16 for i,box in columns)+76
    h=64*zoom+16
    sheet=Image.new('RGB',(width,h*4+4),'#edf0f3')
    pen=ImageDraw.Draw(sheet)
    font=ImageFont.truetype('arialbd.ttf',22)
    for j,k in enumerate(levels):
        x,y=76,10+j*h
        pen.text((37,y+32*zoom),str(k)+'×',font=font,fill='#203147',anchor='mm')
        for i,box in columns:
            im=images[k,i].crop(box)
            sheet.paste(im.resize((im.width*zoom,im.height*zoom),Image.Resampling.NEAREST),(x,y))
            x+=im.width*zoom+16
    sheet.save(out/name)
chart('native.png',[(i,(0,0,256,64)) for i in ids],1)
chart('detail.png',[(85,(67,0,189,64)),(57,(58,0,198,64))],4)
for k in [1,2,4]:
    print('mean absolute channel delta vs 8x',k,sum(sum(ImageStat.Stat(ImageChops.difference(images[k,i],images[8,i])).mean) for i in ids)/9)
with zipfile.ZipFile(out.parent/'ssaa.zip','w',8) as z:
    for f in out.iterdir():
        if f.suffix in ['.png','.csv']:z.write(f,f.name)
