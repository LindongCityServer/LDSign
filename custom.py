import json


def inject(files, textures, root):
    def put(path, data):
        files[path] = json.dumps(data, separators=(',', ':')).encode()

    for pack in ['BP','RP']:
        path = pack+'/manifest.json'
        manifest = json.loads(files[path])
        manifest['header']['version'] = [1,2,3]
        if pack == 'BP':
            manifest['dependencies'][0]['version'] = [1,2,3]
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
    pages = {f'p{i}':f'textures/entity/page{i}' for i in range(len(json.loads((root/'glyphs.json').read_bytes()))//16+1)}
    for path in pages.values():
        files['RP/'+path+'.png']
    models, aliases, controllers, refs = [], {}, {}, []
    for axis in range(2):
        for j in range(11):
          for tile in range(16):
            key = 'slot'+str(len(models))
            aliases[key] = 'geometry.ldsy_'+key
            direction = -1 if axis else 1
            x = direction*(j-5)*1.58
            uv = [(tile%4+axis)*32, tile//4*64+256*axis]
            cubes = [dict(origin=[sign*x-1.56,0.5,z],size=[3.12,7.5,0.04],
                          uv={side:dict(uv=uv,uv_size=[direction*32,64])})
                     for side,sign,z in [('north',1,-0.81),('south',-1,0.77)]]
            models.append(dict(description=dict(identifier=aliases[key],texture_width=128,texture_height=512,
                visible_bounds_width=3,visible_bounds_height=2,visible_bounds_offset=[0,0,0]),
                bones=[dict(name='label',pivot=[0,0,0],rotation=[0,-90*axis,0],cubes=cubes)]))
    for i in range(6):
        key = 'controller.render.ldsy_'+str(i)
        g = f"q.property('ldsy:g{i}')"
        refs.append({key:g+' > 0'})
        index = f"11*q.property('ldsy:axis')+{6+2*i}-q.property('ldsy:length')"
        controllers[key] = dict(arrays={'geometries':{'Array.slots':['Geometry.'+s for s in aliases]},
                                        'textures':{'Array.pages':['Texture.'+s for s in pages]}},
            geometry=f"Array.slots[16*({index})+math.mod({g},16)]",
            materials=[{'*':'Material.default'}],textures=[f'Array.pages[math.floor({g}/16)]'])
    aliases['default']=aliases['slot0']
    pages['default']=pages['p0']
    put('RP/models/entity/label.geo.json',{'format_version':'1.12.0','minecraft:geometry':models})
    put('RP/render_controllers/label.json',dict(format_version='1.10.0',render_controllers=controllers))
    put('RP/entity/label.entity.json',{'format_version':'1.10.0','minecraft:client_entity':{
        'description':dict(identifier='ldsy:label',materials=dict(default='entity_alphatest'),
            textures=pages,geometry=aliases,render_controllers=refs)}})
