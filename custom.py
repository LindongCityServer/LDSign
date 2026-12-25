import json


def inject(files, textures, root):
    def put(path, data):
        files[path] = json.dumps(data, separators=(',', ':')).encode()

    for pack in ['BP','RP']:
        path = pack+'/manifest.json'
        manifest = json.loads(files[path])
        manifest['header']['version'] = [1,2,0]
        if pack == 'BP':
            manifest['dependencies'][0]['version'] = [1,2,0]
        put(path, manifest)
    for axis in 'en':
        key = 'custom_'+axis
        textures[key] = {'textures':'textures/blocks/'+key}
        block = json.loads(files['BP/blocks/nanshuncheng.json'])
        b = block['minecraft:block']
        b['description'] = {'identifier':'ldsy:'+key}
        c = b['components']
        c['minecraft:material_instances']['*']['texture'] = key
        if axis == 'n':
            c['minecraft:transformation'] = {'rotation':[0,-90,0]}
        put('BP/blocks/'+key+'.json',block)

    files['BP/scripts/glyphs.js'] = b'export const glyphs='+ (root/'glyphs.json').read_bytes()
    files['BP/scripts/compose.js'] = (root/'compose.js').read_bytes()
    props = {f'ldsy:g{i}':dict(type='int',range=[0,4095],default=0,client_sync=True) for i in range(6)}
    props['ldsy:length'] = dict(type='int',range=[2,6],default=2,client_sync=True)
    props['ldsy:axis'] = dict(type='int',range=[0,1],default=0,client_sync=True)
    put('BP/entities/label.json',{'format_version':'1.21.0','minecraft:entity':{
        'description':dict(identifier='ldsy:label',is_spawnable=False,is_summonable=True,properties=props),
        'components':{'minecraft:persistent':{},'minecraft:physics':dict(has_gravity=False,has_collision=False),
                      'minecraft:collision_box':dict(width=0,height=0),
                      'minecraft:pushable':dict(is_pushable=False,is_pushable_by_piston=False),
                      'minecraft:damage_sensor':{'triggers':[{'cause':'all','deals_damage':False}]}}}})
    put('RP/materials/label.material',{'materials':{'version':'1.0.0',
        'ldsy_text:entity_alphatest':{'+defines':['USE_UV_ANIM']}}})
    models, aliases, controllers, refs = [], {}, {}, []
    for axis in range(2):
        for j in range(11):
            key = 'slot'+str(axis*11+j)
            aliases[key] = 'geometry.ldsy_'+key
            x = (j-5)*1.85
            cubes = [dict(origin=[sign*x-1.8,0.9,z],size=[3.6,6.7,0.02],
                          uv={side:dict(uv=[0,0],uv_size=[32,32])})
                     for side,sign,z in [('north',1,-0.78),('south',-1,0.76)]]
            models.append(dict(description=dict(identifier=aliases[key],texture_width=2048,texture_height=2048,
                visible_bounds_width=3,visible_bounds_height=2,visible_bounds_offset=[0,0,0]),
                bones=[dict(name='label',pivot=[0,0,0],rotation=[0,-90*axis,0],cubes=cubes)]))
    for i in range(6):
        key = 'controller.render.ldsy_'+str(i)
        g = f"q.property('ldsy:g{i}')"
        refs.append({key:g+' > 0'})
        controllers[key] = dict(arrays={'geometries':{'Array.slots':['Geometry.'+s for s in aliases]}},
            geometry=f"Array.slots[11*q.property('ldsy:axis')+{6+2*i}-q.property('ldsy:length')]",
            materials=[{'*':'Material.default'}],textures=['Texture.default'],
            uv_anim=dict(offset=[f'math.mod({g},64)/64',f'math.floor({g}/64)/64'],scale=[1,1]))
    put('RP/models/entity/label.geo.json',{'format_version':'1.12.0','minecraft:geometry':models})
    put('RP/render_controllers/label.json',dict(format_version='1.10.0',render_controllers=controllers))
    put('RP/entity/label.entity.json',{'format_version':'1.10.0','minecraft:client_entity':{
        'description':dict(identifier='ldsy:label',materials=dict(default='ldsy_text'),
            textures=dict(default='textures/entity/glyphs'),geometry=aliases,render_controllers=refs)}})
