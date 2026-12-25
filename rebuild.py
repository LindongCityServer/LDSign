from freeze import *
from layout import renderer,dim
from palette import optimize
from PIL import Image,ImageFont,ImageDraw
import shutil,subprocess,tempfile,zipfile
with tempfile.TemporaryDirectory() as d:
    out=Path(d)
    shutil.copy(ROOT/'compose.js',out)
    shutil.copy(ROOT/'refresh.mjs',out)
    (out/'glyphs.js').write_bytes(b'export const glyphs='+(ROOT/'glyphs.json').read_bytes())
    (ROOT/'dist').mkdir(exist_ok=True)
    subprocess.run(['node',str(out/'refresh.mjs')],cwd=ROOT,check=True)
rows=json.loads((ROOT/'dist/next.json').read_bytes())
locked=json.loads((ROOT/'original-order.json').read_bytes())
assert all((n,a)==(rows[i][0],rows[i][2]) for i,(n,_,a) in enumerate(locked))
ORDER.write_text(json.dumps(rows,ensure_ascii=False),encoding='utf8')
(ROOT/'original-order.json').write_text(json.dumps(rows[:160],ensure_ascii=False),encoding='utf8')
R=ROOT/'assets/RP/models/blocks'
def cube(x,y,w,h,d,m):
    return dict(origin=[x-w/2,y,-d/2],size=[w,h,d],uv={side:dict(uv=[32*m+8,130],uv_size=[12,4]) for side in ['north','south','west','east','up','down']})
for k in ['pole','head','live']:
    path=R/(k+'.geo.json')
    data=json.loads(path.read_bytes())
    bones=data['minecraft:geometry'][0]['bones']
    if k=='pole':
        bones[:]=[dict(name='shaft',pivot=[0,0,0],cubes=[cube(0,0,1.25,16,1.25,1)]),
                  dict(name='foot',pivot=[0,0,0],cubes=[cube(0,0,3.65,2.1,3.65,3),cube(0,2.1,2.75,1.25,2.75,3)])]
    else:
        panel=bones[0]['cubes'][-1]
        bones[0]['cubes']=[cube(0,0,1.25,6.3,1.25,1),cube(0,3.05,2.1,.5,2.1,5),cube(0,4.15,2.1,.5,2.1,5),
          cube(0,6.3,28,.55,.68,1),cube(0,6.85,1.35,1.65,1.15,1),
          cube(-13.73,6.85,.54,1.65,.68,1),cube(13.73,6.85,.54,1.65,.68,1),panel]
    path.write_text(json.dumps(data,indent=1))
bp=ROOT/'assets/BP'
p=bp/'blocks/pole.json'
data=json.loads(p.read_bytes())
block=data['minecraft:block']
block['description']['states']={'ldsy:foot':[False,True]}
block['components']['minecraft:geometry']={'identifier':'geometry.ldsy_pole','bone_visibility':{'foot':"q.block_state('ldsy:foot')"}}
p.write_text(json.dumps(data,indent=1))
for f in (bp/'functions/ldsy_parts').glob('*.mcfunction'):
    lines=f.read_text().splitlines()
    lines[0]='setblock ~ ~ ~ ldsy:pole ["ldsy:foot"=true]'
    f.write_text('\n'.join(lines)+'\n')
folder=T.parent/'entity'
chars=''.join(chr(i) for i in range(32,127))
cn=json.loads((ROOT/'glyphs.json').read_bytes())
font=ImageFont.truetype(os.environ['LDSIGN_CN'],30)
for i in range((len(cn)+len(chars)+16)//16):
    im=Image.new('L',(128,128))
    d=ImageDraw.Draw(im)
    for j in range(16):
        n=i*16+j
        if 0<n<=len(cn)+len(chars):
            c=cn[n-1][0] if n<=len(cn) else chars[n-1-len(cn)]
            d.text((j%4*32+16,j//4*32+26),c,font=font,anchor='ms',fill=255)
    im=im.point(lambda x:255 if x>110 else 0).convert('P')
    im.putpalette([235]*768)
    im.save(folder/f'cn{i}.png',transparency=0)
for color in range(3):
    for i,c in enumerate(chars):
        im=Image.new('RGBA',(32,32))
        ImageDraw.Draw(im).text((16,24),c,font=ImageFont.truetype(os.environ['LDSIGN_CN'],28),anchor='ms',fill=dim(COLORS[color]))
        im.save(folder/f'en{color}_{i}.png')
        optimize(folder/f'en{color}_{i}.png')
with renderer() as render:
    for a in AXES:
        render(['','',a],T/f'custom_{a}.png')
        for end in 'sn' if a.endswith('n') else 'we':
            render(['','',a,end],T/f'custom_{a}_{end}.png')
    pole=Image.new('RGB',(256,136),'#606060')
    with Image.open(T/'custom_e.png') as base:
        pole.paste(base.convert('RGB').crop((0,128,256,136)),(0,128))
    pole.quantize(8).save(T/'pole.png',optimize=True)
    for i,row in enumerate(json.loads(ORDER.read_bytes())):
        render(row,T/f'ldy_{i}.png')
    for k,row in [('nanshuncheng',['南顺城路','NANSHUNCHENG LU','e']),('qingniannan',['青年南大街','QINGNIANNAN DAJIE','n'])]:
        render(row,T/(k+'.png'))
