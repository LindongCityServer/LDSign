"""Shared physical preview plates. Only foreground ink uses an entity."""
def carriers(put,geo,material,textures,files,pack,colors):
    from PIL import Image
    import io
    models=[];perms=[]
    # Profile (colour, width, height, bottom, rounding mask).
    profiles=[]
    def add(c,w,h,y,mask):
        k=(c,w,h,y,mask)
        if k not in profiles:profiles.append(k)
        return profiles.index(k)
    patterns={}
    for name,((w,h),_) in pack.items():
        for col in colors[name]:
            if col>=4:continue
            a=[]
            if w*h<=3:
                f=min(1,1.875/max(w,h))
                a.append([0,0,add(col,w*f*16,h*f*16,8-h*f*8,15)])
            else:
                for x in range(w):
                    for y in range(h):
                        mask=(1 if x==0 and y==0 else 2 if x==w-1 and y==0 else 4 if x==0 and y==h-1 else 8 if x==w-1 and y==h-1 else 0)
                        a.append([x,y,add(col,16,16,0,mask)])
            patterns[name+'/'+str(col)]=a
    patterns['LD/0']=[[x,y+1,t] for x,y,t in patterns['6×3/0']]+[[x,0,add(0,16,12,2,5 if x==0 else 10 if x==5 else 0)] for x in range(6)]
    for col in [4,5]:
        patterns['2×1/'+str(col)]=[[0,0,add(col,30,15,.5,15)]]
    # Legacy maps stay in the pack for migration on entity load.
    assert len(profiles)==28
    from gb_fields import catalog
    guides,items,_,fitted,frames=catalog()
    # Before plate3 the same IDs had different silhouettes. Keep the old
    # placement map to identify existing previews while replacing them.
    import json,zipfile
    from pathlib import Path
    with zipfile.ZipFile(Path(__file__).parent/'gb/plates.zip') as z:
        tables,layouts,_=json.loads(z.read('designs.json'))
    side={0:(21,22),1:(23,25)}
    pool=[];lookup=[-1]*len(items)
    for i,(_,table) in tables.items():
        for choice,(layout,_,_) in table.items():
            color=int(choice[0])
            w,h,boards=layouts[layout]
            if w*h<=3*4096:continue
            left=min(v[0] for v in boards);right=w-max(v[2] for v in boards)
            top=min(v[1] for v in boards);bottom=h-max(v[3] for v in boards)
            if i.isdigit() and 42<=int(i)<=51:
                h=128;top-=64
            parts=[]
            for x in range(w//64):
                for y in range(h//64):
                    a=x==0;b=x==w//64-1;t=y==h//64-1;d=y==0
                    if color==2:profile=18 if d and (a or b) else 19 if t and (a or b) else 20
                    elif i=='LD' and d:profile=24
                    elif a and left>=24:profile=side[color][0]
                    elif b and right>=24:profile=side[color][1]
                    elif d and bottom>=20:profile=11+color*5
                    elif t and top>=20:profile=12+color*5
                    elif (a or b) and (d or (i=='LD' and y==1)):profile=8+color*5
                    elif (a or b) and t:profile=10+color*5
                    else:profile=9+color*5
                    parts.append([x,y,profile])
            if parts not in pool:pool.append(parts)
            lookup[guides[i][1][choice][0]]=pool.index(parts)
    # A full-width, continuous custom face uses only existing profiles.
    custom={}
    for name,((w,h),_) in pack.items():
        for color in (0,1,2):
            if w*h<=3:continue
            for rows in (h,h-1) if h==3 else (h,):
                start=8+5*color
                def edge(x,y):
                    if x in (0,w-1):
                        if y==0:return start
                        if y==rows-1:return start+(1 if color==2 else 2)
                    return start+(2 if color==2 else 1)
                parts=[[x,y,edge(x,y)] for x in range(w) for y in range(rows)]
                if parts not in pool:pool.append(parts)
                custom[f'{w}×{rows}/{color}']=pool.index(parts)
    patterns['previousCustom']=custom
    patterns['previous']=lookup
    # New profiles use the same 28 slots. All dimensions below are in
    # 1/64 block units. An edge tile is flush with its inside neighbour.
    shift_by_id={}
    def rect(n,c,x0,y0,x1,y1):
        profiles[n]=(c,(x1-x0)/4,(y1-y0)/4,y0/4,0)
        shift_by_id[n]=(x0+x1-64)/8
    for c in (0,1):
        base=8+c*5
        rect(base,c,13,0,64,64)
        rect(base+1,c,0,0,64,64)
        rect(base+2,c,0,0,50,64)
        rect(base+3,c,0,17,64,64)
        rect(base+4,c,0,0,64,47)
        rect(side[c][0],c,56,0,64,64)
        rect(side[c][1],c,0,0,8,64)
        rect(18+c,c,0,21,64,43)
    rect(20,2,0,0,64,64)
    rect(24,0,0,7,64,56)
    for n in [4,5]:profiles[n]=(profiles[n][0],30,12.75,1.625,15)
    # Append without renumbering existing block states. Share the blue silhouette.
    blue=patterns['3×1/0'][0][2]
    patterns['3×1/5']=[[0,0,add(5,*profiles[blue][1:])]]
    def register(parts):
        if parts not in pool:pool.append(parts)
        return pool.index(parts)
    full=[9,14,20]
    patterns['custom']={size:register([[x,y,full[int(size[-1])]] for x,y,_ in pool[idx]]) for size,idx in custom.items()}
    lookup=[-1]*len(items)
    for i,(_,table) in fitted.items():
        for choice,(layout,_,_) in table.items():
            c=int(choice[0])
            w,h,boards=frames[layout]
            if i=='68':parts=[[0,0,18+c]]
            elif w*h<=3*4096:continue
            else:
                left=min(v[0] for v in boards)
                origin=64 if i.isdigit() and 42<=int(i)<=51 else 0
                top=min(v[1] for v in boards)-origin
                cols,rows=w//64,(h-origin)//64
                def profile(x,y):
                    if i=='LD' and not y:return 24
                    if left==56 and x in (0,cols-1):return side[c][int(bool(x))]
                    if left==13 and x in (0,cols-1):return full[c]+(1 if x else -1)
                    if top==17 and y in (0,rows-1):return full[c]+(3 if y else 2)
                    return full[c]
                parts=[[x,y,profile(x,y)] for x in range(cols) for y in range(rows)]
            lookup[guides[i][1][choice][0]]=register(parts)
    patterns['map']=lookup;patterns['pool']=pool
    for n,color in enumerate(['034CA5','1C7E28','56340A','EE2D2D','F4EB35','FFFFFF']):
        image=Image.new('P',(16,16));image.putpalette(bytes.fromhex(color+'FFFFFF'));image.putpixel((15,15),1)
        out=io.BytesIO();image.save(out,'PNG',bits=1)
        name='gbbase'+str(n)
        files['RP/textures/blocks/'+name+'.png']=out.getvalue()
        textures[name]={'textures':'textures/blocks/'+name}
    # Split independent component selectors. No Cartesian product of JSON branches.
    ids={}
    for i,(color,w,h,bottom,mask) in enumerate(profiles):
        shift=shift_by_id.get(i,0)
        sig=(w,h,bottom,mask,shift)
        if sig not in ids:
            cubes=[]
            for j in range(round(h*4)):
                y=j/4
                left=bool(mask&(1 if y<1 else 4 if y>=h-1 else 0))
                right=bool(mask&(2 if y<1 else 8 if y>=h-1 else 0))
                pad=[.75,.25,.25,0][int(min(y,h-.25-y)*4)] if left or right else 0
                x=shift-w/2+left*pad;size=w-(left+right)*pad
                if cubes and cubes[-1]['origin'][0]==x and cubes[-1]['size'][0]==size:
                    cubes[-1]['size'][1]+=.25
                    continue
                uv={face:dict(uv=[8,8],uv_size=[1,1]) for face in ['north','south','east','west','up','down']}
                uv['north']['material_instance']='face'
                cubes.append(dict(origin=[x,bottom+y,-.375],size=[size,.25,.75],uv=uv))
            # Keep a transparent mounting face in the native voxel at all depths.
            cubes.append(dict(origin=[-.5,7.5,-8],size=[1,1,1],uv={'north':dict(uv=[8,8],uv_size=[1,1],material_instance='pin')}))
            model=geo('_carrier'+str(len(models)),16,16,[dict(name='base',pivot=[0,0,0],cubes=cubes)])
            ids[sig]=model['description']['identifier'];models.append(model)
        if i%16==0:
            batch=min(16,len(profiles)-i)
            states={'ldsy:profile':list(range(max(batch,2))),'ldsy:dir':[0,1,2,3],'ldsy:depth':[16,1,2,3,8]}
            perms=[]
            base={'minecraft:collision_box':False,'minecraft:selection_box':True,'minecraft:destructible_by_mining':{'seconds_to_destroy':.3}}
            obj={'description':dict(identifier='ldsy:panel'+str(i//16),menu_category=dict(category='none'),states=states),'components':base,'permutations':perms}
            for d,(dx,dz) in enumerate([(0,-1),(-1,0),(0,1),(1,0)]):
                for r in [16,1,2,3,8]:
                    z=(0 if r==16 else (16-(.625 if r==1 else r)-.375)/16)
                    transform=dict(rotation=[0,[0,90,180,-90][d],0],translation=[-dx*z,0,-dz*z])
                    perms.append(dict(condition=f"q.block_state('ldsy:dir') == {d} && q.block_state('ldsy:depth') == {r}",components={'minecraft:transformation':transform,
                        'minecraft:selection_box':dict(origin=[-8,0,-1 if r==16 else -8 if r!=8 else -2],size=[16,16,1])}))
        comp={'minecraft:geometry':ids[sig],'minecraft:material_instances':{'*':material('gback'),'pin':material('gbpin'),'face':material('gbbase'+str(color))}}
        if i%16==0:base.update(comp)
        else:perms.append(dict(condition=f"q.block_state('ldsy:profile') == {i%16}",components=comp))
        if i%16==15 or i==len(profiles)-1:
            put('BP/blocks/panel'+str(i//16)+'.json',{'format_version':'1.26.60','minecraft:block':obj})
    put('RP/models/blocks/gb_carriers.geo.json',{'format_version':'1.12.0','minecraft:geometry':models})
    return patterns

