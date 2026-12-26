"""Compile the same bands used by the offline canvas into client expressions."""
import re
from pathlib import Path
def install(files,put,pre,add,control,bones,pages,ctrl):
    root=Path(__file__).parent
    for name in ['heading','defaults','abc','marks']:
        files['RP/textures/guide/'+name+'.png']=(root/'gb'/(name+'.png')).read_bytes()
        pages[name]='textures/guide/'+name
    put('RP/materials/entity.material',{'materials':{'version':'1.0.0','ldsy_guide_uv:entity_alphatest':{'+defines':['USE_UV_ANIM']}}})
    # Address the 29 payload words through the same properties as the legacy preview.
    def word(n):return "q.property('ldsy:"+(['xy','wh','p'][n%3]+str(n//3) if n<27 else 'word'+str(n-27))+"')"
    def bits(s,k,base):return f'math.mod(math.floor({s}/{2**k}),{base})'
    def emit(s):pre.append('v.big ? {'+s+'};')
    for n in range(18):
        f,k,b=(0,n*4,16) if n<6 else (1,(n-6)*4,16) if n<10 else (2,(n-10)*5,32) if n<14 else (3,(n-14)*4,16)
        emit(f'v.a{n}={bits(word(f),k,b)};')
    emit('v.a18='+bits(word(1),16,8)+';')
    for n,flag in enumerate(('du','dl','dr')):
        emit('v.'+flag+'='+bits(word(2),20+n,2)+';')
    plan=(root/'gb_layout.js').read_text('utf8').split('// begin shared boxes')[1].split('// end shared boxes')[0]
    def expr(s):
        return re.sub(r'\b[a-z][a-z0-9]*\b',lambda m:('math.' if m[0] in ('max','min') else 'v.')+m[0],s)
    def plane(name,x,y,w,h,z,cond,tex,uv=None,arr=None,black=None,uvsize=(0,0,16,16)):
        a,b,c,d=uvsize
        model=add(name,name,[dict(origin=[-8,-8,0],size=[16,16,.001],uv=dict(north=dict(uv=[a,b],uv_size=[c,d])))])
        # Pixel edges on the 64 px/block grid, including odd-sized cells.
        def snap(center,size):
            span=size if name.startswith(('lat','han')) else f'math.max(1,math.floor(({size})+0.5))'
            return f'(math.floor(({center})-({span})*0.5+0.5001)+{span}*0.5)',span
        x,w=snap(x,w)
        y,h=snap(y,h)
        bones[name]=dict(position=[f'{x}/4-8',f'v.h*16-8-{y}/4','v.z-'+z],
                         scale=[f'{w}/64',f'{h}/64',1])
        options={}
        if name.startswith('han') and int(name[3:])<46:
            n=int(name[3:])
            ink=f'v.color{n}'
            colors=((3,28,86),(76,126,52),(165,40,10))
            opts={k:f'{ink}==1?(v.ink==0?{a/255:.7f}:(v.ink==1?{b/255:.7f}:{c/255:.7f})):0' for k,(a,b,c) in zip('rgb',colors)}
            options['overlay_color']=dict(**opts,a=ink+'>0')
        elif black:options['overlay_color']=dict(r=0,g=0,b=0,a=black)
        if uv:
            options['uv_anim']=dict(offset=[f'math.mod({uv},8)/8',f'math.mod(math.floor({uv}/8),8)/8'],scale=[.125,.125])
        mode='v.flex' if name.startswith(('frame','badge')) else '(v.big || v.flex)' if name.startswith('lat') and int(name[3:])<32 else '(v.multi && !v.flex)' if name.startswith('wipe') else '(v.multi || v.big)' if name.startswith('han') and int(name[3:])<46 else 'v.big'
        control(name,mode+' && ('+cond+')',model,tex,arr,**options)
        if uv:ctrl['controller.render.ldsy_gb_'+name]['materials']=[{'*':'Material.letters'}]
    from gb_fields import fields
    pre.append('v.flex=v.multi && v.i>=510;')
    fields(pre,plane,word,bits)
    from gb_custom import install as assemble
    assemble(files,pages,pre,plane,word,bits)
    ic=0
    for raw in plan.strip().splitlines():
        s=raw.strip()
        if s.startswith('const '):
            emit(expr(s[6:])+';')
            continue
        kind,args=s[:-1].split('(',1)
        a,x,y,w,h=[expr(x) for x in args.split(',')]
        if kind=='icon':
            ic+=1
            # Nine symbols are cut straight from the existing monochrome atlas.
            emit(f'v.ic{ic}={a};')
            plane('sym'+str(ic),x,y,w,h,'.21875',f'v.ic{ic}>0','Texture.marks',f'v.ic{ic}')
            continue
        if kind=='cap':
            ic+=1
            plane('sym'+str(ic),x,y,w,h,'.25',f'({a})>0','Texture.stopbar')
            continue
        assert kind=='band'
        n=int(a)
        alias=f'v.a{n}=={15 if n<10 else 31}' if 6<=n<=12 else '0'
        step='1.47' if n==9 else '1.10' if n<10 else '.69'
        begin='0' if n in (0,10) else 'v.end'+str(n-1)
        emit(f'v.x{n}={x};v.y{n}={y};v.height{n}={h};v.width{n}={w};')
        count=f'v.a{n}'
        if n>=14:
            # Older previews carried explicit units. Bit 23 opts into the new encoding.
            emit(f"v.unit{n}=v.a{n}>0 && {word(1)}>=8388608?2+{bits(word(1),19+n-14,2)}:0;")
            count=f'(v.a{n}-v.unit{n})'
        emit(f'v.step{n}=math.min(v.width{n}/math.max(1,v.a{n}),v.height{n}*{step});v.end{n}={begin}+(({alias})?0:{count});v.start{n}=v.x{n}-v.step{n}*({begin}+v.a{n}*.5-.5);')
        sx,sy=('1.16','1.28') if n>=10 else ('0.985','1.06')
        emit(f'v.sw{n}=math.max(1,math.floor(v.step{n}*{sx}+0.5));v.sh{n}=math.floor(v.height{n}*{sy}+0.5);')
        if n==9:emit('v.sw9=math.min(v.sw9,32);')
        if n>=14:
            for suffix,code,minimum,back in [('k',37,3,1),('m',39,2,0)]:
                name=f'unit{suffix}{n}'
                plane(name,f'v.start{n}+(v.end{n}+v.unit{n}-{1+back})*v.step{n}',f'v.y{n}',f'v.sw{n}',f'v.sh{n}',
                      '.079',f'v.unit{n}>={minimum}','Texture.abc',str(code))
        if alias!='0':
            width=f'math.min(v.width{n},v.height{n}*'+str([7.8,6,6,4.4,6.2,8.5,8][n-6])+')'
            plane('alias'+a,x,y,width,f'({h})*1.14','.25',alias,'Texture.defaults',black='1' if n==9 else None,uvsize=(0,(n-6)*2,16,2))
    for j in range(4):plane('compass'+str(j),'25','23.5','42','39','.25',f'v.a18=={j+1}','Texture.heading',uvsize=(j*4,0,4,4))
    import json
    sets,_,bearing=json.loads((root/'gb/letters.json').read_bytes())
    def char_codes(ch):
        result=set()
        for face in range(3):
            gid=bearing[face*94+sets[face].index(ch)][0]
            a,b=gid%64,(gid%4096)//64
            result.add((b//8*8+a//8)*64+b%8*8+a%8)
        return sorted(result)
    for latin,lo,last,count in [(False,0,9,50),(True,10,17,80)]:
        for j in range(count):
            # A binary tree avoids a long chain of conditional lookups per character.
            def pick(key,l=lo,r=last):
                if l==r:return 'v.'+key+str(l)
                m=(l+r)//2
                return f'({j}<v.end{m}?{pick(key,l,m)}:{pick(key,m+1,r)})'
            if latin:
                code=bits(word(28-j//4),j%4*6,64)
            else:
                flag=bits(word(3),16+j,2) if j<8 else bits("q.property('ldsy:body')",10+j-8,2) if j<22 else bits("q.property('ldsy:radius')",5+j-22,2) if j<41 else bits("q.property('ldsy:art')",9+j-41,2)
                code=bits(word(4+j//2),j%2*12,4096)+'+4096*'+flag
            name=('lat' if latin else 'han')+str(j)
            uv='v.'+name
            emit(f'{uv}={j}<v.end{last}?({code}):0;')
            if latin and j<32:
                pre.append(f'v.flex ? {{{uv}={j}<v.end10?{code}:0;}};')
            if not latin and j<46:
                pre.append(f'v.color{j}=v.multi?({j}<v.end9?'+pick('rev',0,8)+f':0):({j}>=v.end8?2:0);')
            tex='Texture.abc' if latin else f'Array.chars[math.floor({uv}/64)]'
            arr=None if latin else {'textures':{'Array.chars':['Texture.p'+str(k) for k in range(128)]}}
            cy,cw,ch=pick('y'),pick('sw'),pick('sh')
            if not latin and j<46:
                def equals(letter):return '('+' || '.join(f'{uv}=={k}' for k in char_codes(letter))+')'
                # Align punctuation and metric suffixes to the number baseline.
                pre.append(f'v.gh{j}={ch};v.gw{j}={cw};v.gy{j}={cy};')
                pre.append(f'v.multi && (!v.flex || {j}>=v.end3) && {uv}>0 ? {{v.rh{j}=v.gh{j};v.gh{j}=math.max(1,math.floor(0.5+v.rh{j}*({equals(".")}?0.17:{equals("m")}?0.48:{equals("k")}?0.68:1)));v.gw{j}={equals(".")}?math.min(v.gw{j},v.gh{j}):v.gw{j};v.gy{j}=v.gy{j}+(v.rh{j}-v.gh{j})*0.5;}};')
                cy,cw,ch=f'v.gy{j}',f'v.gw{j}',f'v.gh{j}'
            plane(name,pick('start')+'+'+str(j)+'*'+pick('step'),cy,cw,ch,
                '.25',uv+'>0',tex,uv,arr,None if latin else f'{j}>=v.end8')


def raster_script():
    """Run the actual encoder and client geometry in the offline Edge session.
    Only compiler-owned expressions are code. User strings are always arguments.
    """
    import base64,json
    root=Path(__file__).parent
    src=(root/'gb.js').read_text('utf8')
    def take(start,end):return src[src.index(start):src.index(end,src.index(start))]
    pre=[];bones={};control={};draw=[];uv={}
    def add(name,bone,cubes):
        face=cubes[0]['uv']['north']
        uv[name]=[*face['uv'],*face['uv_size']]
        return name
    def capture(name,cond,model,tex,arr=None,**options):
        control['controller.render.ldsy_gb_'+name]={}
        x,y,_=bones[name]['position']
        w,h,_=bones[name]['scale']
        black=options.get('overlay_color',{}).get('a','0')
        if name.startswith('wipe'):
            j=name[4:]
            draw.append(f"if({cond})wipe(v.mx{j},v.my{j},v.mw{j},v.mh{j},v.rev{j});")
            return
        if name.startswith('han') and int(name[3:])<46:black='v.color'+name[3:]
        if arr:atlas="'han'"
        else:atlas=repr(tex.split('.')[1])
        cell='v.'+name.replace('sym','ic') if 'uv_anim' in options else '0'
        if name.startswith('badge'):cell='v.fi'+name[5]
        if name.startswith('unit'):cell='37' if name[4]=='k' else '39'
        draw.append(f'if({cond})put({atlas},{cell},{uv[name]},{x},{y},{w},{h},{black});')
    install({},lambda *args:None,pre,add,capture,bones,{},control)
    images={k:base64.b64encode((root/'gb'/(k+'.png')).read_bytes()).decode()
            for k in ['abc','defaults','marks','heading','letters','more']}
    from gb_custom import sprites
    images.update({k:base64.b64encode(raw).decode() for k,raw in sprites().items()})
    meta=json.loads((root/'gb/letters.json').read_bytes())
    menu=json.loads((root/'gb/menu.json').read_bytes())
    from gb_fields import catalog
    guides,fields=catalog()[:2]
    return '\n'.join(['window.junctionInk=(()=>{',
        'const menu='+json.dumps(menu)+',art={4:'+json.dumps(meta)+'};',
        take('const [sets,ratios','function line('),
        'const designs='+json.dumps(guides)+',boxes='+json.dumps(fields)+';',
        take('const english=','function seed('),
        take('function encodeLetter(','function junctionData('),
        take('function junctionData(','function spawn('),
        'const png='+json.dumps(images)+';',r"""
 const bank={},ready=Promise.all(Object.keys(png).map(async k=>{
  const im=bank[k]=new Image()
  im.src='data:image/png;base64,'+png[k]
  await im.decode()
 }))
 return async (i,values,mask,c=0,cols=6,rows=i==='LD'?4:3,config=null)=>{
  const row=[i,values,c,0,1,mask,config],multi=!!config||!crossing(i),idx=config?(Number(i)>=42&&Number(i)<=51?510:511):variant(row)[0]
  let packed
  try{packed=config?freeData(row,cols,rows):multi?panelData(row,cols+8*rows,1,idx):junctionData(row,cols+8*rows,1,idx)}
  catch(error){return {error:error.message}}
  await ready
  const math={min:Math.min,max:Math.max,floor:Math.floor,mod:(a,b)=>a%b}
  const q={property:key=>packed[key.slice(5)]}
  const v={big:!multi,multi,i:idx,ink:c,w:cols,h:rows,end8:0}
  const canvas=document.createElement('canvas')
  canvas.width=64*cols;canvas.height=64*rows
  const ctx=canvas.getContext('2d',{willReadFrequently:true})
  ctx.imageSmoothingEnabled=false

  const base=['#034ca5','#1c7e28','#56340a'][c]
  function wipe(x,y,w,h,inv){
   ctx.fillStyle=inv?'white':base
   ctx.fillRect(x-w/2,y-h/2,w,h)
  }
  function put(key,slot,rect,px,py,sx,sy,black){
   let a,b,w,h
   if(key==='han'){
    // RP paginates the 64x64 source into 8x8 pages. Invert that permutation.
    key=slot>=4096?'more':'letters'
    const page=(slot>>6)%64
    w=h=bank[key].width/64
    a=(page%8*8+slot%8)*w;b=((page>>3)*8+(slot>>3)%8)*h
   }else if(key.startsWith("mask")||key==='abc'||key==='marks'){
    w=h=bank[key].width/8;a=slot%8*w;b=(slot>>3)*h
   }else if(key.startsWith('frame')||key==='stopbar'){a=b=0;w=bank[key].width;h=bank[key].height}
   else [a,b,w,h]=rect.map(n=>n*16)
   const width=sx*64,height=sy*64
   const x=(px+8)*4-width/2,y=(rows*16-8-py)*4-height/2
   if(![x,y,width,height].every(Number.isInteger)||x<0||y<0||x+width>cols*64||y+height>rows*64)throw Error('invalid glyph rectangle '+[x,y,width,height])
   if(!black)ctx.drawImage(bank[key],a,b,w,h,x,y,width,height)
   else{
    const tile=document.createElement('canvas')
    tile.width=width;tile.height=height
    const ink=tile.getContext('2d',{willReadFrequently:true})
    ink.imageSmoothingEnabled=false
    ink.drawImage(bank[key],a,b,w,h,0,0,width,height)
    ink.globalCompositeOperation='source-in'
    ink.fillStyle=multi&&black===1?base:'black'
    ink.fillRect(0,0,width,height)
    ctx.drawImage(tile,x,y)
   }
  }
""",*(as_js(line) for line in pre),*draw,
        'return {png:canvas.toDataURL().split(",")[1]}}})()'])

def as_js(line):
    # Translate only the block guards emitted here. Conditions inside values
    # are ordinary JS/MoLang ternaries.
    return re.sub(r'(^|\{)([^{};]+?) \? \{',lambda m:m[1]+'if('+m[2]+'){',line.replace('v.multi ? {','if(v.multi){').replace('v.big ? {','if(v.big){'))

