import json


def compact_pages(files, pages):
    """Keep all texture aliases, but ship each exact image only once."""
    from io import BytesIO
    from PIL import Image
    seen={}
    for alias,path in pages.items():
        key='RP/'+path+'.png'
        raw=files[key]
        image=Image.open(BytesIO(raw))
        rgba=image.convert('RGBA')
        identity=(image.size,rgba.tobytes())
        if identity in seen:
            pages[alias]=seen[identity]
            del files[key]
            continue
        seen[identity]=path
        if image.mode!='P':continue
        # The Chinese glyph sheets use sparse indices 0 and 255. Remap
        # both the palette and alpha before reducing the PNG bit depth.
        used=sorted(i for _,i in image.getcolors())
        bits=next(b for b in (1,2,4,8) if len(used)<=2**b)
        if bits>=raw[24]:continue
        lut=[0]*256
        for index,old in enumerate(used):lut[old]=index
        compact=image.point(lut)
        compact.info.clear()
        palette=image.getpalette()
        compact.putpalette(bytes(v for i in used for v in palette[3*i:3*i+3]))
        alpha=image.info.get('transparency')
        if isinstance(alpha,int):
            if alpha in used:compact.info['transparency']=lut[alpha]
        elif isinstance(alpha,bytes):
            compact.info['transparency']=bytes(alpha[i] if i<len(alpha) else 255 for i in used)
        buf=BytesIO()
        compact.save(buf,'PNG',bits=bits,optimize=True)
        candidate=buf.getvalue()
        if len(candidate)<len(raw) and Image.open(BytesIO(candidate)).convert('RGBA').tobytes()==identity[1]:
            files[key]=candidate


def inject(files, textures, root):
    def put(path, data):
        files[path] = json.dumps(data, separators=(',', ':')).encode()

    for pack in ['BP','RP']:
        path = pack+'/manifest.json'
        manifest = json.loads(files[path])
        manifest['header']['version'] = [1,10,len(json.loads((root/'order.json').read_bytes()))-160]
        if pack == 'BP':
            manifest['dependencies'][0]['version'] = [1,10,len(json.loads((root/'order.json').read_bytes()))-160]
        put(path, manifest)
    for axis in ['e','n','be','bn']:
        key = 'custom_'+axis
        textures[key] = {'textures':'textures/blocks/'+key}
        block = json.loads(files['BP/blocks/nanshuncheng.json'])
        b = block['minecraft:block']
        b['description'] = {'identifier':'ldsy:'+key}
        c = b['components']
        c['minecraft:material_instances']['*']['texture'] = key
        if axis.endswith('n'):
            c['minecraft:transformation'] = {'rotation':[0,-90,0]}
        b['description']['menu_category']=dict(category='none')
        b['description']['states']={'ldsy:end':[0,1,2]}
        b['permutations']=[]
        for j,end in enumerate('sn' if axis.endswith('n') else 'we',1):
            tex=key+'_'+end
            textures[tex]={'textures':'textures/blocks/'+tex}
            b['permutations'].append(dict(condition=f"q.block_state('ldsy:end') == {j}",
                components={'minecraft:material_instances':{'*':dict(texture=tex,render_method='opaque')}}))
        put('BP/blocks/'+key+'.json',block)

    group='ldsy:signs'
    labels={'pole':'临东路牌杆','custom_e':'临东路牌 蓝色','custom_n':'临东路牌 绿色','custom_be':'临东路牌 棕色'}
    lang=[group+'=临东路牌']
    for key in ['nanshuncheng','qingniannan','live','live_ns',*labels]:
        path=f'BP/blocks/{key}.json'
        data=json.loads(files[path])
        desc=data['minecraft:block']['description']
        desc['menu_category']=dict(category='none')
        if key in labels:
            desc['menu_category']=dict(category='construction',group=group)
            lang.append(f'tile.ldsy:{key}.name={labels[key]}')
            data['minecraft:block']['components']['minecraft:display_name']=f'tile.ldsy:{key}.name'
        put(path,data)
    put('BP/item_catalog/crafting_item_catalog.json',{'format_version':'1.21.60','minecraft:crafting_items_catalog':{
        'categories':[dict(category_name='construction',groups=[dict(group_identifier=dict(icon='ldsy:custom_e',name=group),items=['ldsy:'+k for k in labels])])]}})
    put('RP/texts/languages.json',['en_US','zh_CN'])
    for locale in ['zh_CN','en_US']:files[f'RP/texts/{locale}.lang']=('\n'.join(lang)+'\n').encode()

    files['BP/scripts/glyphs.js'] = b'export const glyphs='+ (root/'glyphs.json').read_bytes()
    files['BP/scripts/compose.js'] = (root/'compose.js').read_bytes()
    props={}
    def prop(key,maximum):
        props['ldsy:'+key]=dict(type='int',range=[0,maximum],default=0,client_sync=True)
    for i in range(12):prop(f'c{i}',16777215)
    for i in range(11):prop(f't{i}',2097151)
    for k,n in [('length',24),('count',32),('axis',1),('color',2)]:prop(k,n)
    put('BP/entities/label.json',{'format_version':'1.21.0','minecraft:entity':{
        'description':dict(identifier='ldsy:label',is_spawnable=False,is_summonable=True,properties=props),
        'components':{'minecraft:persistent':{},'minecraft:physics':dict(has_gravity=False,has_collision=False),
                      'minecraft:collision_box':dict(width=0,height=0),
                      'minecraft:pushable':dict(is_pushable=False,is_pushable_by_piston=False),
                      'minecraft:damage_sensor':{'triggers':[{'cause':'all','deals_damage':False}]}}}})
    # Keep a single temporary entity. Decode two 12-bit glyphs or three
    # 7-bit ASCII offsets per synced property. Each face has its own pivot.
    from layout import advance
    glyphs=json.loads((root/'glyphs.json').read_bytes())
    count=len(glyphs)
    digit_ids=[i for i,(c,_) in enumerate(glyphs,1) if c in '0123456789']
    ranges=[]
    for code in digit_ids:
        if ranges and ranges[-1][1]+1==code:
            ranges[-1][1]=code
        else:
            ranges.append([code,code])
    pages={f'p{i}':f'textures/entity/cn{i}' for i in range((count+111)//16)}
    cn=['Texture.'+k for k in pages]
    en=[]
    for color in range(3):
        for i in range(95):
            k=f'en{color}_{i}'
            pages[k]='textures/entity/'+k
            en.append('Texture.'+k)
    compact_pages(files,pages)
    models,aliases,controllers,refs=[],{},{},[]
    bones={}
    pre=["v.ns=q.property('ldsy:axis');"]
    # Use template layout coordinates. Each source pixel spans 30/256 block units.
    for row,n,sz,limit,baseline in [('c',24,30,164,34),('t',32,14,176,59)]:
        primary=row=='c'
        length="q.property('ldsy:length')" if primary else "q.property('ldsy:count')"
        chunk,radix=(2,4096) if primary else (3,128)
        pre.append(f'v.{row}w=0;')
        for i in range(n):
            k=f'{row}{i}'
            code=f"math.mod(math.floor(q.property('ldsy:{row}{i//chunk}')/{radix**(i%chunk)}),{radix})"
            pre.append(f'v.{k}={code};')
            # Width classes follow the road template, including narrow punctuation.
            a=f'v.{k}a'
            pre.append(f'{a}=v.{k}-{count+1 if primary else 0};')
            if primary:
                digits='||'.join(f'(v.{k}>={lo}&&v.{k}<={hi})' for lo,hi in ranges)
                pre.append(f'v.{k}digit=({digits}||({a}>=16&&{a}<=25));')
                # Dictionary digits use the same width class as ASCII digits.
                pre.append(f'{a}=v.{k}digit?16:{a};')
                if i:
                    pre.append(f'v.{k}skip=v.c{i-1}skip+((v.c{i-1}digit&&v.{k}digit&&{i}<{length})?1:0);')
                else:
                    pre.append('v.c0skip=0;')
            narrow='||'.join(f'{a}=={ord(c)-32}' for c in ',.;:!?')
            pre.append(f'v.{k}w={i}<{length}?{sz}*({a}<0?1:({a}==0?0.34:(({narrow})?0.38:((({a}>=33&&{a}<=58)||({a}>=16&&{a}<=25))?0.62:0.56)))):0;')
            pre.append(f'v.{k}mid=v.{row}w+v.{k}w*0.5;v.{row}w=v.{row}w+v.{k}w;')
        pre.append(f'v.{row}s=math.round(1000*math.min(1,{limit}/math.max(1,v.{row}w)))/1000;')
        pre.append(f'v.{row}gap=math.round(1000*math.clamp(({limit}-v.{row}w)/math.max(1,{length}-1),0,{9 if primary else 0}))/1000;')
        for i in range(n):
            k=f'{row}{i}'
            ctrl='controller.render.ldsy_'+k
            refs.append({ctrl:f'{length}>{i} && v.{k}>0'})
            tracking=f'{i}-({length}-1)*0.5'
            if primary:
                tracking+=f'-v.{k}skip+v.c{n-1}skip*0.5'
            mid=f'((v.{k}mid-v.{row}w*0.5+({tracking})*v.{row}gap)*v.{row}s*0.1171875)'
            scale=f'v.{row}s'
            for sign,tag in [(1,'front'),(-1,'back')]:
                bones[k+tag]=dict(position=[f'{sign}*{mid}*(1-v.ns)',0,f'{-sign}*{mid}*v.ns'],
                    scale=[f'v.ns?1:{scale}',1,f'v.ns?{scale}:1'])
            arr=[]
            for axis in range(2):
                for tile in range(16 if primary else 1):
                    name='slot'+str(len(models))
                    aliases[name]='geometry.ldsy_'+name
                    arr.append('Geometry.'+name)
                    tw=128 if primary else 32
                    u,v=tile%4*32,tile//4*32
                    size=(32 if primary else 16)*30/256
                    y=8-(baseline+(6 if primary else 4))*30/256
                    parts=[]
                    for sign,tag in [(1,'front'),(-1,'back')]:
                        z=-.81 if sign==1 else .77
                        side=('west' if axis else 'north') if sign==1 else ('east' if axis else 'south')
                        cube=dict(origin=[z,y,-size/2] if axis else [-size/2,y,z],
                                  size=[.04,size,size] if axis else [size,size,.04],
                                  uv={side:dict(uv=[u+32*axis,v],uv_size=[-32 if axis else 32,32])})
                        parts.append(dict(name=k+tag,pivot=[0,0,0],cubes=[cube]))
                    models.append(dict(description=dict(identifier=aliases[name],texture_width=tw,texture_height=tw,
                        visible_bounds_width=3,visible_bounds_height=2,visible_bounds_offset=[0,0,0]),bones=parts))
            index=f'16*v.ns+math.mod(v.{k},16)' if primary else 'v.ns'
            tex=f'math.floor(v.{k}/16)' if primary else f"95*q.property('ldsy:color')+v.{k}"
            controllers[ctrl]=dict(arrays={'geometries':{'Array.models':arr},'textures':{'Array.tex':cn if primary else en}},
                geometry=f'Array.models[{index}]',materials=[{'*':'Material.default'}],textures=[f'Array.tex[{tex}]'])
    aliases['default']=aliases['slot0']
    pages['default']=pages['p0']
    put('RP/models/entity/label.geo.json',{'format_version':'1.12.0','minecraft:geometry':models})
    put('RP/animations/label.animation.json',dict(format_version='1.8.0',animations={'animation.ldsy.layout':dict(loop=True,bones=bones)}))
    put('RP/render_controllers/label.json',dict(format_version='1.10.0',render_controllers=controllers))
    put('RP/entity/label.entity.json',{'format_version':'1.10.0','minecraft:client_entity':{
        'description':dict(identifier='ldsy:label',materials=dict(default='entity_alphatest'),
            textures=pages,geometry=aliases,render_controllers=refs,animations=dict(layout='animation.ldsy.layout'),
            scripts=dict(pre_animation=pre,animate=['layout']))}})
