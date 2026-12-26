"""Precompute item art, physical cut lines and character bounds from one common drawing."""
import json,hashlib,io,itertools,zipfile,math
from pathlib import Path
from PIL import Image
from gb_render import browser,GRIDS,MENU,example,split,D,PALETTE
def planes(im):
    # Scan the alpha silhouette before colour separation. Separate horizontal
    # or vertical gaps, including exit tabs and paired direction boards.
    alpha=im.getchannel('A').point(lambda p:255 if p>=128 else 0)
    def visit(b):
        l,t,r,bottom=b
        part=alpha.crop(b)
        for axis,vals in enumerate(part.getprojection()):
            if 0 not in vals:continue
            j=vals.index(0);k=j
            while k<len(vals) and not vals[k]:k+=1
            a,z=list(b),list(b)
            a[axis+2]=b[axis]+j;z[axis]=b[axis]+k
            for bounds in [a,z]:
                if bounds[axis]>=bounds[axis+2]:continue
                small=alpha.crop(bounds).getbbox()
                if small:yield from visit(tuple(n+bounds[i%2] for i,n in enumerate(small)))
            return
        w,h=part.size
        radius=max(1,min(round(min(w,h)*.14),round(1.5*part.crop((0,0,w,1)).getbbox()[0])))
        yield [l,t,r,bottom,radius]
    return sorted(visit(alpha.getbbox()),key=lambda a:(a[1],a[0]))

# Only choices that change the drawing are baked. Text edits use the original glyph boxes.
axes={'68':[0],'26':[1],'53':[0],'66':[0,1],'71':[0,1],'42':[2],'43':[2],'44':[2,4],'45':[2,4],'46':[2],
      '旅2':[1],'T':[1,2],'30':[2],'75':[3,4,5,6],'76':[3]}
def variants(i):
    if i=='5':
        yield example(i),'3'
        for a,c in [('S',4),('X',5)]:yield [i,['105',a],c,0,1],str(c)
        return
    spec=MENU[i][3];keys=axes.get(i,[])
    for vs in itertools.product(*[(list(spec[j][2]) if len(spec[j])==3 else list('12345') if i=='71' else ['true','false']) for j in keys]):
        if i=='71' and int(vs[1])>int(vs[0]):continue
        if i=='75' and all(v=='false' for v in vs):continue
        r=example(i)
        for j,v in zip(keys,vs):r[1][j]=v
        for c in ([0,1] if r[2]==1 or i=='4' else [r[2]]):
            r[2]=c;yield [i,r[1][:],c,0,1],'/'.join([str(c),*vs])
def boxes(i,values,meta):
    # [field(s),x,y,width,height,reverse]. Units are 1/64 block.
    if i=='5':return [[0,45,14,66,35,0,1]]
    if i in ('1','LD'):
        return [[0,82,10,175,42,0],[1,7,103,119,39,0],[2,259,103,119,39,0],[3,148,139,88,20,0],[4,6,6,24,33,1],
        [5,86,51,165,20,0],[6,8,142,116,19,0],[7,260,142,116,19,0],[8,247,27,128,22,0],[9,8,162,116,21,0],[10,260,162,116,21,0]]+([[11,48,207,148,35,1]] if i=='LD' else [])
    if i=='AJ':return [[0,54,9,120,28,0],[1,55,39,117,17,0],[2,34,20,12,29,1]]
    if i=='F':return [[0,5,59,54,20,0],[1,7,95,50,21,1]]
    if i=='旅1':return [[0,14,20,112,42,0],[1,130,20,62,42,0]]
    if i=='旅2':return [[0,127,17,114,34,0]]
    if i=='T':return [[0,16,15,202,44,0]]
    (ox,oy,s),_,glyphs=meta
    chars=''.join(p[0] for p in glyphs)
    results=[];seen=set()
    for j in sorted(range(len(values)),key=lambda k:-len(values[k])):
        if j in axes.get(i,[]) or not values[j]:continue
        if i=='68' and ((j==2)!=(values[0]=='both')):continue
        if i=='30' and j==3 and values[2]!='up':continue
        ref=j;word=values[j].replace(' ','')
        if i in ('41','42','43','44','45','46','48'):
            if j==1:continue
            if j==0:word+=values[1];ref='0+1'
        if i=='7' and j in (1,2):word+=dict(东='E',西='W',南='S',北='N')[word]
        k=next((p for p in range(len(chars)) if chars.startswith(word,p) and not set(range(p,p+len(word)))&seen),None)
        if k==None:raise ValueError((i,j,word,chars))
        seen.update(range(k,k+len(word)))
        g=glyphs[k:k+len(word)]
        x=math.floor(ox+s*min(p[1] for p in g));y=math.floor(oy+s*min(p[2] for p in g))
        right=math.ceil(ox+s*max(p[3] for p in g));bottom=math.ceil(oy+s*max(p[4] for p in g))
        # Read the actual SVG path font and text bounds, not the sign category.
        face={'STJTBZ':0,'jtbz_d':1,'jtbz_c':2}.get(g[0][6],0)
        color=g[0][5].upper()
        inv=0 if color=='#FFFFFF' else 2 if color=='#000000' else 1
        metrics=[round(q,4) for q in [ox+s*min(p[1] for p in g),oy+s*min(p[2] for p in g),
            s*(max(p[3] for p in g)-min(p[1] for p in g)),s*(max(p[4] for p in g)-min(p[2] for p in g))]]
        results.append([ref,x,y,right-x,bottom-y,inv,face,metrics])
    return results

def key(data):return hashlib.sha256(data).hexdigest()[:24]
import base64
def word_art(render):
    abc=' ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.'
    vals=example('LD')[1]
    def save(name,raw):
        mask=Image.open(io.BytesIO(base64.b64decode(raw))).getchannel('A').point(lambda a:int(a>=112)).convert('P')
        mask.putpalette(bytes.fromhex('000000FFFFFF'))
        mask.save(D/name,'PNG',bits=1,transparency=0,optimize=True)
    raw=render.page.evaluate("""([abc,values])=>{
     const c=document.createElement('canvas');c.width=256;c.height=256
     const x=c.getContext('2d');x.fillStyle='white'
     for(let j=1;j<64;j++){
      const s=abc[j],low=/[a-z]/.test(s)&&!/[bdfhklt]/.test(s),desc=/[gjpqy]/.test(s)
      const h=s==='.'?5:low?(desc?24:18):24
      glyphLine(x,s,j%8*32+16,Math.floor(j/8)*32+25-h/2+(desc?6:0),h,s==='.'?6:26,'a')
     }
     const pic=c.toDataURL().split(',')[1]
     x.clearRect(0,0,256,256)
     const words=[...values.slice(8,11).map(s=>'('+s+')'),values[11],...values.slice(5,8)]
     words.forEach((s,j)=>{if(j===3){x.save();x.scale(2.15,1);Array.from(s).forEach((ch,k)=>glyphLine(x,ch,(k+.5)*256/3/2.15,112,28,30,'a'));x.restore();return}x.save();x.translate(128,16+32*j);x.scale(1,j<4?.64:1);glyphLine(x,s,0,0,j<4?44:28,250,'a');x.restore()})
     const labels=c.toDataURL().split(',')[1]
     x.clearRect(0,0,256,256)
     for(let n=0;n<4;n++){
      x.save();x.translate(n*64,0);x.scale(64/42,64/39)
      x.fillRect(0,0,42,39);x.globalCompositeOperation='destination-out'
      glyphLine(x,'北西南东'[n],14,12,17,18,'a');glyphLine(x,'NWSE'[n],14,29,12,14,'a')
      mark(x,9,26,10,12,19,'white');x.restore()
     }
     return [pic,labels,c.toDataURL().split(',')[1]]
    }""",[abc,vals])
    for name,data in zip(['abc.png','defaults.png','heading.png'],raw):save(name,data)

def prepare(i,im,fields,boards,info):
    # Keep one distance run including the entire printed unit. The UI still
    # reads old split values from worlds created before the unit selector.
    if i=='旅1':fields[1][3]=103
    if info:
        (ox,oy,s),_,glyphs=info
        for f in fields:
            j,x,y,w,h=f[:5]
            if type(j)!=int or '距离' not in MENU[i][3][j][0]:continue
            for ch,a,b,r,d,*_ in glyphs:
                if ch not in ('k','m') or not y-1<=oy+(b+d)*s/2<=y+h+1:continue
                l=math.floor(ox+s*a)
                if not x<=l<=x+f[3]+18:continue
                f[3]=max(f[3],math.ceil(ox+s*r)+1-x)
                f[4]=max(f[4],math.ceil(oy+s*d)-y)
            if i in ('70','75','76'):f[0]=str(j)+'+'+str(j+1)
        if i in ('70','75','76'):
            fields=[f for f in fields if f[0]!=(1 if i=='70' else 2)]
    if i.isdigit() and 42<=int(i)<=51:
        # Retain the historical sheet dimensions for world slot addresses.
        # Fill the lower two rows only. The upper row can take a separate 41.
        l,t,r,b,rad=boards[1]
        fields=[f for f in fields if f[2]>=t]
        w,h=im.size
        s=min(w/(r-l),128/(b-t))
        width=round((r-l)*s);height=round((b-t)*s)
        x0=(w-width)//2;y0=h-64-height//2
        out=Image.new('RGBA',im.size)
        out.paste(im.crop((l,t,r,b)).resize((width,height),Image.Resampling.LANCZOS),(x0,y0))
        for f in fields:
            j,x,y,a,d=f[:5]
            f[1:5]=[x0+math.floor((x-l)*s),y0+math.floor((y-t)*s),
                    math.ceil((x+a-l)*s)-math.floor((x-l)*s),math.ceil((y+d-t)*s)-math.floor((y-t)*s)]
            del f[7:]
        im=out
        boards=planes(im)
        assert len(boards)==1 and boards[0][1]>=64
    return im,fields,boards

def bake():
    atlas={};models=[];files={};examples={}
    with browser(masters=True) as render:
        word_art(render)
        raw=render.page.evaluate("""()=>{const c=document.createElement('canvas');c.width=c.height=256
        const x=c.getContext('2d');for(let j=1;j<=9;j++)mark(x,j,j%8*32,Math.floor(j/8)*32,32,32,'white')
        return c.toDataURL().split(',')[1]}""")
        atlasmarks=Image.open(io.BytesIO(base64.b64decode(raw))).getchannel('A').point([int(j>=128) for j in range(256)]).convert('P')
        atlasmarks.putpalette(bytes.fromhex('000000FFFFFF'))
        atlasmarks.save(D/'marks.png','PNG',bits=1,transparency=0)
        for i in MENU:
            if i=='AJ2':continue  # gb_fit derives the tall face from AJ after baking.
            table={};atlas[i]=[axes.get(i,[]),table]
            for row,choice in variants(i):
                im,info=render.scene(row)
                boards=planes(im)
                if i in ('42','43','44','45','46','47','48','49','50','51','33','34','35','LD') and len(boards)!=2:raise ValueError((i,boards))
                if len(boards)>2:raise ValueError((i,boards))
                fields=boxes(i,row[1],info)
                im,fields,boards=prepare(i,im,fields,boards,info)
                layout=[im.width,im.height,boards]
                if layout not in models:models.append(layout)
                layers=split(im,row[2])
                hashes=[]
                for raw in layers:
                    k=key(raw);files[k]=raw;hashes.append(k)
                table[choice]=[models.index(layout),hashes,fields]
                if row==example(i):examples[i]=hashes[0]
        clean={}
        for name0,i,hide in [('1','1',-1),('LD','LD',-1),('base1','1',16),('baseLD','LD',16)]:
            row=example(i)
            raw=render.page.evaluate('opts=>drawBoard(opts)',[i,row[1],None,384,192 if i=='1' else 256,'',PALETTE[0],None,hide])
            im=Image.open(io.BytesIO(base64.b64decode(raw))).convert('RGBA').resize((384,192 if i=='1' else 256),Image.Resampling.LANCZOS)
            clean[name0]=[]
            for layer in split(im,0):
                name=key(layer);files[name]=layer;clean[name0].append(name)
    assert set(examples)==set(MENU)-{'AJ2'}
    with zipfile.ZipFile(D/'plates.zip','w',zipfile.ZIP_DEFLATED) as z:
        for i,hashes in clean.items():z.writestr('clean'+i+'.json',json.dumps(hashes))
        z.writestr('designs.json',json.dumps([atlas,models,examples],ensure_ascii=False,separators=(',',':')))
        for k,raw in files.items():z.writestr(k+'.png',raw)
    print('baked',len(atlas),len(models),len(files),len(examples))
if __name__=='__main__':bake()
