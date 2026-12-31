"""Compare two built addons, independently tracing the actual alpha and side faces."""
from collections import Counter
from io import BytesIO
from zipfile import ZipFile
import json,sys
from PIL import Image

def image(z,k):
    return Image.open(BytesIO(z.read(k)))

def components(points):
    points=set(points)
    while points:
        stack=[points.pop()]
        group=set()
        while stack:
            x,y=stack.pop()
            group.add((x,y))
            for p in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)):
                if p in points:
                    points.remove(p)
                    stack.append(p)
        yield group

def check_images(old,new):
    path='RP/textures/blocks/ldfh.png'
    masks=[]
    for z in (old,new):
        alpha=image(z,path).convert('RGBA').getchannel('A')
        small=alpha.resize((182,39),0)
        assert small.resize(alpha.size,0).tobytes()==alpha.tobytes()
        masks.append({(x,y) for x in range(182) for y in range(39) if small.getpixel((x,y))})
    grid={(x,y) for x in range(-1,183) for y in range(-1,40)}
    holes=lambda m:{frozenset(g) for g in components(grid-m) if (-1,-1) not in g}
    assert masks[0]<=masks[1] and holes(masks[0])==holes(masks[1])
    assert len(list(components(masks[0])))==len(list(components(masks[1])))
    count=0
    for k in new.namelist():
        if not (k.startswith('RP/textures/blocks/ldf') and k.endswith('_mer.png')):continue
        base=k.replace('_mer.png','.png')
        a,b=image(old,base),image(new,base)
        m=image(new,k)
        assert m.mode=='P' and 'transparency' not in m.info and m.size==b.size
        before=image(old,k).convert('RGB').tobytes()
        after=m.convert('RGB').tobytes()
        if base in (path,path.replace('.png','_on.png')):
            for i,(u,v) in enumerate(zip(a.tobytes(),b.tobytes())):
                j=i*3
                if u!=v:
                    assert (u,v)==(0,8) and after[j:j+3]==bytes([0,0,224])
                else:assert before[j:j+3]==after[j:j+3]
            assert a.getpalette()==b.getpalette()
        else:
            assert old.read(base)==new.read(base) and before==after,k
        count+=1
    print('MER maps',count,'holes',len(holes(masks[1])),'added white cells',len(masks[1]-masks[0]))
    return masks[1]

def cubes(model):
    return [q for bone in model['bones'] for q in bone['cubes']]

def walls(model):
    return [q for q in cubes(model) if 'north' not in q['uv']]

def check_edges(model,mask):
    # Compare signed endpoints of every oriented segment. Adjacent runs
    # cancel at their shared point. Gaps and double coverage cannot cancel.
    expected,actual=Counter(),Counter()
    def line(out,face,fixed,start,end):
        a,b,c=[round(v*2048) for v in (fixed,start,end)]
        assert c>b
        out[face,a,b]+=1
        out[face,a,c]-=1
    for plane in cubes(model):
        uv=plane['uv'].get('north',{})
        if uv.get('material_instance')!='mark':continue
        x,y,z=plane['origin']
        w,h,d=plane['size']
        u,v=uv['uv']
        du,dv=uv['uv_size']
        sx,sy=w*128/du/182,h*128/dv/39
        x0,y0=x-u*182*sx/128,y+h+v*39*sy/128
        for i,j in mask:
            l,r=max(x,x0+i*sx),min(x+w,x0+(i+1)*sx)
            b,t=max(y,y0-(j+1)*sy),min(y+h,y0-j*sy)
            if r-l<.0001 or t-b<.0001:continue
            if (i-1,j) not in mask and abs(l-x0-i*sx)<.0001:line(expected,'east',l,b,t)
            if (i+1,j) not in mask and abs(r-x0-(i+1)*sx)<.0001:line(expected,'west',r,b,t)
            if (i,j-1) not in mask and abs(t-y0+j*sy)<.0001:line(expected,'up',t,l,r)
            if (i,j+1) not in mask and abs(b-y0+(j+1)*sy)<.0001:line(expected,'down',b,l,r)
    for q in walls(model):
        a,b,c=q['origin']
        w,h,depth=q['size']
        assert abs(c-z)<.0001 and abs(depth-d)<.0001
        for f,uv in q['uv'].items():
            assert uv['material_instance']=='*' and uv['uv']==[114,5]
            if f in ('east','west'):line(actual,f,a+(w if f=='west' else 0),b,b+h)
            else:line(actual,f,b+(h if f=='up' else 0),a,a+w)
    assert actual==expected,(model['description'],(actual-expected).most_common(4),(expected-actual).most_common(4))

def assembled(new):
    state=json.loads(new.read('BP/scripts/fascia_index.js').split(b'=',1)[1])
    models={m['description']['identifier']:m for k in new.namelist()
            if k.startswith('RP/models/blocks/fascia') and k.endswith('.geo.json')
            for m in json.loads(new.read(k))['minecraft:geometry']}
    widths=set()
    for group,ids in state['centered']:
        width=group[0][2]
        widths.add(width)
        height=1 if width<=5 else 2
        assert len(ids)==width*height
        # Map each tile back to the full artwork using its actual UV rectangle.
        # All pieces must have the same transform and cover each texel once.
        coverage=Counter()
        transforms=set()
        for n,idx in enumerate(ids):
            shape=state['tiles'][idx][0]
            model=models['geometry.ldsy_fascia'+str(shape)]
            for q in cubes(model):
                front=q['uv'].get('north',{})
                if front.get('material_instance')!='mark':continue
                back=q['uv']['south']
                u,v=front['uv']
                du,dv=front['uv_size']
                assert abs(back['uv'][0]-u-du)<.0001 and back['uv_size']==[-du,dv]
                assert back['uv'][1]==v
                x,y,z=q['origin']
                w,h,d=q['size']
                sx,sy=w*128/du,h*128/dv
                transforms.add(tuple(round(a,3) for a in
                    (x+16*(n%width)-u*sx/128,y-16*(n//width)+h+v*sy/128,sx,sy,z,d)))
                for j in range(round(v*156/128),round((v+dv)*156/128)):
                    coverage.update((i,j) for i in range(round(u*728/128),round((u+du)*728/128)))
        assert len(transforms)==1,(width,transforms)
        assert len(coverage)==728*156 and set(coverage.values())=={1}
    assert widths==set(range(1,13))-{6}
    print('Full front and back coverage',len(state['centered']),'layouts')

def audit(old,new):
    assert set(old.namelist())==set(new.namelist()) and new.testzip() is None
    mask=check_images(old,new)
    count=0
    for k in new.namelist():
        if k.startswith('RP/models/blocks/fascia') and k.endswith('.geo.json'):
            a,b=[json.loads(z.read(k))['minecraft:geometry'] for z in (old,new)]
            print(k,*[sum(len(cubes(m)) for m in group) for group in (a,b)])
            for before,after in zip(a,b,strict=True):
                assert before['description']==after['description']
                assert [q for q in cubes(before) if 'north' in q['uv']]==[q for q in cubes(after) if 'north' in q['uv']]
                assert all(len(bone['cubes'])<=96 for bone in after['bones'])
                check_edges(after,mask)
                count+=1
        elif not (k.endswith('/manifest.json') or k.startswith('RP/textures/blocks/ldf') and k.endswith('.png') or k.endswith('/items/bus_fascia.png')):
            assert old.read(k)==new.read(k),k
    print('Checked models',count)
    assembled(new)
if __name__=='__main__':
    audit(*map(ZipFile,sys.argv[1:]))
