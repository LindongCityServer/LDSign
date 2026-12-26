import {world,system,BlockPermutation} from '@minecraft/server'
import {CustomForm,ObservableString,ObservableBoolean,ObservableNumber} from '@minecraft/server-ui'
import {bus} from './bus_index.js'

const parts=id=>/^ldsy:bus(\d+)_(\d)$/.exec(id)
const norm=s=>s.trim().replace(/(地铁站|公交站|站)$/,'')||s.trim()
// Keep card order and direction. Recompute the station position after route edits.
function lookupKey([name,items,style]){
 const station=norm(name)
 return JSON.stringify([station,style,items.map(([k,i])=>{
  const seq=bus.routes[k]?.[1]??[]
  if(seq[i]&&norm(seq[i])===station)return [k,i]
  const candidates=seq.map((s,j)=>norm(s)===station?j:-1).filter(j=>j>=0)
  return [k,candidates.sort((a,b)=>Math.abs(a-i)-Math.abs(b-i))[0]??i]
 })])
}
const slots=new Map((bus.active??bus.slots.map((_,i)=>i)).map(i=>[lookupKey(bus.slots[i]),i]))
const stations=new Map()
for(const [k,[line,seq]] of Object.entries(bus.routes)){
 seq.forEach((name,i)=>{
  const n=norm(name)
  if(!stations.has(n))stations.set(n,[])
  stations.get(n).push({name,k,i,label:line+'　往 '+seq.at(-1)})
 })
}
const cells=new Map()
for(const point of bus.points??[]){
 const id=Math.floor(point[0]/32)+','+Math.floor(point[1]/32)
 if(!cells.has(id))cells.set(id,[])
 cells.get(id).push(point)
}
function nearest(b){
 if(!['overworld','minecraft:overworld'].includes(b.dimension.id))return ''
 let name='',best=1024
 const x=Math.floor(b.x/32),z=Math.floor(b.z/32)
 for(let i=x-1;i<=x+1;i++)for(let j=z-1;j<=z+1;j++){
  for(const [px,pz,s] of cells.get(i+','+j)??[]){
   const d=(px-b.x)**2+(pz-b.z)**2
   if(d<=best){name=s;best=d}
  }
 }
 return name
}
function blockId(id,i){
 const n=i===4?bus.heads[id]:i?bus.owners[id][i-1]:id<bus.legacy?id:0
 return 'ldsy:bus'+n+'_'+i
}
function panel(id,i){return bus.panels[id][i-1]??0}
const prefix='ldsy:bus_pending_'
const key=b=>prefix+[b.dimension.id,b.x,b.y,b.z].join('_')
function prop(b,id,dir,p=0){
 const states=id.endsWith('_0')?{}:{'ldsy:dir':dir}
 if(p)states['ldsy:panel']=p
 b.setPermutation(BlockPermutation.resolve(id,states))
}
const direction=b=>b.above(1).permutation.getState('ldsy:dir')
// A broken layer must be read from the event's old permutation.
const reverse=new Map(bus.owners.map((o,j)=>[[...o,...bus.panels[j]].join(','),j]))
function identity(b,broken,old){
 const ids=[],values=[]
 for(let i=1;i<=3;i++){
  const x=i===broken?null:b.above(i)
  const m=parts(x?x.typeId:old.type.id)
  if(!m||+m[2]!==i)return
  ids.push(m[1])
  values.push((x?x.permutation:old).getState('ldsy:panel')??0)
 }
 return reverse.get([...ids,...values].join(','))
}
function complete(b){
 if(parts(b?.typeId)?.[2]!=='0')return false
 const id=identity(b)
 return id!==undefined&&b.typeId===blockId(id,0)&&b.above(4)?.typeId===blockId(id,4)
}
function apply(b,id,dir){
 if(!complete(b))return false
 const blocks=[b,...[1,2,3,4].map(i=>b.above(i))]
 const old=blocks.map(x=>x.permutation)
 try{blocks.forEach((x,i)=>prop(x,blockId(id,i),dir,panel(id,i)))}
 catch(e){blocks.forEach((x,i)=>x.setPermutation(old[i]));throw e}
 world.setDynamicProperty(key(b),undefined)
 return true
}
world.afterEvents.playerPlaceBlock.subscribe(({block:b,player:p})=>{
 if(b.typeId!=='ldsy:bus0_0')return
 try{
  const above=[1,2,3,4].map(i=>b.above(i))
  if(!above.every(x=>x?.isAir))throw Error('space')
  const dir=(Math.round(p.getRotation().y/90)+4)%4
  above.forEach((x,i)=>prop(x,'ldsy:bus0_'+(i+1),dir))
 }catch{
  b.setType('minecraft:air')
  p.sendMessage('公交站牌需要连续五格净空。')
 }
})
world.afterEvents.playerBreakBlock.subscribe(({block,brokenBlockPermutation:old})=>{
 const m=parts(old.type.id)
 if(!m)return
 const b=+m[2]?block.below(+m[2]):block
 const slot=identity(b,+m[2],old)
 if(!bus.slots[slot])return
 world.setDynamicProperty(key(b),undefined)
 for(let i=0;i<5;i++){
  const x=i?b.above(i):b
  if(x.typeId===blockId(slot,i))x.setType('minecraft:air')
 }
})
// Reuse the existing unloaded-chunk retry path only for heads that split.
if(bus.repairs.length)world.afterEvents.worldLoad.subscribe(()=>{
 for(const [d,x,y,z,slot,head] of bus.repairs){
  const dim=['minecraft:overworld','minecraft:nether','minecraft:the_end'][d]
  const k=prefix+[dim,x,y,z].join('_')
  if(!world.getDynamicProperty(k))world.setDynamicProperty(k,JSON.stringify({dim,loc:{x,y,z},slot,head}))
 }
})
// Retry only saved, unfinished placements. Unloaded chunks are left alone.
const queued=new Set()
let cursor=0
system.runInterval(()=>{
 const keys=world.getDynamicPropertyIds().filter(k=>k.startsWith(prefix))
 for(let n=0;n<Math.min(12,keys.length);n++){
  const k=keys[cursor++%keys.length]
  const {dim,loc,row,dir,slot,head}=JSON.parse(world.getDynamicProperty(k))
  if(slot!==undefined){
   try{
    const b=world.getDimension(dim).getBlock(loc)
    if(!b)continue
    if(identity(b)===slot&&b.above(4).typeId==='ldsy:bus'+head+'_4')
     prop(b.above(4),blockId(slot,4),direction(b))
    world.setDynamicProperty(k,undefined)
   }catch{}
   continue
  }
  const s=JSON.stringify(row),id=slots.get(lookupKey(row))
  if(id===undefined){
   if(!queued.has(s)){console.warn('LDSIGN_BUS '+encodeURIComponent(s));queued.add(s)}
   continue
  }
  try{
   const b=world.getDimension(dim).getBlock(loc)
   if(b&&key(b)===k&&complete(b))apply(b,id,dir)
  }catch{}
 }
},80)

const active=new Set()
async function edit(p,b){
 const pending=world.getDynamicProperty(key(b))
 const old=pending?JSON.parse(pending).row:bus.slots[identity(b)]
 const form=new CustomForm(p,'编辑公交站牌')
 const city=new ObservableBoolean(old[2]==='intercity',{clientWritable:true})
 const input=new ObservableString(old[0]||nearest(b),{clientWritable:true})
 const dir=new ObservableNumber(pending?JSON.parse(pending).dir:direction(b),{clientWritable:true})
 const info=new ObservableString('')
 let chosen=[],page=0,rows=[],station=input.getData()
 for(const [key,i] of old[1]){
  const found=stations.get(norm(station))?.filter(r=>r.k===key)
  if(found?.length){
   const match=found.find(r=>r.i===i)||found[0]
   chosen.push([key,match.i,match.i===0])
  }
 }
 const buttons=[]
 form.textField('雨城通站名',input)
 form.dropdown('正面朝向',dir,['北','西','南','东'].map((label,value)=>({label,value})))
 form.toggle('城际巴士站',city)
 city.subscribe(()=>{
  if(city.getData()&&chosen.length>2){
   city.setData(false)
   info.setData('请先将线路减至两条，再切换为城际巴士站。')
   return
  }
  draw()
 })
 form.label(info)
 function draw(){
  const query=input.getData().trim()
  const list=stations.get(norm(query))
  rows=list||[...stations.keys()].filter(s=>query&&s.includes(query)).map(s=>({name:stations.get(s)[0].name}))
  page=Math.min(page,Math.max(0,Math.ceil(rows.length/6)-1))
  info.setData((list?'已选 '+chosen.length+(city.getData()?'/2':'/6'):'请输入站名或选择匹配站点')+'　'+(page+1)+'/'+Math.max(1,Math.ceil(rows.length/6)))
  buttons.forEach(({label,visible,imageSrc},j)=>{
   const r=rows[page*6+j]
   visible.setData(!!r)
   if(!r)return
   const item=chosen.find(a=>a[0]===r.k&&a[1]===r.i)
   label.setData(r.k?r.label:r.name)
   imageSrc.setData('textures/ui/ldbus_'+(item?'on':'off')+'.png')
  })
 }
 for(let j=0;j<6;j++){
  const label=new ObservableString(''),visible=new ObservableBoolean(false)
  const imageSrc=new ObservableString('textures/ui/ldbus_off.png')
  const imageDetails={imageSrc,imagePackId:'cbb6be12-6b37-4448-9522-662cd94aa301'}
  buttons.push({label,visible,imageSrc})
  form.button(label,()=>{
   const r=rows[page*6+j]
   if(!r)return
   if(!r.k){input.setData(r.name);return}
   const a=chosen.find(x=>x[0]===r.k)
   if(a&&a[1]===r.i)chosen.splice(chosen.indexOf(a),1)
   else if(a){a[1]=r.i;a[2]=r.i===0}
   else if(chosen.length<(city.getData()?2:6))chosen.push([r.k,r.i,r.i===0])
   else{info.setData(city.getData()?'城际巴士站最多两条线路。':'每杆最多六条，请先取消一条。');return}
   draw()
  },{visible,imageDetails})
 }
 input.subscribe(()=>{
  if(norm(station)!==norm(input.getData()))chosen=[]
  station=input.getData()
  page=0;draw()
 })
 form.multiButtonRow([{label:'上一页',onClick:()=>{page=Math.max(0,page-1);draw()}},
  {label:'清空',onClick:()=>{chosen=[];draw()}},{label:'下一页',onClick:()=>{page++;draw()}}])
 form.button('保存站牌',()=>{
  if(!p.hasTag('ldsign.edit')||!complete(b)||p.dimension.id!==b.dimension.id)return
  const first=chosen[0]
  if(!first||(city.getData()&&chosen.length>2)||!chosen.every(([k,i])=>bus.routes[k]?.[1].some(s=>norm(s)===norm(station)))){
   info.setData('请清除已调整的线路，重新选择本站线路。');return
  }
  const name=bus.routes[first[0]][1][first[1]]
  const row=city.getData()?[name,chosen,"intercity"]:[name,chosen],s=JSON.stringify(row),id=slots.get(lookupKey(row))
  if(id!==undefined){
   if(!apply(b,id,dir.getData()))return
   p.sendMessage('站牌已更新。')
  }
  else{
   world.setDynamicProperty(key(b),JSON.stringify({dim:b.dimension.id,loc:b.location,row,dir:dir.getData()}))
   console.warn('LDSIGN_BUS '+encodeURIComponent(s))
   queued.add(s)
   p.sendMessage('已保存，下次开服前生成站牌。')
  }
  form.close()
 })
 draw()
 await form.show()
}
world.beforeEvents.playerInteractWithBlock.subscribe(e=>{
 const p=e.player,m=parts(e.block.typeId)
 if(!m||!p.hasTag('ldsign.edit'))return
 e.cancel=true
 const id=p.id
 if(active.has(id)||e.isFirstEvent===false)return
 const b=+m[2]?e.block.below(+m[2]):e.block
 active.add(id)
 system.run(async()=>{
  try{if(complete(b))await edit(p,b)}
  catch(err){console.warn(String(err))}
  finally{active.delete(id)}
 })
})
