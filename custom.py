import json


def inject(files, textures, root):
    def put(path, data):
        files[path] = json.dumps(data, separators=(',', ':')).encode()

    for pack in ['BP','RP']:
        path = pack+'/manifest.json'
        manifest = json.loads(files[path])
        manifest['header']['version'] = [1,3,len(json.loads((root/'order.json').read_bytes()))-160]
        if pack == 'BP':
            manifest['dependencies'][0]['version'] = [1,3,len(json.loads((root/'order.json').read_bytes()))-160]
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
        put('BP/blocks/'+key+'.json',block)

    group='ldsy:signs'
    labels={'pole':'临东路牌杆','custom_e':'临东路牌 蓝色','custom_n':'临东路牌 绿色','custom_be':'临东路牌 棕色'}
    lang=[group+'=临东路牌']
    for key in ['nanshuncheng','qingniannan','live','live_ns',*labels]:
        path=f'BP/blocks/{key}.json'
        data=json.loads(files[path])
        desc=data['minecraft:block']['description']
        desc.pop('menu_category',None)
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
    props = {f'ldsy:g{i}':dict(type='int',range=[0,4095],default=0,client_sync=True) for i in range(6)}
    props['ldsy:length'] = dict(type='int',range=[2,6],default=2,client_sync=True)
    props['ldsy:axis'] = dict(type='int',range=[0,1],default=0,client_sync=True)
    for i in range(12):
        props[f'ldsy:t{i}']=dict(type='int',range=[0,4095],default=0,client_sync=True)
    props['ldsy:count']=dict(type='int',range=[0,24],default=0,client_sync=True)
    props['ldsy:color']=dict(type='int',range=[0,2],default=0,client_sync=True)
    put('BP/entities/label.json',{'format_version':'1.21.0','minecraft:entity':{
        'description':dict(identifier='ldsy:label',is_spawnable=False,is_summonable=True,properties=props),
        'components':{'minecraft:persistent':{},'minecraft:physics':dict(has_gravity=False,has_collision=False),
                      'minecraft:collision_box':dict(width=0,height=0),
                      'minecraft:pushable':dict(is_pushable=False,is_pushable_by_piston=False),
                      'minecraft:damage_sensor':{'triggers':[{'cause':'all','deals_damage':False}]}}}})
    pages = {f'p{i}':f'textures/entity/cn{i}' for i in range(len(json.loads((root/'glyphs.json').read_bytes()))//16+1)}
    for path in pages.values():
        files['RP/'+path+'.png']
    models, aliases, controllers, refs = [], {}, {}, []
    def model(axis,x,w,y,h,uv,size,tw,th):
        key='slot'+str(len(models))
        aliases[key]='geometry.ldsy_'+key
        cubes=[]
        for sign,side in [(1,'west' if axis else 'north'),(-1,'east' if axis else 'south')]:
            z=-.81 if sign==1 else .77
            u=sign*x-w/2
            origin=[z,y,-sign*x-w/2] if axis else [u,y,z]
            cubes.append(dict(origin=origin,size=[.04,h,w] if axis else [w,h,.04],
                              uv={side:dict(uv=uv,uv_size=size)}))
        models.append(dict(description=dict(identifier=aliases[key],texture_width=tw,texture_height=th,
            visible_bounds_width=3,visible_bounds_height=2,visible_bounds_offset=[0,0,0]),
            bones=[dict(name='label',pivot=[0,0,0],cubes=cubes)]))
        return 'Geometry.'+key
    cn=[model(a,(j-5)*1.58,3.12,2.85,4.65,[t%4*32,t//4*32],[32,32],128,128)
        for a in range(2) for j in range(11) for t in range(16)]
    latin=[model(a,(j-23)*.42,.84,.64,2.04,[1,1],[30,30],32,32)
           for a in range(2) for j in range(47)]
    from freeze import ABC
    chinese=['Texture.'+s for s in pages]
    letters=[]
    for color in range(3):
        for i in range(len(ABC)):
            key=f'en{color}_{i}'
            pages[key]='textures/entity/'+key
            letters.append('Texture.'+key)
    for i in range(24):
        key=f'controller.render.ldsy_letter{i}'
        pair=f"q.property('ldsy:t{i//2}')"
        code=f'math.floor({pair}/64)' if i%2 else f'math.mod({pair},64)'
        refs.append({key:f"q.property('ldsy:count')>{i} && {code}>0"})
        controllers[key]=dict(arrays={'geometries':{'Array.latin':latin},'textures':{'Array.letters':letters}},
            geometry=f"Array.latin[47*q.property('ldsy:axis')+{24+2*i}-q.property('ldsy:count')]",
            materials=[{'*':'Material.default'}],textures=[f"Array.letters[{len(ABC)}*q.property('ldsy:color')+{code}]"])
    for i in range(6):
        key = 'controller.render.ldsy_'+str(i)
        g = f"q.property('ldsy:g{i}')"
        refs.append({key:g+' > 0'})
        index = f"11*q.property('ldsy:axis')+{6+2*i}-q.property('ldsy:length')"
        controllers[key] = dict(arrays={'geometries':{'Array.slots':cn},
                                        'textures':{'Array.pages':chinese}},
            geometry=f"Array.slots[16*({index})+math.mod({g},16)]",
            materials=[{'*':'Material.default'}],textures=[f'Array.pages[math.floor({g}/16)]'])
    aliases['default']=aliases['slot0']
    pages['default']=pages['p0']
    put('RP/models/entity/label.geo.json',{'format_version':'1.12.0','minecraft:geometry':models})
    put('RP/render_controllers/label.json',dict(format_version='1.10.0',render_controllers=controllers))
    put('RP/entity/label.entity.json',{'format_version':'1.10.0','minecraft:client_entity':{
        'description':dict(identifier='ldsy:label',materials=dict(default='entity_alphatest'),
            textures=pages,geometry=aliases,render_controllers=refs)}})
