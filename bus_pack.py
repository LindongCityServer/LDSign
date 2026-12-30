"""Rebuild the source panels as five block-local meshes, with cutout arches."""
from bus import ROOT,CACHE,load,encode,version,compile_bus,save_indexed
import json,io,math
from PIL import Image,ImageDraw
def geometry(layer,dual=False,coach=False):
    original=json.loads((ROOT/'bus/buspai_01.json').read_bytes())['minecraft:geometry'][0]
    paper,head=original['bones'][0]['cubes'][:2]
    scale=80/max(c['origin'][1]+c['size'][1] for c in original['bones'][0]['cubes'])
    radius=next(c['size'][0] for c in original['bones'][0]['cubes'] if c['size'][1]==40)*scale/2
    cubes=[]
    def box(x,y,z,w,h,t,color,front=None,back=None):
        uv={side:dict(uv=[color*20.625+6,120],uv_size=[8,8]) for side in ('north','south','west','east','up','down')}
        for side,tile in [('north',front),('south',back)]:
            if tile is not None:uv[side]=dict(uv=[0,0],uv_size=[330,330],material_instance=f'p{tile}')
        cubes.append(dict(origin=[round(x,4),round(y-16*layer,4),z],size=[round(w,4),round(h,4),t],uv=uv))
    if layer==0 or layer==4:
        box(-radius,layer*16,-radius,radius*2,16 if not layer else 14,radius*2,1)
    if layer==4:
        w=head['size'][0]*scale
        for y in [66,74]:
            box(-2.2,y,-1.65,4.4,1.35,3.3,11)
            for x in (-2,1.6):box(x,y+.42,-1.91,.4,.45,3.82,9)
        for j in range(1+dual):
            x=2.2 if j else -w-2.2
            # Separate printed skins from the solid rim so cutout UVs cannot erase the edges.
            box(x,64,-.62,w,16,1.24,10,6 if coach else 24+j,7 if coach else 24+j)
            faces=cubes[-1]['uv']
            cubes[-1]['uv']={k:faces[k] for k in ('north','south')}
            from bus_render import COACH_RISE
            rise=16*(COACH_RISE/256 if coach else 92.5/330)
            shoulder=80-rise
            box(x+.04,64,-.62,w-.08,shoulder-64+.02,1.24,10)
            core=cubes[-1]['uv']
            for face in ('north','south','up'):core.pop(face)
            def arc(a):
                return x+w/2+(w/2-.04)*math.cos(a),shoulder+(rise-.08)*math.sin(a)
            for n in range(16):
                ax,ay=arc(math.pi*(1-n/16))
                bx,by=arc(math.pi*(1-(n+1)/16))
                length=math.hypot(bx-ax,by-ay)
                box(ax-.035,ay-.105,-.62,length+.07,.16,1.24,10)
                for face in ("north","south"):cubes[-1]["uv"].pop(face)
                cubes[-1].update(pivot=[ax,ay-64,0],rotation=[0,0,-math.degrees(math.atan2(by-ay,bx-ax))])
    elif layer:
        w=paper['size'][0]*scale
        h=13
        y=21+(layer-1)*h
        if coach:
            box(-w/2,y,-2.5,w,h,5,14,3-layer,6-layer)
        else:
            box(-w/2,y,-2.5,w,h,5,14)
            for face in ('north','south'):cubes[-1]['uv'].pop(face)
            # The back is viewed from the opposite X direction.
            for idx,(left,top,width,height) in enumerate(((0,0,134,76),(134,0,250,76),(0,76,384,68),(0,144,384,256))):
                for face,slot in [('north',3-layer),('south',6-layer)]:
                    x=left if face=='north' else 384-left-width
                    box(-w/2+w*x/384,y+h*(400-top-height)/400,-2.5,w*width/384,h*height/400,5,14,slot*4+idx,slot*4+idx)
                    cubes[-1]['uv']={face:cubes[-1]['uv'][face]}
        for x in (-w/2-.48,w/2):
            box(x,y,-2.86,.48,h,5.72,10)
        for x in (-w/2+.06,w/2-.36):
            for dy in (.55,h-.86):
                for z in (-2.64,2.5):box(x,y+dy,z,.3,.31,.14,11)
        if layer in (1,3):
            edge=y-.45 if layer==1 else y+h
            box(-w/2-.48,edge,-2.86,w+.96,.45,5.72,10)
            box(-1.8,edge-1 if layer==1 else edge+.45,-1.8,3.6,1,3.6,14)
            box(-radius,16 if layer==1 else edge+1.45,-radius,radius*2,3.55 if layer==1 else 64-edge-1.45,radius*2,1)
    key=f'bus{layer}'+('d' if dual else '')
    if coach:
        key+='c'
        for cube in cubes:
            for face in cube['uv'].values():
                if 'material_instance' not in face and face['uv'][0] in (10*20.625+6,14*20.625+6):
                    face['uv'][0]=4*20.625+6
    desc=dict(identifier='geometry.ldsy_'+key,texture_width=330,texture_height=330,
              visible_bounds_width=3,visible_bounds_height=3,visible_bounds_offset=[0,.5,0])
    return dict(description=desc,bones=[dict(name='body',pivot=[0,0,0],cubes=cubes)])
def inject_bus(files,textures):
    if 'panels' not in load():compile_bus(CACHE,CACHE/'empty.log')
    state=load()
    def put(p,v):files[p]=encode(v)
    for pack in ['BP','RP']:
        path=pack+'/manifest.json'
        m=json.loads(files[path])
        m['header'].update(version=version(),description='LDSign · 路牌与公交站牌')
        if pack=='BP':m['dependencies'][0]['version']=version()
        put(path,m)
    files['BP/scripts/bus.js']=(ROOT/'bus.js').read_bytes()
    files['BP/scripts/bus_index.js']=b'export const bus='+encode(dict(routes={k:v[:2] for k,v in state['routes'].items()},slots=state['slots'],active=state['active'],legacy=state['legacy'],owners=state['owners'],panels=state['panels'],heads=state['heads'],repairs=state['repairs'],points=state['points']))
    cat='BP/item_catalog/crafting_item_catalog.json'
    data=json.loads(files[cat])
    group=data['minecraft:crafting_items_catalog']['categories'][0]['groups'][0]
    group['items'].append('ldsy:bus0_0')
    put(cat,data)
    for lang in ('zh_CN','en_US'):
        files[f'RP/texts/{lang}.lang']+='tile.ldsy:bus0_0.name=公交站牌\n'.encode()
    models=[geometry(i) for i in range(5)]+[geometry(4,True)]
    models.extend(geometry(i,coach=True) for i in range(1,5))
    preview=dict(description=dict(identifier='geometry.ldsy_preview',texture_width=16,texture_height=16),
        bones=[dict(name='preview',pivot=[0,0,0],cubes=[dict(origin=[-7,0,-.5],size=[14,16,1],
        uv={side:dict(uv=[0,0],uv_size=[16,16]) for side in ('north','south')})])])
    models.append(preview)
    put('RP/models/blocks/bus.geo.json',{'format_version':'1.12.0','minecraft:geometry':models})
    def png(path,image):
        buf=io.BytesIO()
        save_indexed(image,buf)
        files[path]=buf.getvalue()
    for selected in (False,True):
        icon=Image.new('P',(16,16))
        icon.putpalette([0,0,0,50,54,56,45,145,53,255,255,255])
        d=ImageDraw.Draw(icon)
        d.rectangle((1,1,14,14),2 if selected else 0,1,2)
        if selected:d.line([(4,7),(7,10),(12,5)],3,2)
        png('RP/textures/ui/ldbus_'+('on' if selected else 'off')+'.png',icon)
    metal=Image.new('P',(32,32))
    metal.putpalette([0,0,0,174,174,174,189,70,52,51,44,41,29,119,104])
    for i,color in enumerate([1,1,2,1,4,1,1,1,2,3,2,1,1,1,3,1]):
        ImageDraw.Draw(metal).rectangle((2*i,0,2*i+1,31),color)
    png('RP/textures/blocks/ldbus_frame.png',metal)
    textures['ldbus_frame']=dict(textures='textures/blocks/ldbus_frame')
    # Historical IDs share the blank pole until queued replacements load.
    short={key:'lsb'+format(i,'x') for i,key in enumerate(sorted({k for row in state['tiles'].values() for k in row}))}
    active_ids=set(state['active'])
    emitted={}
    for j in sorted(state['registered'],key=lambda n:n not in active_ids):
        active=j in active_ids
        row=state['slots'][j]
        city=active and row[2:]==['intercity']
        keys=state['tiles'][str(j if active else 0)]
        # Stable registration order keeps the terrain atlas reproducible.
        for key in sorted(set(keys)):
            name=short[key]
            if name not in textures:
                textures[name]=dict(textures='textures/blocks/'+name)
                files['RP/textures/blocks/'+name+'.png']=(CACHE/(key+'.png')).read_bytes()
        for layer in range(5):
            if j>=state['legacy'] and (not layer or (row[2:]!=['intercity'] and layer<4 and len(row[1])<=3-layer)):
                continue
            owner=state['owners'][j][layer-1] if 1<=layer<=3 else state['heads'][j] if layer==4 else j
            id=f'bus{owner}_{layer}'
            pos=state['panels'][j][layer-1] if 1<=layer<=3 else 0
            variants=emitted.setdefault(id,{})
            if pos in variants:continue
            visible=id=='bus0_0'
            menu=dict(category='construction',group=group['group_identifier']['name']) if visible else dict(category='none')
            desc=dict(identifier='ldsy:'+id,menu_category=menu,states={'ldsy:dir':[0,1,2,3]})
            w,t=[(1.5,1.5),(6,3),(6,3),(6,3),(8,1.7)][layer]
            bounds=dict(origin=[-w,0,-t],size=[2*w,16,2*t])
            materials={'*':dict(texture='ldbus_frame',render_method='alpha_test')}
            panels=range(24,len(keys)) if layer==4 else ([4*j+i for j in (3-layer,6-layer) for i in range(4)] if layer else [])
            if city:panels=[6,7] if layer==4 else [3-layer,6-layer]
            for tile in panels:
                materials[f'p{tile}']=dict(texture=short[keys[tile]],render_method='alpha_test')
            c={'minecraft:geometry':models[5+layer if city else 5 if layer==4 and active and state['dual'][j] else layer]['description']['identifier'],
               'minecraft:material_instances':materials,
               'minecraft:selection_box':bounds,'minecraft:collision_box':[bounds],
               'minecraft:destructible_by_mining':dict(seconds_to_destroy=.6)}
            if visible:
                c['minecraft:item_visual']=dict(geometry='geometry.ldsy_preview',material_instances={'*':dict(texture=short[keys[24]],render_method='alpha_test')})
            if visible:c['minecraft:display_name']='tile.ldsy:bus0_0.name'
            perms=[dict(condition=f"q.block_state('ldsy:dir') == {i}",components={'minecraft:transformation':dict(rotation=[0,a,0])}) for i,a in enumerate([0,90,180,-90]) if i]
            if layer==0:
                desc.pop('states')
                perms=[]
            variants[pos]=dict(description=desc,components=c,permutations=perms)
    for id,variants in emitted.items():
        block=variants[min(variants)]
        if max(variants):
            # Keep existing nonzero addresses when only one placed variant survives.
            block['description']['states']['ldsy:panel']=sorted(variants) if len(variants)>1 else [0,max(variants)]
            for pos,variant in sorted(variants.items()):
                if pos!=min(variants):
                    materials=variant['components']['minecraft:material_instances']
                    block['permutations'].append(dict(condition=f"q.block_state('ldsy:panel') == {pos}",
                        components={'minecraft:material_instances':materials}))
        put('BP/blocks/'+id+'.json',{'format_version':'1.26.60','minecraft:block':block})
