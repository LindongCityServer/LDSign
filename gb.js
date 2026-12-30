import {world,system,BlockPermutation,EquipmentSlot} from '@minecraft/server'
import {CustomForm,ObservableNumber,ObservableString,ObservableBoolean} from '@minecraft/server-ui'
import {crossing,compass,autoField,defsFor,distance,junction,shifts,lanes} from './gb_layout.js'
import {menu,grids,rows,starts} from './gb_data.js'

const panel=p=>p.type.id.startsWith('ldsy:panel')
const isPin=perm=>panel(perm)||perm.type.id==='ldsy:gb0'&&(perm.getState('ldsy:slot')??0)===0
function panelParts(row,legacy=false,previous=false){
 const [i,,c,d,r]=row
 const map=art[5],size=exitMain(i)?menu[i][2].replace('×3','×2'):menu[i][2]
 const contours=previous?map.previousCustom:map.custom
 const layouts=previous?map.previous:map.map
 const parts=legacy?null:row[6]?map.pool[contours[size+'/'+c]]||map[size+'/'+c]:map.pool[layouts[variant(row)[0]]]
 return (parts||map[(i==='LD'?'LD':menu[i][2])+'/'+c]).map(([x,y,n])=>[x,y,BlockPermutation.resolve('ldsy:panel'+Math.floor(n/16),{'ldsy:profile':n%16,'ldsy:dir':d,'ldsy:depth':r})])
}
function same(a,b){return a?.type.id===b.type.id&&a.matches(b.type.id,b.getAllStates())}
function findPanel(b,perm){
 // Most interactions hit the anchor. Avoid parsing neighbouring plates first.
 return matchPanel(b,perm,.4)??matchPanel(b,perm,7)
}
function matchPanel(b,perm,maxDistance){
 const dim=b.dimension
 for(const e of maxDistance===.4?entities(b):dim.getEntities({location:b.center(),maxDistance,type:preview})){
  if(!e.isValid||e.typeId!==preview)continue
  const raw=e.getDynamicProperty(prop)
  if(!raw)continue
  const row=JSON.parse(raw),base=dim.getBlock(e.location)
  if(!base)continue
  const parts=panelParts(row,!e.getDynamicProperty('ldsy:plate3')&&!e.getDynamicProperty('ldsy:plate2'),!e.getDynamicProperty('ldsy:plate3'))
  if(parts.some(([x,y,p])=>same(perm,p)&&key(move(base,row[3],x,y))===key(b)))return {base,row,parts}
 }
}
const preview='ldsy:gb_preview',prop='ldsy:gbrow'
const normal=[[0,-1],[-1,0],[0,1],[1,0]]
import {art} from './gb_art.js'
// Bit 29 distinguishes new two-row exit boards from historical 3-row anchors.
const exitMain=i=>Number(i)>=42&&Number(i)<=51
const separate=1<<29
const shape=r=>{
 const [size,anchors]=grids[r[7]?.size??menu[r[0]][2]]
 return exitMain(r[0])&&(r[5]&separate)?[size,anchors.map(([x,y])=>[x,Math.min(y,1)])]:[size,anchors]
}
const move=(b,d,x,y,z=0)=>{
 const [nx,nz]=normal[d]
 return b.dimension.getBlock({x:b.x+nz*x+nx*z,y:b.y+y,z:b.z-nx*x+nz*z})
}
function identify(perm){
 if(!perm.type.id.startsWith('ldsy:gb'))return
 const m=/^ldsy:gb(\d+)$/.exec(perm.type.id)
 if(!m)return
 const n=Number(m[1])*16+(perm.getState('ldsy:slot')??0)
 // starts is sorted even when retired slots leave holes.
 let lo=0,hi=starts.length
 while(lo<hi){
  const mid=(lo+hi)>>>1
  if(starts[mid]<=n)lo=mid+1
  else hi=mid
 }
 if(!lo)return
 const row=rows[lo-1],offset=shape(row)[1][n-starts[lo-1]]
 if(offset)return {row,offset}
}
// One-based chains, 8 bytes per active row. Compare full keys on collisions.
let buckets,links
function bucket(key){
 let h=0
 for(let i=0;i<key.length;i++)h=(Math.imul(h,31)+key.charCodeAt(i))|0
 return (h>>>0)%rows.length
}
function address(row){
 if(!rows.length)return -1
 if(!buckets){
  const heads=new Uint32Array(rows.length)
  links=new Uint32Array(rows.length)
  for(let i=rows.length-1;i>=0;i--){
   const b=bucket(JSON.stringify(rows[i]))
   links[i]=heads[b]
   heads[b]=i+1
  }
  buckets=heads
 }
 const key=JSON.stringify(row)
 for(let j=buckets[bucket(key)];j;j=links[j-1]){
  if(JSON.stringify(rows[j-1])===key)return starts[j-1]
 }
 return -1
}
function permutation(n){
 if(n===0&&(!starts.length||starts[0]>=16))return BlockPermutation.resolve('ldsy:gb0')
 return BlockPermutation.resolve('ldsy:gb'+Math.floor(n/16),{'ldsy:slot':n%16})
}
function own(e,b){
 try{
  if(!e.isValid||e.typeId!==preview)return false
  const p=e.location
  return e.dimension.id===b.dimension.id&&Math.floor(p.x)===b.x&&Math.floor(p.y)===b.y&&Math.floor(p.z)===b.z
 }catch{return false}
}
function entities(b){
 const dim=b.dimension
 const nearby=dim.getEntitiesAtBlockLocation?dim.getEntitiesAtBlockLocation(b.location):
  dim.getEntities({location:b.center(),maxDistance:.4,type:preview})
 return nearby.filter(e=>own(e,b))
}
function discard(e,b){
 if(own(e,b))e.remove()
}
function message(p,text){if(p.isValid!==false)p.sendMessage(text)}
const facing=[180,90,0,-90]
function original(b,nearby){
 if(isPin(b.permutation)){
  for(const e of nearby??entities(b)){
   try{
    const saved=e.getDynamicProperty(prop)
    if(saved)return JSON.parse(saved)
   }catch(err){if(own(e,b))throw err}
  }
  return
 }
 return identify(b.permutation)?.row
}
function request(row){
 console.warn('LDSIGN_GB '+encodeURIComponent(JSON.stringify(row)))
}
const [items,designs,boxes,images]=art
const cardinals=['北','西','南','东']
const english={东:'E',南:'S',西:'W',北:'N'}
function variant([i,values,c]){
 const [keys,table]=designs[i]
 const choice=[i==='6'&&c===5?0:c,...keys.map(k=>values[k])].join('/')
 const v=table[choice]
 if(!v)throw Error('当前选项无法组成牌面，请检查设施或车道数。')
 return v
}
function seed(i,d){
 return [i,menu[i][3].map((a,j)=>autoField(i,j)?compass(i,j,d):a[1]),['T','旅1','旅2'].includes(i)?2:i==='5'?3:Number(i)>=29?1:0,d,16,...(exitMain(i)?[separate]:[])]
}
// Fontkit ink boxes come from the actual A/B/C fonts used by the generator.
// Each 32px cell contains one undistorted outline with a 1px margin.
const [sets,ratios,bearings,strips]=art[4]
function letter(ch,face=0){
 if(ch===' ')return {id:0,aspect:.5,advance:.5}
 const latin=ch.charCodeAt(0)>=33&&ch.charCodeAt(0)<=126
 const f=latin?face:0
 let id=sets[f].indexOf(ch)+1
 if(!id){const extra=sets[3].indexOf(ch);if(extra>=0)id=4097+extra;else throw Error('交通标志字库缺少「'+ch+'」')}
 const m=latin?bearings[f*94+id-1]:null
 if(m)id=m[0]
 const aspect=m?(m[3]-m[1])/(m[4]-m[2]):(ratios.charCodeAt(id-1)-8192)/4096
 return {id,aspect,m,advance:m?m[5]:1}
}
function line(s,rect,inv=0,face=0,mode='fit'){
 const [x,y,w,h]=rect,chars=Array.from(s),glyphs=chars.map(c=>letter(c,face))
 if(!glyphs.length)return []
 const raw=glyphs.reduce((v,g)=>v+g.aspect,0),n=glyphs.length-1
 const route=mode==='route'
 let height=h,tracking=0,offset=x
 if(mode==='baseline'&&glyphs.every(g=>g.m||!g.id)){
  const visible=glyphs.filter(g=>g.id)
  if(!visible.length)return []
  const top=Math.max(...visible.map(g=>g.m[4])),bottom=Math.min(...visible.map(g=>g.m[2]))
  const sy=h/(top-bottom),adv=glyphs.reduce((v,g)=>v+g.advance,0),sx=Math.min(w/adv,sy)
  let a=x+(w-sx*adv)/2
  return glyphs.flatMap(({m,id,advance},j)=>{
   const left=a;a+=sx*advance
   if(!id)return []
   return [[left+m[1]*sx,y+(top-m[4])*sy,(m[3]-m[1])*sx,(m[4]-m[2])*sy,inv,chars[j],id]]
  })
 }
 const min=route?9*128/213.51:0,max=route?13*128/213.51:h*.26
 if(route)height=Math.min(h,(w-min*n)/raw)
 const sx=Math.min(height,(w-min*n)/raw)
 if(n)tracking=Math.max(min,Math.min(max,(w-raw*sx)/n))
 offset+=(w-raw*sx-tracking*n)/2
 return glyphs.flatMap(({id,aspect},j)=>{
  const a=offset,width=aspect*sx
  offset+=width+tracking
  return id?[[a,y+(h-height)/2,width,height,inv,chars[j],id]]:[]
 })
}
function routeText(number){
 if(!/^[0-9]{3}$/.test(number))throw Error('请输入三位数字，如 008。')
 const a=128/213.51
 return line('G'+number,[30*a,(64-102.59*a)/2+22*a,154*a,57*a],0,1,'route')
}
function lettering(row){
 const [i,v]=row
 if(crossing(i))throw Error('路口请用整牌编码。')
 if(i==='5'){
  if(!/^[0-9]{3}$/.test(v[0]))throw Error('请输入三位数字，如 008。')
  const first=('GSXY'.indexOf(v[1]||'G')*1000+Number(v[0]))*8
  return Array.from({length:8},(_,j)=>[16+12*j,14,12,36,v[1]?2:0,'',8192+strips.charCodeAt(first+j)-0x4000])
 }
 throw Error('仅道路编号使用切片。')
}
function encodeLetter([x,y,w,h,inv,ch,id]){
 // Atlas coordinate to page (8x8) then to the cell within that page.
 let slot=id
 if(id&&id<8192){
  const side=Math.max(w,h)*32/30
  slot=glyphSlot(id)
  const ratio=letter(ch,id>sets[0].length+94?2:id>sets[0].length?1:0).aspect
  const sw=side*Math.min(1,w/h)/Math.min(1,ratio)
  const sh=side*Math.min(1,h/w)/Math.min(1,1/ratio)
  x+=(w-sw)/2;y+=(h-sh)/2;w=sw;h=sh
 }
 const pair=(a,b)=>Math.max(0,Math.min(4095,Math.round(a*8)))+4096*Math.max(0,Math.min(4095,Math.round(b*8)))
 return [pair(x+w/2,y+h/2),pair(w,h),slot+16384*inv]
}
// A word uses at most 24 exact bits. Chinese starts at the front, Latin at the back.
function junctionData(row,body,radius,art){
 const words=lanes(row[0],row[1],row[5]),defaults=lanes('LD',menu.LD[3].map(x=>x[1]))
 const abc=' ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.'
 const q=Array(29).fill(0),zh=[],en=[],lengths=[]
 q[2]=((row[5]>>>25)&~row[5]&7)*1048576
 for(let n=0;n<18;n++){
  const s=words[n],alias=n>=6&&n<=12&&s&&s===defaults[n]
  if(alias){lengths.push(n<10?15:31);continue}
  const max=n<6?15:n<10?14:n<14?30:15
  if(s.length>max){
   const label=['直行','远端','左行','右行','相交道路一','相交道路二','直行副名','左行副名','右行副名','严管街路名称','直行英文','左行英文','右行英文','远端英文','直行距离','远端距离','左行距离','右行距离'][n]
   throw Error(label+'超出 '+(s.length-max)+' 字，最多 '+(max-(n>=6&&n<=8?2:0))+' 字。')
  }
  lengths.push(s.length)
  // Compass header spare bits hold four unit flags. One space + m/km is implicit.
  const number=n>=14?s.split(' ')[0]:s
  if(n>=14&&s.endsWith(' km'))q[1]+=2**(19+n-14)
  for(const char of number){
   if(n>=10){
    const a=abc.indexOf(char)
    if(a<0)throw Error('英文或距离中不支持「'+char+'」，可用字母、数字、空格和句点。')
    en.push(a)
   }else{
    if(char===' '){zh.push(0);continue}
    zh.push(encodeLetter([0,0,20,20,0,char,letter(char).id])[2])
   }
  }
 }
 const cn=Math.ceil(zh.length/2),latin=Math.ceil(en.length/4)
 if(cn+latin>25||en.length>80){
  const choices=[]
  if(latin<=20)choices.push('中文减 '+(zh.length-2*(25-latin))+' 字')
  if(cn<=25)choices.push('英文和距离减 '+(en.length-4*Math.min(20,25-cn))+' 字符')
  if(!choices.length)choices.push('请缩短中文和英文')
  throw Error('牌面放不下全部文字。'+choices.join('，或')+'。')
 }
 let high=0
 zh.forEach((code,j)=>{
  q[4+(j>>1)]+=(code%4096)*(j%2?4096:1)
  if(code>=4096)high+=2**j
 })
 en.forEach((code,j)=>{q[28-(j>>2)]+=code*64**(j%4)})
 lengths.forEach((v,n)=>{
  if(n<6)q[0]+=v*16**n
  else if(n<10)q[1]+=v*16**(n-6)
  else if(n<14)q[2]+=v*32**(n-10)
  else q[3]+=v*16**(n-14)
 })
 q[1]+=8388608+(['','北','西','南','东'].indexOf(words[18]))*65536
 q[3]+=(high%256)*65536
 const props={body:body+512+Math.floor(high/256)%16384*1024,radius:radius+Math.floor(high/4194304)%524288*32,art:art+Math.floor(high/2199023255552)*512}
 return setWords(props,q)
}
// Each of nine fields has a 16-bit descriptor. Keep default glyphs in the stencil.
// A zero descriptor is untouched, a length of one clears the text completely.
function defaultUnit(i){return ['F','68','29','30','31','32'].includes(i)?'m':'km'}
function panelData(row,body,radius,design){
 const [i,values,c]=row,defaults=menu[i][3],fields=boxes[variant(row)[1]]
 const off=row[5]||0,delta=shifts(i,fields,off)
 const q=Array(29).fill(0),glyphs=[]
 let n=0
 function band(text,face,dx,dy){
  if(n>=9||Math.abs(dx||dy)>127)throw Error('版面位置超出范围。')
  if(text!=null){
   const chars=Array.from(text)
   if(chars.length>62)throw Error('文字超出 '+(chars.length-62)+' 字。')
   const tag=chars.length+1+((dx||dy||0)+128)*64+(dx?16384:0)+(/^[ -~]+$/.test(text)?32768:0)
   const p=Math.floor(n/3)*2
   if(n%3===0)q[p]+=tag
   if(n%3===1){q[p]+=tag%256*65536;q[p+1]+=Math.floor(tag/256)}
   if(n%3===2)q[p+1]+=tag*256
   for(const ch of chars){
    const id=letter(ch,face).id
    glyphs.push(id?glyphSlot(id):0)
   }
  }
  n++
 }
 // AJ2 wraps only the display runs. Never change the editable strings.
 const extra=[]
 for(const [index,x,y,w,h,inv,face] of fields){
  const keys=String(index).split('+').map(Number)
  const [dx,dy]=delta[index]||[0,0]
  const on=j=>!(off&(1<<j))
  let text=null
  if(!on(keys[0]))text=''
  else if(dx||dy||keys.some(j=>!on(j)||values[j]!==defaults[j][1])){
   text=keys.filter(on).map(j=>values[j]).join('')
   if(text&&defaults[keys[0]][0].includes('距离')){
    const unit=keys.length>1?values[keys[1]]:defaultUnit(i)
    text=distance(values[keys[0]],unit).replace(' ','')
   }
  }
  if(i==='AJ2'&&index<2&&text){
   const chars=Array.from(text),latin=index===1
   const center=on(1-index)?(latin?92:44):64
   const mid=y+h/2
   if(chars.length>(latin?17:8)){
    let cut=Math.ceil(chars.length/2)
    if(latin){
     const spaces=chars.map((ch,j)=>ch===' '?j:0).filter(j=>j&&Math.max(j,chars.length-j-1)<=19)
     if(spaces.length)cut=spaces.sort((a,b)=>Math.abs(2*a+1-chars.length)-Math.abs(2*b+1-chars.length))[0]
    }else if(cut%2)cut-- // Prefer two-character groups near the midpoint.
    const gap=latin?11:14
    band(chars.slice(0,cut).join('').trimEnd(),0,0,center-gap-mid)
    extra[index]=[chars.slice(cut).join('').trimStart(),center+gap]
   }else band(text,0,0,center-mid)
  }else band(text,face??0,dx,dy)
  if((i==='AJ'||i==='AJ2'||i==='7')&&defaults[keys[0]][2])band(text?english[text]:text,0,dx,dy)
 }
 if(extra.length)for(const run of [extra[0],extra[1]])band(run?.[0],0,0,run?.[1])
 if(glyphs.length>46)throw Error('牌面超出 '+(glyphs.length-46)+' 字符。已修改的区域共用 46 个字符。')
 let high=0
 glyphs.forEach((code,j)=>{
  q[6+(j>>1)]+=(code%4096)*(j%2?4096:1)
  if(code>=4096)high+=2**j
 })
 const props={body:body+(c===5?2:c)*64+768+high%16384*1024,radius:radius+Math.floor(high/16384)%524288*32,art:design+Math.floor(high/8589934592)*512}
 return setWords(props,q)
}
function glyphSlot(id){
 const a=id%64,b=Math.floor(id%4096/64)
 return (id>=4096?4096:0)+(Math.floor(b/8)*8+Math.floor(a/8))*64+b%8*8+a%8
}
function setWords(props,q){
 q.forEach((v,n)=>props[n<27?['xy','wh','p'][n%3]+Math.floor(n/3):'word'+(n-27)]=v)
 return props
}
// One 24-bit pair per run. The six descriptors carry the exact placement
// of the shield, two bearings, name, distance line and direction pictogram.
function freeData(row,cols,rows){
 const [i,,ink,,radius,,config]=row
 const [mode,kind,number,title,west,east,arrow,lead,dist]=config
 const exit=Number(i)>=42&&Number(i)<=51
 const W=64*cols,H=64*rows,top=exit?64:0,cut=cols===2&&rows===1?5:0
 const min=Math.min,max=Math.max,round=Math.round
 const symbol=mode!==0,high=kind===0
 const text=mode===1?'':title.trim()
 const value=symbol?(kind===5?number.trim():number.trim().toUpperCase()):''
 const subtitle=(config[11]||'').trim()
 const abc=' ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.'
 const letters=Array.from(subtitle,ch=>abc.indexOf(ch))
 if(letters.includes(-1))throw Error('英文行可用字母、数字、空格和句点。')
 if(letters.length>32)throw Error('英文行超出 '+(letters.length-32)+' 个字符。')
 const footer=[lead.trim(),dist?distance(dist).replace(' ',''):''].filter(Boolean).join(' ')
 if(dist&&!distance(dist))throw Error('距离请填数字，单位选 m 或 km。')
 if(mode!==1&&!text&&!subtitle)throw Error('请填写牌面文字。')
 if(symbol){
  if(high&&!/^[GS]\d{1,6}[A-Z]?$/.test(value))throw Error('高速编号请填 G15 或 S11 等。')
  if(kind===5&&!value)throw Error('请填写路名。')
  if(kind>0&&kind<5&&!new RegExp('^'+' GSXY'[kind]+'[0-9]{3}$').test(value))throw Error('普通公路请填三位数字。')
 }
 const q=Array(29).fill(0),glyphs=[]
 const margin=max(4,round(min(W,H-top)*.0625)),pad=max(2,round(margin*.58))
 const run=(n,s,x,y,w,h,icon=0,rev=0)=>{
  const len=Array.from(s).length
  if(!len&&!icon)return
  x=round(x);y=round(y);w=round(w);h=round(h)
  if(w<2||h<2||x-w/2<0||x+w/2>W||y-h/2<top||y+h/2>H)throw Error('空间不足，请减少显示项。')
  q[2*n]=x+y*512+len*131072+(/^[ -~]+$/.test(s)?8388608:0)
  q[2*n+1]=w+h*512+rev*131072+icon*524288
  // GB 5768.2 B.1.3: highway and ordinary road numbers use font B.
  const face=n===0&&kind!==5?1:0
  for(const c of s){const id=letter(c,face).id;glyphs.push(id?glyphSlot(id):0)}
 }
 const left=[6,7,8,9,11].includes(arrow)
 const inside=W-2*margin,height=H-top-2*(margin+cut)
 const hasSide=west||east
 const upper=symbol||!!hasSide
 const horizontal=upper&&text&&inside>height*2.6
 const parts=(upper?1:0)+(text&&!horizontal?1:0)+(subtitle?1:0)+(footer?1:0)
 const factor=(height-(parts-1)*pad)/((upper?(high&&symbol?1.35:1):0)+(text&&!horizontal?1:0)+(subtitle? .51:0)+(footer? .84:0))
 const first=upper?factor*(high&&symbol?1.35:1):0
 const lower=footer?factor*.84:0
 const ah=arrow?min(footer?lower:height*.82,inside*(footer? .21:.23),72):0
 const gutter=arrow?ah+pad:0
 const center=W/2+(left?1:-1)*(footer?0:gutter/2)
 const span=inside-(footer?0:gutter)
 let cursor=top+margin+cut
 const topSpan=horizontal?span*.48:span
 const tx=horizontal?center-(span-topSpan)/2:center
 const cy=cursor+first/2
 const count=Number(!!west)+Number(!!east)
 const side=min(first*(symbol? .43:.86),topSpan*(symbol? .18:.34))
 const space=topSpan-count*(side+pad)
 const bw=symbol?min(space,first*(high?1.38:kind===5?max(2,value.length+1):2)):0
 const bh=symbol?min(first,bw/(high?1.25:kind===5?1.7:1.95)):0
 const cx=tx+((west?1:0)-(east?1:0))*(side+pad)/2
 if(symbol)run(0,value,cx,cy,bw,bh,high?(value[0]==='S'?2:1):kind+2,[2,3,4].includes(kind)?2:0)
 if(west)run(1,west,cx-bw/2-pad-side/2,cy,side,side,8,1)
 if(east)run(2,east,cx+bw/2+pad+side/2,cy,side,side,8,1)
 if(upper)cursor+=first+pad
 if(text){
  const tw=horizontal?span-topSpan-pad:span
  const th=min(horizontal?first:factor,tw/max(1,text.length)*1.22,80)
  run(3,text,horizontal?center+(topSpan+pad)/2:center,horizontal?cy:cursor+factor/2,tw,th)
  if(!horizontal)cursor+=factor+pad
 }
 if(subtitle){
  const eh=min(factor*.51,span/letters.length*1.65,35)
  run(6,'',center,cursor+factor*.255,span,eh,1)
  q[12]+=letters.length*131072
  letters.forEach((code,j)=>q[28-(j>>2)]+=code*64**(j%4))
  cursor+=factor*.51+pad
 }
 const fy=cursor+lower/2
 if(footer)run(4,footer,W/2+(left?1:-1)*gutter/2,fy,inside-gutter,min(lower,54))
 if(arrow)run(5,'',left?margin+ah/2:W-margin-ah/2,footer?fy:(H+top)/2,ah,ah,arrow+8)
 if(subtitle)q[11]+=131072
 const begin=subtitle?14:12
 const limit=(29-begin-Math.ceil(letters.length/4))*2
 if(glyphs.length>limit)throw Error('整牌主文共 '+glyphs.length+' 字符，超出 '+(glyphs.length-limit)+' 个。')
 let highBits=0
 glyphs.forEach((code,j)=>{
  q[begin+(j>>1)]+=(code%4096)*(j%2?4096:1)
  if(code>=4096)highBits+=2**j
 })
 return setWords({body:cols+rows*8+ink*64+768+highBits%16384*1024,radius:radius+Math.floor(highBits/16384)%524288*32,art:(exit?510:511)+Math.floor(highBits/8589934592)*512},q)
}
function previewData(row,w,h){
 if(row[6])return freeData(row,w,h)
 const [i,,c,d,r]=row,[design]=variant(row),body=w+h*8
 if(crossing(i))return junctionData(row,body,r,design)
 if(i!=='5')return panelData(row,body,r,design)
 const props={body:body+192,radius:r,art:design}
 lettering(row).forEach((glyph,n)=>{
  const [xy,wh,code]=encodeLetter(glyph)
  props['xy'+n]=xy;props['wh'+n]=wh;props['p'+n]=code
 })
 return props
}
function spawn(b,row,packed){
 const e=b.dimension.spawnEntity(preview,b.center())
 try{
  e.setRotation({x:0,y:facing[row[3]]})
  e.setDynamicProperty(prop,JSON.stringify(row))
  e.setDynamicProperty('ldsy:plate3',true)
  for(const [k,v] of Object.entries(packed))if(v!==0)e.setProperty('ldsy:'+k,v)
  return [e]
 }catch(err){discard(e,b);throw err}
}
const key=b=>b&&[b.x,b.y,b.z].join(',')
function apply(b,row,old,placing=false,draft=false,target=b){
 if(!target)throw Error("目标区域尚未加载。")
 const [i,values,c,d,r]=row,[[w,h],tiles]=shape(row)
 const index=address(row),pending=isPin(b.permutation)?entities(b):[]
 if(JSON.stringify(original(b,pending))!==JSON.stringify(old))throw Error('牌面已更改，请重新打开。')
 // Validate before touching any block or actor, including when called outside DDUI.
 const packed=index<0?previewData(row,w,h):null
 const edits=new Map()
 function record(q,to){
  if(!q)throw Error('请先加载整块牌面所在区域。')
  edits.set(key(q),[q,q.permutation,to])
 }
 if(placing){
  if(!isPin(b.permutation)||pending.length)throw Error('已占用。')
  record(b,null)
 }
 if(old){
  if(panel(b.permutation)){
   const legacy=pending.some(e=>!e.getDynamicProperty('ldsy:plate3')&&e.getDynamicProperty(prop)&&!e.getDynamicProperty('ldsy:plate2'))
   const previous=pending.some(e=>e.getDynamicProperty(prop)&&!e.getDynamicProperty('ldsy:plate3'))
   for(const [x,y,perm] of panelParts(old,legacy,previous)){
    const q=move(b,old[3],x,y)
    if(!q||!same(q.permutation,perm))throw Error('底板不完整，未覆盖。')
    record(q,null)
   }
  }else if(isPin(b.permutation))record(b,null)
  else{
   const start=address(old)
   shape(old)[1].forEach(([x,y],j)=>{
    const q=move(b,old[3],x,y)
    if(!q||!q.permutation.matches(permutation(start+j).type.id,{'ldsy:slot':(start+j)%16}))throw Error('旧牌不完整，未覆盖。')
    record(q,null)
   })
  }
 }
 const compact=w*h<=3
 for(let x=0;x<(compact?1:w);x++)for(let y=0;y<(compact?1:exitMain(i)?2:h);y++){
  const q=move(target,d,x,y)
  if(!q||(!q.isAir&&!edits.has(key(q))))throw Error('请留出 '+w+'×'+h+' 格净空，位置 '+x+','+y+' '+(q?.typeId||'未加载')+'。')
 }
 if(index<0)for(const [x,y,p] of panelParts(row))record(move(target,d,x,y),p)
 else tiles.forEach(([x,y],j)=>record(move(target,d,x,y),permutation(index+j)))
 // Reuse a current preview only when its mounting and all blocks are unchanged.
 // Bedrock defers property reads until the next tick, so restore from the saved row.
 if(target===b&&packed&&old&&pending.length===1&&panel(b.permutation)&&old[0]===i&&old[3]===d&&old[4]===r&&
    pending[0].getDynamicProperty('ldsy:plate3')&&
    [...edits.values()].every(([,before,to])=>to&&same(before,to))){
  const e=pending[0],prior=previewData(old,w,h)
  const wasDraft=e.getDynamicProperty('ldsy:draft'),aligned=e.getDynamicProperty('ldsy:aligned')
  function update(from,to,data,flag,align){
   for(const k in from)if((to[k]??0)!==from[k])e.setProperty('ldsy:'+k,to[k]??0)
   for(const k in to)if(!(k in from))e.setProperty('ldsy:'+k,to[k])
   e.setDynamicProperty(prop,JSON.stringify(data))
   e.setDynamicProperty('ldsy:draft',flag)
   e.setDynamicProperty('ldsy:aligned',align)
  }
  try{update(prior,packed,row,draft||undefined,draft&&r===16||undefined)}
  catch(err){update(packed,prior,old,wasDraft,aligned);throw err}
  if(!draft)request(row)
  return false
 }
 const air=BlockPermutation.resolve('minecraft:air')
 let created,written=0
 try{
  for(const [q,,to] of edits.values()){q.setPermutation(to||air);written++}
  if(index<0){
   created=spawn(target,row,packed)
   if(placing||draft){
    created[0].setDynamicProperty('ldsy:draft',true)
    if(r===16)created[0].setDynamicProperty('ldsy:aligned',true)
   }
  }
 }catch(err){
  for(const e of created||[])discard(e,target)
  for(const [q,perm,to] of edits.values()){
   if(!written--)break
   if(same(q.permutation,to||air))q.setPermutation(perm)
  }
  throw err
 }
 for(const e of pending)discard(e,b)
 if(index<0&&!placing&&!draft)request(row)
 return index>=0
}
world.afterEvents.entityLoad.subscribe(({entity:e})=>{
 if(e.typeId!==preview)return
 function settle(attempt){
  if(!e.isValid)return
  const b=e.dimension.getBlock(e.location)
  if(!b){if(attempt<3)system.runTimeout(()=>settle(attempt+1),20);return}
  if(!own(e,b))return
  if(!isPin(b.permutation)){discard(e,b);return}
  const payload=e.getDynamicProperty(prop)
  if(!payload)return
  const old=JSON.parse(payload),row=[...old]
  const draft=e.getDynamicProperty('ldsy:draft')
  if(draft&&row[4]===16&&!e.getDynamicProperty('ldsy:aligned')){
   const side=backing(b,row[3],row[0]==='AJ2'?'ldsy:guide_aj2':undefined)
   if(side){row[3]=side[0];row[4]=side[1]}
  }
  if(e.getDynamicProperty('ldsy:plate3')&&address(row)<0&&panel(b.permutation)&&row[3]===old[3]&&row[4]===old[4]){
   if(!draft)request(row)
   return
  }
  try{
   apply(b,row,old,false,draft)}catch(err){
   if(attempt<3)system.runTimeout(()=>settle(attempt+1),20)
   else console.warn('[LDSign GB] '+err)
  }
 }
 system.run(()=>settle(0))
})
world.afterEvents.playerBreakBlock.subscribe(({block,brokenBlockPermutation})=>dropPreview(block,brokenBlockPermutation))
function dropPreview(b,perm){
 if(panel(perm)){
  const hit=findPanel(b,perm)
  if(!hit)return
  for(const [x,y,p] of hit.parts){
   const q=move(hit.base,hit.row[3],x,y)
   if(q&&same(q.permutation,p))q.setType('minecraft:air')
  }
  entities(hit.base).forEach(e=>discard(e,hit.base))
  return
 }
 if(isPin(perm)){entities(b).forEach(e=>discard(e,b));return}
 const id=identify(perm)
 if(!id)return
 const {row,offset:[a,z]}=id,start=address(row)
 shape(row)[1].forEach(([x,y],j)=>{
  const q=move(b,row[3],x-a,y-z)
  if(q?.permutation.matches('ldsy:gb'+Math.floor((start+j)/16),{'ldsy:slot':(start+j)%16}))q.setType('minecraft:air')
 })
}

// One short-lived ticket per player and placement, never a global last click.
const placements=new Map()
const permission='新建和编辑指路牌需要 ldsign.edit 权限，请联系管理员。'
function permitted(p){
 try{return !!p?.isValid&&p.hasTag('ldsign.edit')}catch{return false}
}
function deny(e,text=permission){
 e.cancel=true
 const p=e.player
 if(p&&e.isFirstEvent!==false)system.run(()=>message(p,text))
}
function remember(e){
 const item=e.itemStack,p=e.player
 if(!items[item?.typeId]||e.cancel)return
 const b=e.block,d=['North','West','South','East'].indexOf(e.blockFace)
 const [x,z]=normal[d]||[0,0],y=e.blockFace==='Up'?1:e.blockFace==='Down'?-1:0
 try{stage(p,b.dimension.id,[b.x+x,b.y+y,b.z+z].join(','),d,item)}
 catch{deny(e,'无法核对安装格，请重试。')}
}
function stage(p,dim,at,d,item){
 const id=JSON.stringify([p.id,dim,at])
 const hit={key:id,d,id:item.typeId,slot:p.selectedSlotIndex,item:item.clone?.(),right:p.isSneaking}
 placements.set(id,hit)
 const expire=()=>{if(placements.get(id)===hit)placements.delete(id)}
 if(system.runTimeout)system.runTimeout(expire,2)
 else system.run(expire)
}
function ticket(b,p){
 return placements.get(JSON.stringify([p.id,b.dimension.id,key(b)]))
}
// The block hook also covers placements with no preceding block interaction.
function beforeGuide(e){
 const p=e.player,b=e.block
 if(p){const old=ticket(b,p);if(old)placements.delete(old.key)}
 if(e.cancel)return
 if(!permitted(p)){deny(e);return}
 try{
  if(!b.isAir){deny(e,'请留出空的安装格。');return}
  const item=p.getComponent('minecraft:equippable')?.getEquipment(EquipmentSlot.Mainhand)
  if(!items[item?.typeId]){deny(e,'请从创造栏选择指路牌。');return}
  const d=['North','West','South','East'].indexOf(e.face)
  stage(p,b.dimension.id,key(b),d,item)
 }catch{deny(e,'无法核对安装格，请重试。')}
}
system.beforeEvents?.startup?.subscribe(({blockComponentRegistry})=>{
 blockComponentRegistry.registerCustomComponent('ldsy:guide_place',{beforeOnPlayerPlace:beforeGuide})
})
// Native placement can debit a survival stack before the after-event.
// Never manufacture a refund for a creative stack, a moved item or a duplicate callback.
function restore(p,hit){
 if(!hit?.item||!Number.isInteger(hit.slot)||!p.isValid)return
 const mode=p.getGameMode()
 if(mode!=='Survival'&&mode!=='Adventure')return
 const bag=p.getComponent('minecraft:inventory')?.container
 if(!bag)return
 const now=bag.getItem(hit.slot)
 if(now?now.amount+1===hit.item.amount&&now.isStackableWith(hit.item):hit.item.amount===1)
  bag.setItem(hit.slot,hit.item)
}
function poleRadius(type,id){
 if(items[id]==='AJ2'&&type==='lds:arm_x')return 2
 if(type==='ldsy:pole'||type==='mtc:ts_post')return 1
 if(/^roadstuff:zz[1-9]$/.test(type))return 2
 if(/:.*(pole|ganzi|_post|_rod|_fence|iron_bars|_pillar)/i.test(type))return 2
}
function backing(b,d,id){
 for(const k of [d,(d+1)%4,(d+3)%4,(d+2)%4]){
  const q=move(b,k,0,0,-1),r=q&&poleRadius(q.typeId,id)
  if(r)return [k,r]
 }
}
function mountAt(b,p,id,hit){
 if(hit&&hit.d>=0){
  const q=move(b,hit.d,0,0,-1)
  return [hit.d,poleRadius(q?.typeId,id)||8]
 }
 const d=(4-Math.round(p.getRotation().y/90))%4
 return backing(b,d,id)||[d,16]
}
function placed({block:b,player:p}){
 if(b.typeId!=='ldsy:gb0'||!isPin(b.permutation))return
 const hit=ticket(b,p)
 if(!hit)return // No matching action. Do not adopt or erase an existing pin.
 placements.delete(hit.key)
 let i
 try{
  if(!permitted(p))throw Error(permission)
  i=items[hit.id]
  if(!i)throw Error('请从创造栏选择指路牌。')
  const [d,r]=mountAt(b,p,hit.id,hit),row=seed(i,d)
  row[4]=r
  const target=i==='AJ2'&&hit.right?move(b,d,1-grids[menu[i][2]][0][0],0):b
  if(!target)throw Error('请先加载整块牌面所在区域。')
  if(!permitted(p))throw Error(permission)
  apply(b,row,undefined,true,false,target)
 }catch(err){
  try{
   if(b.typeId==='ldsy:gb0'&&isPin(b.permutation)&&!entities(b).length)b.setType('minecraft:air')
  }finally{restore(p,hit)}
  message(p,String(err))
  return
 }
 message(p,menu[i][1]+'  ·  右键安装格编辑')
}
world.afterEvents.playerPlaceBlock.subscribe(placed)
const packId='cbb6be12-6b37-4448-9522-662cd94aa301'
const writable={clientWritable:true}
const clips=new Map()
function romanize(text){
 const {chars,phrases}=art[7]
 const suffix=[['大道','AVE.'],['街道','ST.'],['公路','HWY.'],['大街','ST.'],['街','ST.'],['路','RD.'],['巷','LN.']].find(([k])=>text.endsWith(k)&&text.length>k.length)
 const raw=suffix?text.slice(0,-suffix[0].length):text
 let result=''
 for(let j=0;j<raw.length;){
  const phrase=Object.keys(phrases).filter(k=>raw.startsWith(k,j)).sort((a,b)=>b.length-a.length)[0]
  const ch=raw[j],part=phrase?phrases[phrase]:chars[ch]??(/^[a-zA-Z0-9 .-]$/.test(ch)?ch:'')
  if(!part)throw Error('请手动填写「'+ch+'」的拼音。')
  result+=part;j+=phrase?phrase.length:1
 }
 const name=(result+(suffix?' '+suffix[1]:'')).toUpperCase()
 if(name.length>32)throw Error('英文超过 32 字，请手动缩写。')
 return name
}
function edit(p,b,old,done=()=>{}){
 const valid=()=>p.isValid&&p.hasTag('ldsign.edit')&&b.isValid&&p.dimension.id===b.dimension.id&&Math.hypot(p.location.x-b.x,p.location.y-b.y,p.location.z-b.z)<10
 function ready(f,status){
  if(!f.isShowing())return false
  if(valid())return true
  if(p.isValid)status.setData(!p.hasTag('ldsign.edit')?'编辑权限已失效。需要 ldsign.edit，请联系管理员。':
   !b.isValid?'路牌未加载。请重新打开路牌。':'请回到路牌 10 格内再试。')
  return false
 }
 const result=fixed=>fixed?'已使用固化牌面。':'已更新预览。下次开服编译后固化。'
 const errorText=e=>'§c'+(e.message||String(e))+'\n§r未应用，原牌和输入已保留。'
 // Operate on the installed sign only. Never let a pending replacement survive
 // a field change, a cancelled confirmation or the closing of its owner form.
 function tools(f,status,close,refs=[],standalone=false){
  const expanded=new ObservableBoolean(standalone),confirming=new ObservableBoolean(false)
  const prompt=new ObservableString(''),empty=new ObservableBoolean(!clips.has(p.id))
  const caption=new ObservableString('牌面工具'),primary=new ObservableString('')
  let pending,finished=false
  function reset(){
   pending=undefined
   confirming.setData(false)
   expanded.setData(standalone)
   caption.setData('牌面工具')
  }
  for(const ref of refs)ref.subscribe(reset)
  function arm(row,action,x=0,y=0){
   if(finished||!expanded.getData()||!ready(f,status))return
   if(!row){status.setData('先复制一块已安装的牌面。');return}
   const moveOnly=x||y
   const name=row[7]?.name||row[6]?.[3]||row[1][0]||menu[row[0]][1]
   pending={row,x,y}
   prompt.setData(action+' · '+name+'\n'+(moveOnly?'移动已安装的路牌。':'覆盖当前牌面，连同朝向和安装位置一起替换。')+(standalone?'':'未应用的修改将放弃。'))
   primary.setData('确认'+action)
   caption.setData('收起牌面工具')
   expanded.setData(false);confirming.setData(true)
  }
  if(!standalone)f.button(caption,()=>{
   if(finished)return
   if(expanded.getData()||confirming.getData())reset()
   else{expanded.setData(true);caption.setData('收起牌面工具')}
  },{tooltip:'复制、粘贴、移位与离线安装。仅操作已安装的内容。'})
  const opt={visible:expanded}
  if(!standalone)f.label('工具只处理已安装的牌面。请先应用要保留的修改。',opt)
  f.multiButtonRow([
   {label:'复制已安装牌面',onClick:()=>{
    if(!finished&&expanded.getData()&&ready(f,status)){
     clips.set(p.id,old);empty.setData(false)
     status.setData('已复制安装内容。离服时清空剪贴板。')
    }
   }},
   {label:'粘贴牌面',onClick:()=>arm(clips.get(p.id),'粘贴'),options:{disabled:empty,tooltip:'先复制一块已安装的牌面。'}}
  ],opt)
  for(const pair of [[['左移',-1,0],['右移',1,0]],[['上移',0,1],['下移',0,-1]]]){
   f.multiButtonRow(pair.map(([label,x,y])=>({label:label+'一格',onClick:()=>arm(old,label+'一格',x,y)})),opt)
  }
  if(art[8]?.length){
   const choice=new ObservableNumber(0,writable)
   f.dropdown('离线设计',choice,art[8].map((j,value)=>({label:rows[j][7].name,value})),opt)
   f.button('安装所选离线设计',()=>arm(rows[art[8][choice.getData()]],'安装'),opt)
  }
  f.label(prompt,{visible:confirming})
  f.multiButtonRow([{label:'取消操作',onClick:reset},{label:primary,onClick:()=>{
   if(finished||!pending||!ready(f,status))return
   const {row,x,y}=pending
   reset()
   try{
    if(row[7]&&address(row)<0)throw Error('该离线设计未编入当前包。')
    const target=x||y?move(b,old[3],x,y):b
    const fixed=apply(b,row,old,false,false,target)
    finished=true;close();message(p,result(fixed))
   }catch(e){status.setData(errorText(e))}
  }}],{visible:confirming})
  return {reset,dispose(){finished=true;pending=undefined}}
 }
 if(old[7]){
  const f=new CustomForm(p,old[7].name),status=new ObservableString('请在离线设计器中修改双面或特殊材质。')
  f.header('已安装 · '+old[7].size);f.label(status)
  const actions=tools(f,status,()=>f.close(),[],true)
  f.closeButton()
  f.show().catch(e=>console.warn('[LDSign GB offline] '+e)).finally(()=>{actions.dispose();done()});return
 }
 const single=menu[old[0]][0]==='单行名称'
 const choices=single?[]:Object.keys(menu).filter(k=>menu[k][0]===menu[old[0]][0])
 const drafts=new Map([[old[0],[...old]]])
 const freeDrafts=new Map()
 const customFields=new Map()
 const spelling=new Map()
 // Parse explicit units once. The dropdown remains authoritative afterwards.
 function linkDistance(text,unit){
  text.subscribe(s=>{
   const match=/^(\d{1,6}(?:\.\d{1,2})?)\s*(km|m)$/i.exec(s.trim())
   if(!match)return
   unit.setData(match[2].toLowerCase()==='m'?1:0)
   text.setData(match[1])
  })
 }
 function reader(ref,trim=false){
  const read=()=>trim?ref.getData().trim():ref.getData()
  read.ref=ref
  return read
 }
 function customForm(source){
  if(!valid()){done();return}
  const [i,values,c,d,r,off=0]=source
  const [,name,size,defs]=menu[i]
  const input=freeDrafts.get(i)||source
  const resume=customFields.get(i)
  const dims=size.split('×').map(Number)
  const identity=defs.findIndex(a=>/路线|高速编号/.test(a[0]))
  const route=i==='5'?(values[1]||'G')+values[0]:values[identity]||''
  const places=defs.flatMap(([k],j)=>!(off&(1<<j))&&/去向|^地点|^路名|名称|^直行$|景区|设施|^文字|界名|管理单位|车道$/.test(k)?[values[j]]:[])
  const title=places.filter(Boolean).join(' ')||(!route?name:'')
  const dj=defs.findIndex(a=>a[0]==='距离')
  const unit=defs.findIndex(a=>a[0]==='单位')
  const dist=dj<0||off&(1<<dj)?'':distance(values[dj],values[unit]||defaultUnit(i))
  const entrance=Number(i)>=29&&Number(i)<=32
  const base=input[6]||[route?(title?2:1):0,i==='5'?' GSXY'.indexOf(route[0]):0,route||'G15',title,i==='29'?'西':'',i==='29'?'东':'',entrance?1:0,entrance?'入口':'',dist,c]
  const modes=['纯文本','仅符号','符号加文本'],kinds=['高速公路','G 国道','S 省道','X 县道','Y 乡道','普通路名']
  const arrows=['关闭','直行','右上','向右','右下','向下','左下','向左','左上','左转','右转','掉头']
  const f=new CustomForm(p,'自定义整牌  '+(exitMain(i)?size.replace('×3','×2'):size))
  let closed=false,back=false,tab=resume?.tab??0
  const status=new ObservableString(''),refs=[]
  const vis=()=>new ObservableBoolean(false)
  const sections=['内容','方位','箭头与距离','安装与配色'],panes=sections.map(vis)
  const textOn=vis(),symbolOn=vis(),highOn=vis(),numOn=vis(),streetOn=vis()
  const leftOn=vis(),rightOn=vis(),distOn=vis()
  const selected=new ObservableString('')
  for(let n=0;n<4;n+=2)f.multiButtonRow([n,n+1].map(j=>({label:sections[j],onClick:()=>{actions.reset();tab=j;refresh()},options:{disabled:panes[j]}})))
  f.header(selected)
  function field(label,v,visible,type='text',labels){
   // Keep hidden fields (including unfinished distances) on a round trip.
   if(resume&&label!=='牌面朝向'&&label!=='安装位置')v=resume.values[refs.length]??v
   const item=type==='text'?new ObservableString(v,writable):type==='toggle'?new ObservableBoolean(v,writable):new ObservableNumber(v,writable)
   if(type==='list')f.dropdown(label,item,labels.map((label,value)=>({label,value})),{visible})
   else if(type==='toggle')f.toggle(label,item,{visible})
   else f.textField(label,item,{visible})
   refs.push(item)
   return reader(item,type==='text')
  }
  const mode=field('显示方式',base[0],panes[0],'list',modes)
  const kind=field('符号类型',base[1],symbolOn,'list',kinds)
  const high=field('高速编号',base[1]===0?base[2]:'G15',highOn)
  const num=field('三位数字',base[1]>=1&&base[1]<=4?base[2].slice(1):'105',numOn)
  const street=field('路名框文字',base[1]===5?base[2]:base[3].split(' ')[0]||'建业街',streetOn)
  const titleText=field('牌面文字',base[3],textOn)
  const ej=defs.findIndex(a=>a[0].includes('英文'))
  const subtitle=field('英文行（可空）',base[11]??(ej>=0&&!(off&(1<<ej))?values[ej]:''),panes[0])
  const left=field('显示左方位',!!base[4],panes[1],'toggle')
  const leftDir=field('左方位',base[10]&1?0:Math.max(0,cardinals.indexOf(base[4])+1),leftOn,'list',['自动',...cardinals])
  const right=field('显示右方位',!!base[5],panes[1],'toggle')
  const rightDir=field('右方位',base[10]&2?0:Math.max(0,cardinals.indexOf(base[5])+1),rightOn,'list',['自动',...cardinals])
  const angle=field('箭头方向',base[6],panes[2],'list',arrows)
  const caption=field('下行文字（可空）',base[7],panes[2])
  const hasDist=field('显示距离',!!base[8],panes[2],'toggle')
  const amount=field('距离',base[8].replace(/\s*(km|m)$/i,''),distOn)
  const metric=field('距离单位',/ m$/i.test(base[8])?1:0,distOn,'list',['km','m'])
  linkDistance(amount.ref,metric.ref)
  const baseColor=source[6]?.[9]??c
  const direction=field('牌面朝向',source[3],panes[3],'list',cardinals)
  const depths=[16,1,2,3,8],depth=field('安装位置',depths.indexOf(source[4]),panes[3],'list',['独立居中','贴细杆','贴方杆','贴粗杆','贴墙'])
  const tint=i==='F'?()=>0:field('底色',input[2]>2?0:input[2],panes[3],'list',['蓝色','绿色',...(['T','旅1','旅2'].includes(i)?['棕色']:[])])
  function read(){
   const side=(on,get,j)=>!on()?'':get()?cardinals[get()-1]:compass('7',j,direction())
   const code=kind()===0?high().toUpperCase():kind()===5?street():' GSXY'[kind()]+num()
   const length=hasDist()?distance(amount(),metric()?'m':'km'):''
   const data=[mode(),kind(),code,titleText(),side(left,leftDir,1),side(right,rightDir,2),angle(),caption(),length,baseColor,(left()&&!leftDir()?1:0)|(right()&&!rightDir()?2:0),subtitle()]
   return [i,values,tint(),direction(),depths[depth()],exitMain(i)?off|separate:off,data]
  }
  function check(row){
   if(!values[0]||values.some(s=>s.length>32||/[\x00-\x1f]/.test(s))||(i==='5'&&!/^\d{3}$/.test(values[0])))throw Error('请先返回原版式，检查原有文字和编号。')
   if(hasDist()&&!row[6][8])throw Error('请填写有效距离，例如 0.8。')
   freeData(row,...dims)
   for(const s of row[6])if(typeof s==='string'){
    if(s.length>64)throw Error('单栏超出 '+(s.length-64)+' 个字符。')
    if(/[\x00-\x1f]/.test(s))throw Error('请去掉换行。')
   }
  }
  const invalid=new ObservableBoolean(false)
  function refresh(){
   if(closed)return
   panes.forEach((v,j)=>v.setData(j===tab))
   selected.setData(sections[tab]+'  ·  '+(tab+1)+' / 4')
   const symbol=tab===0&&mode()!==0
   symbolOn.setData(symbol);textOn.setData(!tab&&mode()!==1)
   highOn.setData(symbol&&!kind());numOn.setData(symbol&&kind()>0&&kind()<5);streetOn.setData(symbol&&kind()===5)
   leftOn.setData(tab===1&&left());rightOn.setData(tab===1&&right());distOn.setData(tab===2&&hasDist())
   const row=read(),a=row[6]
   try{
    check(row);invalid.setData(false)
    const parts=[a[4],a[0]!==0?a[2]:'',a[5]].filter(Boolean)
    const footer=[a[7],a[8]].filter(Boolean)
    if(a[6])footer[[6,7,8,9,11].includes(a[6])?'unshift':'push'](arrows[a[6]])
    status.setData([parts.join('  '),a[0]!==1?a[3]:'',a[11],footer.join('  ')].filter(Boolean).join('\n'))
   }catch(e){invalid.setData(true);status.setData('§c'+e.message+'\n§r请修改后再应用。')}
  }
  f.divider()
  f.label(status)
  f.button('应用到路牌',()=>{
   if(closed||!ready(f,status))return
   try{
    const row=read();check(row)
    const fixed=apply(b,row,old)
    closed=true;f.close();message(p,result(fixed))
   }catch(e){status.setData(errorText(e))}
  },{disabled:invalid,tooltip:'用整牌设计替换当前路牌。'})
  f.button('返回原版式',()=>{
   if(closed||!ready(f,status))return
   customFields.set(i,{tab,values:refs.map(o=>o.getData())})
   const row=read();freeDrafts.set(i,row)
   const prev=[i,values,baseColor,row[3],row[4]]
   if(off)prev.push(off)
   drafts.set(i,prev);back=true;closed=true;f.close()
  })
  const actions=tools(f,status,()=>{closed=true;f.close()},refs)
  f.closeButton()
  refs.forEach(o=>o.subscribe(refresh));refresh()
  return f.show().catch(e=>console.warn('[LDSign GB custom] '+e)).finally(()=>{
   actions.dispose();closed=true
   if(back)system.run(()=>{try{show(i)}catch(e){done();console.warn('[LDSign GB return] '+e)}})
   else done()
  })
 }

 function show(i){
  if(!valid()){done();return}
  const [group,name,size,baseDefs]=menu[i],defs=defsFor(i,baseDefs),prev=drafts.get(i)||seed(i,old[3])
  const data=[i,defs.map((a,j)=>prev[1][j]??a[1]),prev[2],prev[3],drafts.has(i)?prev[4]:old[4],prev[5]||0]
  const displaySize=exitMain(i)?size.replace('×3','×2'):size
  const kindName=single?'单行名称':crossing(i)?i==='LD'?'十字路口 · 附牌':'十字路口':i==='71'?'ETC 车道':name.length>9?(group.length>9?'指路牌':group):name
  const f=new CustomForm(p,kindName+'  '+displaySize)
  const status=new ObservableString(''),title=new ObservableString('')
  const config=new ObservableBoolean(false),types=new ObservableBoolean(false)
  const state=()=>new ObservableBoolean(false)
  const visible=defs.map(state),active=defs.map(state),manual=defs.map(state)
  const names=['中文','中文','中文','道路一','方位','英文','英文','英文','副名','副名','副名']
  const sub=['中文','英文','距离','道路二','距离','距离','距离']
  const short={'可见车距确认线':'车距线','严管街路名称':'严管街路','↑ 直行车道':'直行车道','→ 右转车道':'右转车道'}
  const controls=defs.map(([label],j)=>{
   const key=single?'文字':crossing(i)?(j<baseDefs.length?(names[j]||'严管街路'):sub[j-baseDefs.length]):label.replace(/（.*?）/g,'').replace('高速公路','高速').replace('公路编号','编号').replace('出口编号','出口号')
   return new ObservableString(short[key]||key)
  })
  const refs=[]
  const unitIndex=i==='70'?1:['75','76'].includes(i)?2:-1
  const hidden=j=>j===unitIndex||exitMain(i)&&j<(Number(i)<=46||i==='48'?2:1)
  const tabs=defs.map((_,j)=>j).filter(j=>!hidden(j))
  let page=tabs[0],closed=false,next,lastField=tabs[0]
  const content=state(),invalid=state(),selected=defs.map(state)
  const sectionActive=Array.from({length:6},state)
  const button=(label,onClick,options)=>({label,onClick,options})
  function open(n){
   actions.reset()
   page=n
   if(n>=0)lastField=n
   refresh()
  }
  const navigation=[
   button('编辑内容',()=>open(lastField),{disabled:content}),
   button('安装与配色',()=>open(page===-1?lastField:-1),{disabled:config})
  ]
  if(choices.length>1)navigation.push(button('切换款式',()=>open(page===-2?lastField:-2),{disabled:types}))
  f.multiButtonRow(navigation)
  const groups=crossing(i)?[['直行',[0,5,8,baseDefs.length+4]],['左转',[1,6,9,baseDefs.length+5]],['右转',[2,7,10,baseDefs.length+6]],['远端',[baseDefs.length,baseDefs.length+1,baseDefs.length+2]],['相交道路',[3,baseDefs.length+3]],[i==='LD'?'附牌':'方位',i==='LD'?[4,11]:[4]]]:[]
  let section=0
  const remembered=groups.map(g=>g[1][0])
  const groupBars=groups.map(state)
  function selectGroup(n){remembered[section]=lastField;section=n;open(remembered[n])}
  if(groups.length){
   for(const order of [[1,0,2],[3,4,5]])f.multiButtonRow(order.map(j=>button(['直行','左转','右转','远端','相交路',i==='LD'?'附牌':'方位'][j],()=>selectGroup(j),{disabled:sectionActive[j],imageDetails:{imagePackId:packId,imageSrc:'textures/guide/section'+j+'.png'}})),{visible:content})
  }
  const itemsRow=(ids,vis)=>{
   const width=ids.length===3||ids.length>4?3:2
   for(let a=0;a<ids.length;a+=width){
    const row=ids.slice(a,a+width).map(j=>button(controls[j],()=>open(j),{disabled:selected[j],tooltip:defs[j][0]}))
    if(row.length===1)f.button(row[0].label,row[0].onClick,{visible:vis,disabled:selected[ids[a]]})
    else f.multiButtonRow(row,{visible:vis})
   }
  }
  if(groups.length)groups.forEach((g,j)=>itemsRow(g[1],groupBars[j]))
  else if(tabs.length>5){
   const current=new ObservableNumber(tabs[0],writable)
   f.dropdown('编辑栏目',current,tabs.map(j=>({label:defs[j][0],value:j})),{visible:content})
   current.subscribe(j=>{if(tabs.includes(j))open(j)})
  }else if(tabs.length>1)itemsRow(tabs,content)
  f.divider()
  f.header(title)
  const enabled=defs.map((a,j)=>new ObservableBoolean(!(data[5]&(1<<j)),writable))
  const ends=groups.slice(0,3).map(([name],j)=>{
   const o=new ObservableBoolean(!!(data[5]&(1<<(25+j))),writable)
   f.toggle(name+'此路不通',o,{visible:visible[j]});refs.push(o);return o
  })
  const follow=defs.map((a,j)=>new ObservableBoolean(!(data[5]&(1<<(20+j))),writable))
  const optional=j=>!hidden(j)&&!designs[i][0].includes(j)&&!(i==='5'||i==='71')&&defs.length>1
  function list(label,labels,index,visible){
   const value=new ObservableNumber(Math.max(0,index),writable)
   f.dropdown(label,value,labels.map((label,value)=>({label,value})),{visible})
   refs.push(value)
   return reader(value)
  }
  const roadClass=i==='5'?list('公路类别',['G 国道','S 省道','X 县道','Y 乡道'],'GSXY'.indexOf(prev[1][1]||'G'),visible[0]):null
  const textFields=[]
  let readUnit,lanesCount
  const inputs=defs.map(([label,initial,opts],j)=>{
   const v=data[1][j]
   if(j===unitIndex)return ()=>readUnit()
   if(hidden(j))return ()=>v
   if(optional(j)){f.toggle('显示'+label,enabled[j],{visible:active[j]});refs.push(enabled[j])}
   const auto=autoField(i,j)
   if(auto){f.toggle('随行车方向更新',follow[j],{visible:visible[j]});refs.push(follow[j])}
   if(single)label="牌面文字"
   if(i==='71'||(i==='66'&&j===2)){
    const o=new ObservableNumber(Number(v),writable)
    const speed=i==='66',limit=speed?120:5
    if(i==='71'&&!j)lanesCount=o
    if(i==='71'&&j){
     lanesCount.subscribe(n=>{if(o.getData()>n)o.setData(n)})
     o.subscribe(n=>{if(n>lanesCount.getData())lanesCount.setData(n)})
    }
    refs.push(o)
    f.slider(label,o,speed?5:1,limit,{step:1,visible:visible[j],description:speed?'单位：千米 / 小时':j?'超过总数时，车道总数会一并增加。':'减少车道时，ETC 数会同步缩减。'})
    return ()=>String(o.getData())
   }
   if(opts&&!label.includes('距离')){
    const keys=Object.keys(opts),read=list(label,Object.values(opts),keys.indexOf(v),auto?manual[j]:visible[j])
    return ()=>auto&&follow[j].getData()?compass(i,j,direction()):keys[read()]
   }
   if(label.includes('距离')){
    const o=new ObservableString(v.replace(/\s*(km|m)$/i,''),writable)
    refs.push(o);f.textField(label.replace('（米）',''),o,{visible:visible[j]})
    const fallback=unitIndex>=0?data[1][unitIndex]:defaultUnit(i)
    const current=/(km|m)$/i.exec(v)?.[1].toLowerCase()||fallback
    const unit=list('距离单位',['km','m'],current==='m'?1:0,visible[j])
    linkDistance(o,unit.ref)
    const value=()=>distance(o.getData().trim(),unit()?'m':'km')
    if(unitIndex>=0)readUnit=()=>value().split(' ')[1]||(unit()?'m':'km')
    return ()=>{
     const s=o.getData().trim(),full=value()
     if(!full)return s
     if(crossing(i))return full
     const [num,u]=full.split(' ')
     if(unitIndex>=0)return num
     if(u===defaultUnit(i)&&!initial.endsWith('km'))return num
     return num+u
    }
   }
   const toggle=['true','false'].includes(initial)
   const o=toggle?new ObservableBoolean(v==='true',writable):new ObservableString(v,writable)
   refs.push(o)
   if(!toggle)textFields[j]=o
   if(roadClass&&j===0)o.subscribe(s=>{
    const match=/^([GSXY])(\d{3})$/i.exec(s.trim())
    if(!match)return
    roadClass.ref.setData('GSXY'.indexOf(match[1].toUpperCase()))
    o.setData(match[2])
   })
   if(toggle)f.toggle(label,o,{visible:visible[j]})
   else{
    const description=i==='5'?'填写三位数字（如 008），或直接输入 S008。':
     /路线|高速编号/.test(label)?'例如 G15 或 S11。':
     label.includes('英文')?'手动修改会暂停拼音联动。':''
    f.textField(label,o,{visible:visible[j],...(description?{description}:{})})
   }
   return ()=>String(o.getData()).trim()
  })
  const pinyinIssues=new Map()
  const pairs=crossing(i)?[[0,5],[1,6],[2,7],[baseDefs.length,baseDefs.length+1]]:i==='AJ'||i==='AJ2'?[[0,1]]:[]
  for(const [a,b] of pairs){
   const src=textFields[a],dst=textFields[b]
   if(!src||!dst)continue
   // Paired fields share one spelling mode across the two template heights.
   const key=a===baseDefs.length?'far':a
   const state=spelling.get(key)??{auto:!dst.getData()||dst.getData()===defs[b][1]}
   spelling.set(key,state)
   if(state.issue)pinyinIssues.set(b,state.issue)
   let writing=false
   function resetSpelling(auto){
    state.auto=auto;state.issue=undefined;pinyinIssues.delete(b)
   }
   dst.subscribe(()=>{if(!writing)resetSpelling(false)})
   function fill(){
    try{const v=romanize(src.getData().trim());writing=true;resetSpelling(true);dst.setData(v);refresh()}
    catch(e){state.issue=e.message;pinyinIssues.set(b,e.message);refresh()}
    finally{writing=false}
   }
   src.subscribe(()=>{if(state.auto)fill()})
   f.button('按中文重新生成拼音',fill,{visible:visible[b],tooltip:'替换当前英文，恢复跟随中文。手动修改英文会暂停联动。'})
  }
  const direction=list('牌面朝向',cardinals,data[3],config)
  const depths=[16,1,2,3,8]
  const radius=list('安装位置',['独立居中','贴细杆','贴方杆','贴粗杆','贴墙'],depths.indexOf(data[4]),config)
  const ink=single?list('底色',['国标蓝','国标绿','白底黑字'],data[2]===5?2:data[2],config):(Number(i)>=29||i==='4')?list('底色',['国标蓝','国标绿'],data[2],config):()=>data[2]
  function read(){
   let off=exitMain(i)?separate:0
   ends.forEach((o,j)=>{if(o.getData())off|=1<<(25+j)})
   for(let j=0;j<defs.length;j++){
    if(optional(j)&&!enabled[j].getData())off|=1<<j
    if(autoField(i,j)&&!follow[j].getData())off|=1<<(20+j)
   }
   const v=inputs.map(fn=>fn())
   if(roadClass){
    const kind='GSXY'[roadClass()]
    if(kind!=='G')v.push(kind)
    return [i,v,kind==='G'?3:kind==='S'?4:5,direction(),depths[radius()]]
   }
   if(crossing(i)&&!v.slice(baseDefs.length).some(Boolean))v.length=baseDefs.length
   const color=ink()
   const row=[single?(color===1?'37':'6'):i,v,single&&color===2?5:color,direction(),depths[radius()]]
   if(off)row.push(off)
   return row
  }
  function refresh(){
   if(closed)return
   const row=read(),v=row[1]
   config.setData(page===-1);types.setData(page===-2)
   content.setData(page>=0)
   groupBars.forEach((s,j)=>{s.setData(page>=0&&j===section);sectionActive[j].setData(j===section)})
   defs.forEach((_,j)=>{
    const on=enabled[j].getData(),here=page===j
    selected[j].setData(here)
    active[j].setData(here)
    visible[j].setData(here&&on)
    manual[j].setData(here&&on&&!follow[j].getData())
   })
   const label=single?'牌面文字':defs[page]?.[0]
   title.setData(page===-1?'安装与配色':page===-2?'选择版式':groups.length?groups[section][0]+' · '+controls[page].getData():label)
   const show=j=>enabled[j].getData()?v[j]||'':''
   const k=baseDefs.length
   const road=(j,n)=>show(j)?[show(j),show(n),ends[j]?.getData()?'尽头':''].filter(Boolean).join(' '):''
   const blocked=ends[0]?.getData()&&enabled[0].getData()
   const lines=crossing(i)?[!blocked&&show(0)&&road(k,k+2)&&'远端  '+road(k,k+2),blocked?'直行  此路不通':show(0)&&'直行  '+road(0,k+4),show(1)&&'左转  '+road(1,k+5),show(2)&&'右转  '+road(2,k+6),[show(3),show(k+3)].filter(Boolean).join('  ')]:
    roadClass?[(v[1]||'G')+v[0]]:defs.map((a,j)=>hidden(j)?'':a[0].includes('距离')?distance(show(j),unitIndex>=0?v[unitIndex]:defaultUnit(i)):show(j)&&a[2]?.[v[j]]||show(j)).filter(t=>t!=='true'&&t!=='false')
   const brief=lines.filter(Boolean).join(crossing(i)?'\n':'  ')
   try{
    validate(row)
    invalid.setData(false)
    const summary=page===-1?'牌面朝'+cardinals[row[3]]+' · 来车驶向'+cardinals[(row[3]+2)%4]:
     page===-2?'切换后仍可修改，应用后才会替换原牌。':
     i==='71'?'共 '+v[0]+' 条车道 · ETC '+v[1]+' 条':brief
    const hint=crossing(i)&&blocked&&(section===3||section===0)?'直行已封闭，直行和远端内容暂不显示。':
     crossing(i)&&section===3&&!show(0)?'先启用直行，才能显示远端。':''
    status.setData([hint,summary].filter(Boolean).join('\n')||'当前没有显示内容。')
   }catch(err){invalid.setData(true);status.setData('§c'+err.message+'\n§r请修改后再应用。')}
  }
  for(const o of refs)o.subscribe(refresh)
  function swap(k){
   if(closed||!ready(f,status))return
   if(k===i){open(lastField);return}
   closed=true;drafts.set(i,read())
   const row=structuredDraft(k)
   function structuredDraft(k){
    if((i==='AJ'||i==='AJ2')&&(k==='AJ'||k==='AJ2')){
     const [,values,...rest]=drafts.get(i)
     return [k,values.slice(),...rest]
    }
    if(!crossing(k))return drafts.get(k)||seed(k,direction())
    const [,v,c,d,r,off=0]=drafts.get(i),to=menu[k][3].length
    const a=v.slice(0,11)
    if(to===12)a.push(drafts.get(k)?.[1][11]??menu[k][3][11][1])
    const extra=to===12?(drafts.get(k)?.[5]&2048):0
    const mask=(off&~((1<<20)-1))|(off&2047)|extra|(((off&0xfffff)>>>baseDefs.length)<<to)
    return [k,a.concat(v.slice(baseDefs.length)),c,d,r,mask]
   }
   row[3]=direction();row[4]=depths[radius()]
   drafts.set(k,row);next=k;f.close()
  }
  if(choices.length>1)for(const k of choices){
   const base=seed(k,0)
   f.button(k==='AJ'?'3×1 路名牌（标准）':k==='AJ2'?'4×2 路名牌（信号灯挂装）':menu[k][1],()=>swap(k),{visible:types,imageDetails:{imagePackId:packId,imageSrc:images[variant(base)[0]]+'.png'}})
  }
  f.divider()
  f.label(status)
  let endProof
  // Form-local proof. No world shape, entity, persistence or transmission to observers.
  if(single){
   const proof=new ObservableString(''),source=b.typeId
   let expiry
   function clearProof(){
    if(expiry!==undefined)system.clearRun(expiry)
    expiry=undefined
    if(!closed)proof.setData('')
   }
   f.label(proof,{visible:content})
   for(const ref of refs)ref.subscribe(clearProof)
   f.button('校对单行文字',()=>{
    clearProof()
    try{
     if(closed||!ready(f,status)||b.typeId!==source)return
     const row=read(),name=String(row[1][0]||'').trim()
     if(!name||[...name].length>24||/[§\r\n]/.test(name)){
      status.setData('校样限 1 至 24 字，不含换行或格式码。长文字请用完整预览。');return
     }
     const until=system.currentTick+300
     expiry=system.runInterval(()=>{
      try{if(closed||!valid()||b.typeId!==source||system.currentTick>=until)clearProof()}
      catch{clearProof()}
     },5)
     proof.setData('校样 · 朝'+cardinals[row[3]]+'（未应用）\n'+name)
    }catch{clearProof();status.setData('校样不可用，请用原预览。')}
   },{visible:content,disabled:invalid,tooltip:'仅自己可见，修改后清除。最多显示 15 秒。'})
   endProof=clearProof
  }
  function validate(row){
    const v=row[1]
    for(let j=0;j<defs.length&&j<v.length;j++){
     const [label,initial,opts]=defs[j],s=v[j]
     if(hidden(j))continue
     if(!s&&j>=baseDefs.length)continue
     const dist=label.includes('距离')
     let issue
     if(typeof s!=='string'||s.length>32||/[\x00-\x1f§]/.test(s))issue='「'+label+'」限单行 32 字，不能含格式码。'
     else if(dist&&s&&!distance(s))issue='「'+label+'」请填有效距离，例如 0.8 km 或 800 m。'
     else if(!s&&initial&&!/副名|英文|后缀/.test(label))issue='请填写「'+label+'」。'
     else if(!opts&&!dist&&/^\d+(\.\d+)?$/.test(initial)&&!/^\d{1,6}(\.\d{1,2})?$/.test(s))issue=label+'请填写数字。'
     else if(/路线|高速编号/.test(label)&&!/^[GS]\d{1,6}[A-Z]?$/.test(s))issue=label+'请填 G 或 S 开头的编号。'
     if(row[5]&(1<<j)){
      // Only sanitize the commit copy. Re-enabling a field restores its draft.
      if(issue||!s)v[j]=initial
     }else if(issue)throw Error(issue)
    }
    if(crossing(i)&&[0,1,2].every(j=>row[5]&(1<<j)))throw Error('直行、左转、右转请至少保留一个方向。')
    if(crossing(i)){
     const k=baseDefs.length,on=j=>!(row[5]&(1<<j))&&v[j]
     if(!ends[0].getData()&&on(0)&&!on(k)&&(on(k+1)||on(k+2))&&!(row[5]&(1<<k)))throw Error('请先填写远端路名。')
    }
    if(i==='5')routeText(v[0])
    if(i==='71'&&(!v.every(s=>/^[1-5]$/.test(s))||+v[1]>+v[0]))throw Error('车道数为 1 至 5，ETC 数不能超过车道数。')
    if(i==='75'&&!v.slice(3).includes('true'))throw Error('请至少选一项设施。')
    if(i==='66'&&(!Number.isInteger(+v[2])||+v[2]<5||+v[2]>120))throw Error('建议速度应为 5 至 120。')
    variant(row)
    if(i!=='5'&&address(row)<0){
     if(crossing(i))junctionData(row,i==='LD'?38:30,row[4],0)
     else panelData(row,0,row[4],variant(row)[0])
    }
    for(const [j,reason] of pinyinIssues)if(!(row[5]&(1<<j)))throw Error(defs[j][0]+' · '+reason)
  }
  f.button('应用到路牌',()=>{
   if(closed||!ready(f,status))return
   try{
    const row=read()
    validate(row)
    const fixed=apply(b,row,old)
    closed=true;f.close()
    message(p,result(fixed))
   }catch(err){status.setData(errorText(err))}
  },{disabled:invalid,tooltip:'写入牌面内容、配色和安装位置。'})
  f.spacer()
  f.button('自定义整牌',()=>{
   if(closed||!ready(f,status))return
   next=read();drafts.set(i,next);closed=true;f.close()
  },{tooltip:'自定义符号、箭头与文字。返回后仍可继续编辑。'})
  const actions=tools(f,status,()=>{closed=true;f.close()},refs)
  f.closeButton()
  open(tabs[0])
  return f.show().catch(err=>console.warn('[LDSign GB form] '+err)).finally(()=>{
   actions.dispose();endProof?.()
   closed=true
   if(next)system.run(()=>{try{Array.isArray(next)?customForm(next):show(next)}catch(err){done();console.warn('[LDSign GB switch] '+err)}})
   else done()
  })
 }
 if(old[6])customForm(old)
 else show(old[0])
}
// Same lifetime as the road editor: one form at a time, release on close/disconnect.
const editing=new Set()
world.afterEvents.playerLeave.subscribe(({playerId})=>{editing.delete(playerId);clips.delete(playerId)})
world.beforeEvents.playerInteractWithBlock.subscribe(e=>{
 const b=e.block,p=e.player
 if(items[e.itemStack?.typeId]&&!permitted(p)){deny(e);return}
 if(!b.typeId.startsWith('ldsy:gb')&&!b.typeId.startsWith('ldsy:panel')){remember(e);return}
 if(!p.isValid)return
 if(!permitted(p)){
  if(e.isFirstEvent!==false)system.run(()=>message(p,permission))
  return
 }
 e.cancel=true
 const id=p.id
 if(e.isFirstEvent===false||editing.has(id))return
 const dim=b.dimension,loc=b.location
 editing.add(id)
 const done=()=>editing.delete(id)
 function launch(attempt){
  try{
   const player=world.getEntity(id),here=dim.getBlock(loc)
   if(!player?.isValid||player.typeId!=='minecraft:player'||!here?.isValid){done();return}
   const part=identify(here.permutation)
   if(!part&&!isPin(here.permutation)){done();return}
   const q=part?move(here,part.row[3],-part.offset[0],-part.offset[1]):panel(here.permutation)?findPanel(here,here.permutation)?.base:here
   const row=q&&original(q)
   if(row){edit(player,q,row,done);return}
   if(attempt<2){system.runTimeout(()=>launch(attempt+1),2);return}
   done()
   message(player,'未找到有效牌面，请检查安装格。')
  }catch(err){done();console.warn('[LDSign GB edit] '+err+' '+err.stack)}
 }
 system.run(()=>launch(0))
})
