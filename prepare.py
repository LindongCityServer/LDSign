from freeze import *
from PIL import Image,ImageDraw,ImageFont,ImageOps
for axis in 'en':
    base=Image.open(T/f'custom_{axis}.png').convert('RGB')
    grey=base.getchannel('R')
    if axis=='n':grey=grey.point(lambda x:max(0,round((x-30)*255/225)))
    ImageOps.colorize(grey,'#5D390B','white').save(T/f'custom_b{axis}.png')
folder=T.parent/'entity'
font=ImageFont.truetype('ariblk.ttf',20)
for j,color in enumerate(COLORS[:3]):
    for i,c in enumerate(ABC):
        im=Image.new('RGBA',(32,32))
        ImageDraw.Draw(im).text((16,15),c,font=font,anchor='mm',fill=color)
        im.save(folder/f'en{j}_{i}.png')
for page in folder.glob('page*.png'):
    image=Image.open(page).convert('RGBA')
    out=Image.new('1',(128,128))
    for i in range(4):
        band=image.crop((0,i*64+4,128,i*64+44)).getchannel('A')
        out.paste(band.resize((128,32)).point(lambda v:255 if v>80 else 0),(0,i*32))
    png=out.convert('P')
    png.putpalette([255,255,255,255,255,255]+[255]*762)
    png.save(folder/('cn'+page.stem[4:]+'.png'),transparency=0)
append([('临东路','LINDONG LU',a) for a in ['be','bn']]+[('临东大马路','LINDONG DAMALU',a) for a in ['e','n']])
