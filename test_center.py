import tempfile,shutil,subprocess,os,fascia,json
from pathlib import Path
from PIL import Image
os.environ['LDSIGN_CN']=str(Path('../../ldpass-release/apps/web/public/fonts/HARMONYOS_SANS_SC_BOLD.TTF').resolve())
with tempfile.TemporaryDirectory() as tmp:
 t=Path(tmp)
 fascia.CACHE=Path(shutil.copytree(fascia.CACHE,t/'dist/fascia'))
 for f in ('fascia.js','test_fascia_width.cjs'):shutil.copyfile(f,t/f)
 state=fascia.compile_names(pending=[[*fascia.DEFAULT,w,0,1] for w in range(7,13)])
 subprocess.run(['node','test_fascia_width.cjs'],cwd=t,check=True)
 files={}
 fascia.models(files,{})
 models=[m for n,data in files.items() if n.endswith('.geo.json') for m in json.loads(data)['minecraft:geometry']]
 for group,ids in state['centered']:
  w=group[0][2]
  assert len(ids)==(1 if w<=5 else 2)*w
  strip=Image.new('L',(128*w,52))
  for lower in ((0,) if w<=5 else (0,1)):
   posts=[]
   edges=[]
   for x,n in enumerate(ids[lower*w:lower*w+w]):
    shape,key=state['tiles'][n]
    for c in (cube for bone in models[shape]['bones'] for cube in bone['cubes']):
     a,b,z=c['origin']
     if z==(7 if w<=5 else 6.875):posts.append(x*16+a+8)
     if (z==4.25 or (w<=5 and z<6)) and 'north' not in c['uv']:
      edges.extend([x*16+a+8,x*16+a+8+c['size'][0]])
    if key:
     assert lower or w<=5
     strip.paste(Image.open(fascia.CACHE/(key+'.png')).convert('RGBA').getchannel('A'),(128*x,0))
   assert len(posts)==2*w+1 and all(7<b-a<=8 for a,b in zip(posts,posts[1:]))
   if not lower:assert abs(min(edges)+max(edges)-w*16)<1e-5,(w,min(edges),max(edges))
  box=strip.getbbox()
  if box:assert abs(box[0]+box[2]-w*128)<=1,(w,box)
 print('centered layouts OK',len(state['centered']))
