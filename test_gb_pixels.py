"""Offline comparison against the built RP. Run after pack.py on a trusted local build."""
from gb_render import MENU,example,browser,split,Image,io,json,Path,base64
from zipfile import ZipFile
from PIL import ImageChops
from gb_words import raster_script,as_js
from gb_render import PALETTE
from gb_bake import variants
rows=[['1',['善邻路','东边城街','小河沿路','大东路','北','Shanlin Rd.','Dongbiancheng St.','Xiaoheyan Rd.','','','','津桥路','Jinqiao Rd.','0.8 km','长安路','','',''],0,2,2],['LD',['北海街','左行','天后宫路','八王寺街','东','Beihai St.','','Tianhougong Rd.','观泉路','','大北街','联合路'],0,1,2,2],example('1'),example('LD')]+[["LD",["高浪快速路","锡沪路","金鸡湖大道","中华路 江东快速路","西","SHIFU ROAD","JINGWEI STREET","CAITA STREET","李家坟客运站","兴东隧道","彩塔公园","建业街","沪闵高架路","HUMIN GAOJIALU","999 km","","","",""],0,3,2]]
rows.extend([['LD',example('LD')[1][:4]+[heading]+example('LD')[1][5:],0,d,1,m]
             for d,heading in enumerate('北西南东')
             for m in (0,1,2,4,3,5,6,8,16,2048,0xfe0)])
edge=['1',['路'*15,'街'*15,'市'*15,'道'*5,'东','','','','','',''],0,0,1]
rows.append(edge)
rows.append(['LD',['亳'*15,'亟'*15,'丞'*15,'丐'*5,'北','','','','','','','建业街'],0,1,2])
rows.append(['LD',['临东路','市府大路','青年大街','北海街','南','Lindong Rd.','Shifu Rd.','Qingnian St.','','','','自定义','爱景街','Aijing St.','0.8 km','中街','2 km','20 m','1 km'],0,0,2])
rows.append(['1',['东','北','南','西','东','','','','站','站','站','东','','10 km','东','10 m','0.1 km','9 m'],0,3,16])
rows.append(['1',['路','东','西','街','南','AB.'*10,'a1b'*10,'BC'*10,'','',''],0,0,1])
rows.extend([k,['爱景街111111','AIJING St',d],0,0,1] for k in ('AJ','AJ2') for d in '东西南北')
for i in MENU:
    if i in ('LD','1','5'):continue
    for row,choice in variants(i):
        rows.append(row)
        v=row[1][:]
        from gb_bake import axes
        for j,(label,val,*opts) in enumerate(MENU[i][3]):
            if j in axes.get(i,[]):continue
            if opts:
                v[j]=next((a for a in opts[0] if a!=val),val)
            elif val.isdigit():v[j]='1' if i=='26' else '18'
            elif val.startswith(('G','S')):v[j]='G118'
            elif val.endswith('km'):v[j]='1km'
            elif not val:v[j]='A'
            elif val.isascii():v[j]='Rd'
            else:v[j]='临东'
        if v!=row[1]:
            changed=[i,v,*row[2:]]
            rows.append(changed)
            if choice==next(variants(i))[1]:
                rows.append(changed+[1<<next(j for j in range(len(v)) if v[j]!=row[1][j])])
rows.append(['31',['联邦大道快速路','浑南','被官屯','0.8km'],1,0,1])
# Exercise every template/axis with both distance suffixes.
for i,(_,_,_,defs) in MENU.items():
    for row,choice in variants(i):
        if not any('距离' in f[0] for f in defs):continue
        for unit,value in [('km','0.8'),('m','800')]:
            v=row[1][:]
            for j,(label,*_) in enumerate(defs):
                if '距离' not in label:continue
                if i in ('75','76','70'):v[j:j+2]=[value,unit]
                else:v[j]=value+unit
            rows.append([i,v,*row[2:]])
def custom_cases():
    for j,i in enumerate(MENU):
        for mode in range(3):
            for k in (range(6) if mode else [0]):
                row=example(i)
                old=row[2];row[2]=0 if i=='F' else j%2
                kind=['G15','G105','S203','X008','Y002','建业街'][k]
                config=[mode,k,kind,'汕头 深圳','西' if j%3 else '','东' if j%4 else '',(j+k+mode)%12,'入口','0.8 km',old]
                yield row+[(1<<29) if i.isdigit() and 42<=int(i)<=51 else 0,config]
    for a in range(12):
        for mask in range(4):
            yield example('29')+[0,[2,0,'S11','汕头  深圳','西' if mask&1 else '','东' if mask&2 else '',a,'入口','500 m',1]]
rows.extend(custom_cases())
for i in ('1','LD'):
    for mask in (1<<25,7<<25):
        row=example(i)
        row[1][0]='快速路'
        row[1].extend(['上游大街','Upstream St.','1 km','','500 m','',''])
        rows.append(row+[mask])
for i in ('1','LD'):
    for ends in range(1,8):
        for hide in (0,1,2,4):
            rows.append(example(i)+[(ends<<25)|hide])
rows.extend([k,['爱景街111111','AIJING St',d],0,0,1] for k in ('AJ','AJ2') for d in '东西南北')
for i in MENU:
    row=example(i)
    old=row[2];row[2]=0 if i=='F' else 1
    rows.append(row+[(1<<29) if i.isdigit() and 42<=int(i)<=51 else 0,[0,0,'G15','','','',0,'','',old,0,'Lindong Rd.']])
    rows.append(row+[(1<<29) if i.isdigit() and 42<=int(i)<=51 else 0,[2,0,'S17','汕头 深圳','西','东',9,'入口','500 m',old,0,'Shantou Shenzhen']])
rows.extend(['6',[text],5,0,1] for text in ('建业街','临东路','A123','临东路 123','东'*32))
rows.extend(['AJ',['骆家堡路','LUOJIAPU ROAD',d],0,0,1] for d in '东西南北')
rows.extend(['AJ2',['铁工二街','TIEGONG 2 St.',d],0,0,1,mask] for d in '东西南北' for mask in (0,1,2,4))
def check_bounds(z,art,get):
    from gb_fields import catalog
    _,_,_,tables,layouts=catalog()
    profiles={geom['description']['identifier']:geom['bones'][0]['cubes'][:-1] for geom in get('models/blocks/gb_carriers.geo')['minecraft:geometry']}
    model=[]
    for batch in (0,1):
        desc=json.loads(z.read('BP/blocks/panel'+str(batch)+'.json'))['minecraft:block']
        ids=[desc['components']['minecraft:geometry']]+[p['components']['minecraft:geometry'] for p in desc['permutations'] if 'minecraft:geometry' in p['components']]
        model.extend(profiles[k] for k in ids)
    assert len(model)==29
    m=art[5]
    def bounds(parts,w,h):
        factor=min(1,120/max(w,h)) if w*h<=3*4096 else 1
        xs=[];ys=[]
        for dx,dy,profile in parts:
            cx,cy=(w/2,h/2) if w*h<=3*4096 else (dx*64+32,h-32-dy*64)
            for cube in model[profile]:
                for end in (0,1):
                    x,y,_=[a+end*b for a,b in zip(cube['origin'],cube['size'])]
                    xs.append(cx+x*4/factor)
                    ys.append(cy-(y-8)*4/factor)
        return [min(xs),min(ys),max(xs),max(ys)]
    count=0
    for i,(_,table) in tables.items():
        for choice,(layout,_,_) in table.items():
            w,h,boards=layouts[layout]
            idx=art[1][i][1][choice][0]
            ref=m['map'][idx]
            parts=m['pool'][ref] if ref>=0 else m[MENU[i][2]+'/'+choice[0]]
            actual=bounds(parts,w,h)
            expected=[fn(col) for col,fn in zip(zip(*boards),(min,min,max,max))]
            err=max(abs(a-b) for a,b in zip(actual,expected))
            assert err<=(0 if i=='50' else 2), (i,choice,actual,expected)
            count+=1
    for key,ref in m['custom'].items():
        w,h=[64*int(n) for n in key.split('/')[0].split('×')]
        assert bounds(m['pool'][ref],w,h)==[0,0,w,h],key
    print('Plate bounds:',len(tables),'templates,',count,'variants,',len(m['custom']),'custom sizes/colours')

with ZipFile('dist/LDSign-Glyphs.mcaddon') as z,browser() as render:
    def get(path):return json.loads(z.read('RP/'+path+'.json'))
    desc=get('entity/gb.entity')['minecraft:client_entity']['description']
    bones=get('animations/gb.animation')['animations']['animation.ldsy.gb']['bones']
    controllers=get('render_controllers/gb')['render_controllers']
    geos={model['description']['identifier']:model['bones'][-1]['cubes'][0]['uv']['north']
          for model in get('models/entity/gb.geo')['minecraft:geometry']}
    art=json.loads(z.read('BP/scripts/gb_art.js').split(b'=',1)[1])
    check_bounds(z,art,get)
    page=render.page
    # Execute only the packed client's expressions, sampling its paginated textures.
    src=raster_script().split('const png=')[0].replace('window.junctionInk','window.replay')
    src+=r"""
    return ([i,values,c,d,r,mask,config])=>{
      const row=[i,values,c,d,r,mask,config],dim=menu[i][2].split('×').map(Number)
      const packed=previewData(row,...dim)
      const q={property:n=>packed[n.slice(5)]}
      const math={min:Math.min,max:Math.max,mod:(a,b)=>a%b,floor:Math.floor}
      const v={},list=[]
    """
    src+='\n'.join(as_js(s) for s in desc['scripts']['pre_animation'])
    for item in desc['render_controllers']:
        name,cond=next(iter(item.items()))
        key=name.split('ldsy_gb_')[1]
        ctl=controllers[name]
        if key.startswith('face'):
            src+='\nif('+cond+')list.push(['+json.dumps(ctl['arrays']['textures']['Array.faces'])+'['+ctl['textures'][0].split('[',1)[1]+']);'
            continue
        if not key.startswith(('frame','badge','han','lat','sym','alias','compass','unit','wipe')):continue
        plane=bones[key]
        tex=ctl['textures'][0]
        if tex.startswith('Array.'):tex=json.dumps(next(iter(ctl['arrays']['textures'].values())))+'['+tex.split('[',1)[1]
        else:tex=json.dumps(tex)
        assert 'uv_anim' not in ctl and ctl['materials']==[{'*':'Material.default'}]
        def face(ref):return geos[desc['geometry'][ref.split('.')[1]]]
        model=ctl['geometry']
        if model.startswith('Array.cells['):
            cells=ctl['arrays']['geometries']['Array.cells']
            assert len(cells) in (8,32)
            height=16 if len(cells)==8 else 4
            for j,ref in enumerate(cells):
                assert face(ref)==dict(uv=[2*(j%8),height*(j//8)],uv_size=[2,height])
            index=model[len('Array.cells['):-1]
            crop=[f'({index})/8','0','.125','1'] if height==16 else [f'math.mod({index},8)/8',f'math.floor(({index})/8)/4','.125','.25']
        else:
            uv=face(model)
            crop=[str(t/16) for t in uv['uv']+uv['uv_size']]
        col=ctl.get('overlay_color',{})
        tint='('+col['a']+')?['+','.join(str(col[k]) for k in 'rgb')+'].map(c=>Math.round(c*255)):null' if col else 'null'
        args=[tex]+crop+plane['position'][:2]+plane['scale'][:2]+[tint]
        src+='\nif('+cond+')list.push(['+','.join(args)+']);'
    src+='\nreturn list}})()'
    page.add_script_tag(content=src)
    page.evaluate('window.sprites={}')
    seen=set()
    for row in rows:
        plan=page.evaluate('row=>replay(row)',row)
        incoming={}
        for name,*_ in plan:
            if name in seen:continue
            raw=z.read('RP/'+desc['textures'][name.split('.')[1]]+'.png')
            incoming[name]=base64.b64encode(raw).decode()
            seen.add(name)
        frame=page.evaluate("""async ([incoming,plan,width,h,base])=>{
         for(const [key,data] of Object.entries(incoming)){
          const im=sprites[key]=new Image();im.src='data:image/png;base64,'+data;await im.decode()
         }
         const canvas=document.createElement('canvas');canvas.width=width;canvas.height=h
         const ctx=canvas.getContext('2d',{willReadFrequently:true});ctx.imageSmoothingEnabled=false
         ctx.fillStyle='#'+base;ctx.fillRect(0,0,width,h)
         for(const [name,u,v,a,b,x,y,w,t,black] of plan){
          const im=sprites[name]
          if(u===undefined){ctx.drawImage(im,0,0);continue}
          const X=32+4*x-32*w,Y=h-32-4*y-32*t
          if(black){
           const m=document.createElement('canvas');m.width=64*w;m.height=64*t
           const g=m.getContext('2d',{willReadFrequently:true});g.imageSmoothingEnabled=false
           g.drawImage(im,u*im.width,v*im.height,a*im.width,b*im.height,0,0,m.width,m.height)
           g.globalCompositeOperation='source-in';g.fillStyle='rgb('+black.join(',')+')';g.fillRect(0,0,m.width,m.height)
           ctx.drawImage(m,X,Y)
          }else ctx.drawImage(im,u*im.width,v*im.height,a*im.width,b*im.height,X,Y,64*w,64*t)
         }
         return canvas.toDataURL().split(',')[1]
        }""",[incoming,plan,*[64*int(v) for v in MENU[row[0]][2].split('×')],PALETTE[row[2]]])
        live=Image.open(io.BytesIO(base64.b64decode(frame))).convert('RGB')
        layers=split(render.scene(row)[0],row[2])
        frozen=Image.open(io.BytesIO(layers[0])).convert('RGBA')
        for raw in layers[1:]:frozen.alpha_composite(Image.open(io.BytesIO(raw)).convert('RGBA'))
        if row[0] in ('LD','1') and len(row)==6 and row[5]>>25==7 and not row[5]&7:
            # Keep both arrowheads, separated from the red terminal by blue.
            assert live.getpixel((192,40))==(238,45,45)
            assert all(live.getpixel((192,y))==(3,76,165) for y in range(45,52))
            assert all(live.getpixel((x,y))==(3,76,165) for x in range(160,224) for y in range(9,35))
            assert any(live.getpixel((192,y))==(255,255,255) for y in range(52,56))
            assert any(live.getpixel((201,y))==(255,255,255) for y in range(59,84))
            for side in (live,live.transpose(Image.Transpose.FLIP_LEFT_RIGHT)):
                x=next(x for x in range(180) if side.getpixel((x,150))==(238,45,45))
                assert all(side.getpixel((x+k,150))==(3,76,165) for k in range(8,14))
                assert any(side.getpixel((x+k,150))==(255,255,255) for k in range(14,19))
                assert any(side.getpixel((x+k,143))==(255,255,255) for k in range(19,34))
        if row[0]=='AJ2' and row[1][0]=='铁工二街':
            assert live.size==(192,128)
            assert live.crop((58,10,73,118)).getcolors()==[(1620,(3,76,165))]
        if row[0]=='AJ' and row[1][0]=='骆家堡路':
            assert live.crop((41,9,54,56)).getcolors()==[(611,(3,76,165))]
        if row[0]=='6' and row[2]==5:
            assert len(layers)==1 and {rgb for _,rgb in live.getcolors()}=={(0,0,0),(255,255,255)}
        diff=ImageChops.difference(live,frozen.convert('RGB'))
        if diff.getbbox():print('FAIL',row,diff.getbbox(),flush=True)
        assert diff.getbbox() is None,(row,diff.getbbox(),sum(n for n,v in diff.getcolors(65536) if v!=(0,0,0)))
    print('Guide pixel replay OK:',len(rows),'cases, 0 differing pixels,',len(seen),'RP textures')

    pin=Image.open(io.BytesIO(z.read('RP/textures/blocks/gbpin.png'))).convert('RGBA')
    assert not pin.getchannel('A').getbbox()
    profiles=[get('models/blocks/gb_carriers.geo')][0]['minecraft:geometry']
    assert all(g['bones'][0]['cubes'][-1]['uv']['north']['material_instance']=='pin' for g in profiles)
    bank={}
    for cat,prefix in enumerate('GSXY'):
        for n in (0,1,8,105,108,888,999):
            face=Image.open(io.BytesIO(z.read('RP/textures/guide/'+('roadframe' if cat==0 else 'roadblack'+str(min(cat+3,5)))+'.png')))
            for j in range(8):
                code=ord(art[4][3][(cat*1000+n)*8+j])-0x4000
                k=128+code//64
                if k not in bank:bank[k]=Image.open(io.BytesIO(z.read(f'RP/textures/guide/letters{k}.png')))
                x=code%8*12;y=code//8%8*36
                face.paste(bank[k].crop((x,y,x+12,y+36)),(16+j*12,14))
            row=['5',[f'{n:03}']+([prefix] if cat else []),min(cat+3,5),0,1]
            ref=Image.open(io.BytesIO(render(row)))
            assert ref.tobytes()==face.tobytes(),row
    print('28 additional route comparisons OK, transparent mounts OK')
