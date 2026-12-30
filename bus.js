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
for(const [k,[,seq]] of Object.entries(bus.routes)){
 seq.forEach((name,i)=>{
  const n=norm(name)
  if(!stations.has(n))stations.set(n,[])
  stations.get(n).push({name,k,i})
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
 try{
  blocks.forEach((x,i)=>prop(x,blockId(id,i),dir,panel(id,i)))
  world.setDynamicProperty(key(b),undefined)
  forget(key(b))
 }catch(e){blocks.forEach((x,i)=>x.setPermutation(old[i]));throw e}
 return true
}
world.afterEvents.playerPlaceBlock.subscribe(({block:b,player:p})=>{
 if(b.typeId!=='ldsy:bus0_0')return
 try{
  const above=[1,2,3,4].map(i=>b.above(i))
  if(!above.every(x=>x?.isAir))throw Error('space')
  const dir=(Math.round(p.getRotation().y/90)+4)%4
  const address=key(b)
  if(world.getDynamicProperty(address)!==undefined)world.setDynamicProperty(address,undefined)
  forget(address)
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
 const address=key(b)
 for(const session of active.values())if(session.address===address)session.invalid=true
 world.setDynamicProperty(address,undefined)
 forget(address)
 const slot=identity(b,+m[2],old)
 if(!bus.slots[slot])return
 for(let i=0;i<5;i++){
  const x=i?b.above(i):b
  if(x.typeId===blockId(slot,i))x.setType('minecraft:air')
 }
})
// The existing per-pole properties are the journal. Retain only addresses in
// memory, grouped by chunk. Never enumerate the world's other keys on a retry.
const chunks=new Map(),unwritten=new Map(),reported=new Set()
const budget=12
let timer,starting=false,ignored
function chunkOf(k){
 const m=/^ldsy:bus_pending_(.+)_(-?\d+)_(-?\d+)_(-?\d+)$/.exec(k)
 return m&&m[1]+','+Math.floor(+m[2]/16)+','+Math.floor(+m[4]/16)
}
function remember(k){
 const id=chunkOf(k)
 if(!id)return
 if(!chunks.has(id))chunks.set(id,{keys:new Set(),due:0,delay:0})
 chunks.get(id).keys.add(k)
}
function stop(){
 if(timer!==undefined)system.clearRun(timer)
 timer=undefined
}
function forget(k){
 if(starting)ignored.add(k)
 unwritten.delete(k)
 const id=chunkOf(k),group=chunks.get(id)
 if(!group)return
 group.keys.delete(k)
 if(!group.keys.size)chunks.delete(id)
 if(!chunks.size){stop();reported.clear()}
}
function schedule(delay){
 if(!starting&&chunks.size&&timer===undefined)timer=system.runTimeout(drain,delay)
}
// False means the location is not readable yet. Never repair a different
// address, a new base, or a head whose old owner no longer matches.
function restore(k){
 let raw=world.getDynamicProperty(k)
 if(unwritten.has(k)){
  if(raw===undefined){
   raw=unwritten.get(k)
   world.setDynamicProperty(k,raw)
  }
  unwritten.delete(k)
 }
 if(typeof raw!=='string')return true
 let job
 try{job=JSON.parse(raw)}catch{return true}
 if(!job?.loc||prefix+[job.dim,job.loc.x,job.loc.y,job.loc.z].join('_')!==k)return true
 const {dim,loc,row,dir,slot,head}=job
 let id
 if(slot===undefined){
  if(!Array.isArray(row)||!Number.isInteger(dir)||dir<0||dir>3)return true
  try{id=slots.get(lookupKey(row))}catch{return true}
  if(id===undefined){
   // The index is immutable until the next pack load. Keep the journal only.
   const text=JSON.stringify(row)
   if(!reported.has(text)){
    if(reported.size>=128)reported.clear()
    reported.add(text)
    console.warn('LDSIGN_BUS '+encodeURIComponent(text))
   }
   return true
  }
 }
 const b=world.getDimension(dim).getBlock(loc)
 if(!b?.isValid||key(b)!==k)return false
 const layers=[1,2,3,4].map(i=>b.above(i))
 if(layers.some(x=>!x?.isValid))return false
 const installed=identity(b),facing=direction(b)
 const intact=installed!==undefined&&b.typeId===blockId(installed,0)&&
  layers.every(x=>x.permutation.getState('ldsy:dir')===facing)
 if(slot!==undefined){
  const top=layers[3]
  if(intact&&installed===slot&&top.typeId==='ldsy:bus'+head+'_4'&&top.typeId!==blockId(slot,4))
   prop(top,blockId(slot,4),facing)
 }else if(intact&&layers[3].typeId===blockId(installed,4)&&(id!==installed||dir!==facing)&&
          (job.from===undefined||job.from===installed&&job.facing===facing)){
  return apply(b,id,dir)
 }
 // Retire a finished or superseded record only after all five blocks loaded.
 world.setDynamicProperty(k,undefined)
 return true
}
function drain(){
 timer=undefined
 const now=system.currentTick
 let next=160,visits=0
 // Round robin both across chunks and within each chunk. An unavailable
 // chunk consumes one probe, even if thousands of its poles are waiting.
 for(let n=0;n<budget&&chunks.size;n++){
  const [id,group]=chunks.entries().next().value
  chunks.delete(id)
  if(group.due>now){
   next=Math.min(next,group.due-now)
   chunks.set(id,group)
   if(++visits>=chunks.size)break
   continue
  }
  visits=0
  const k=group.keys.values().next().value
  let done=false
  try{done=restore(k)}catch{} // A chunk may unload between reads or writes.
  group.keys.delete(k)
  if(done){
   group.delay=0
   next=1
  }else{
   group.keys.add(k)
   group.delay=Math.min(160,group.delay*2||40)
   group.due=now+group.delay
   next=Math.min(next,group.delay)
  }
  if(group.keys.size)chunks.set(id,group)
 }
 if(visits&&visits<chunks.size)next=Math.min(next,20)
 if(!chunks.size)reported.clear()
 schedule(next)
}
world.afterEvents.worldLoad.subscribe(()=>{
 const saved=world.getDynamicPropertyIds().filter(k=>k.startsWith(prefix))
 let i=0
 starting=true
 ignored=new Set()
 function seed(){
  // Compiler-generated split heads must also survive a restart without players.
  for(let n=0;n<budget;n++){
   if(i<bus.repairs.length){
    const [d,x,y,z,slot,head]=bus.repairs[i++]
    const dim=['minecraft:overworld','minecraft:nether','minecraft:the_end'][d]
    const k=prefix+[dim,x,y,z].join('_')
    if(ignored.has(k))continue
    try{
     if(world.getDynamicProperty(k)===undefined)
      world.setDynamicProperty(k,JSON.stringify({dim,loc:{x,y,z},slot,head}))
    }catch{
     // A failed seed must not strand the rest of the boot queue.
     unwritten.set(k,JSON.stringify({dim,loc:{x,y,z},slot,head}))
    }
    remember(k)
   }else if(saved.length){
    const k=saved.pop()
    if(!ignored.has(k))remember(k)
   }else break
  }
  if(i<bus.repairs.length||saved.length){system.runTimeout(seed,1);return}
  starting=false
  ignored=undefined
  if(chunks.size&&world.getAllPlayers().length)schedule(1)
 }
 seed()
})
world.afterEvents.playerSpawn.subscribe(()=>schedule(1))

// A station search is separate from the selection. Typing or navigating
// back never edits the pole or discards a draft for another station.
const active=new Map()
const stationNames=[...stations.values()].map(list=>list[0].name)
const writable={clientWritable:true}
const pageSize=4
const button=(label,onClick,options={})=>({label,onClick,options})
function editable(p,b){
 if(!p.isValid||!p.hasTag('ldsign.edit'))return '需要站牌编辑权限。请联系管理员。'
 if(!b.isValid||p.dimension.id!==b.dimension.id)return '站牌已离开当前区域。请回到原处重新打开。'
 const {x,y,z}=p.location
 if(Math.hypot(x-b.x-.5,Math.max(b.y-y,0,y-b.y-5),z-b.z-.5)>10)return '离站牌太远。请回到站牌旁再保存。'
 if(!complete(b))return '站牌不完整。请检查底座和上方四格，修复后重新打开。'
}
function itemText([k,i],detail=false){
 const [line,seq]=bus.routes[k]
 const more=seq[i+1]
 const repeated=seq.findIndex(name=>norm(name)===norm(seq[i]))!==i ||
  seq.some((name,j)=>j>i&&norm(name)===norm(seq[i]))
 if(repeated)return line+' · 第'+(i+1)+'站 · '+(more?'下站 '+more:'终点')
 const role=!i?'始发':more?'途经':'终点'
 return line+' · '+(more?'往 '+seq.at(-1):'终点')+(detail&&more?' · '+role:'')
}
async function edit(p,b,session){
 const address=key(b),pending=world.getDynamicProperty(address)
 const installed=identity(b),facing=direction(b)
 // A head-repair job shares this key but has no row or direction.
 const request=pending?JSON.parse(pending):undefined
 const old=request?.row??bus.slots[installed]
 const form=new CustomForm(p,'编辑公交站牌')
 if(!stations.size){
  form.header('暂无公交线路')
  form.label('请联系管理员导入雨城通线路并重新编译站牌，再打开编辑器。')
  form.closeButton()
  return form.show()
 }
 const prefill=old[0]||nearest(b)
 let station=stations.has(norm(prefill))?prefill:''
 let view=station?'lines':'search',page=0,closed=false
 const drafts=new Map()
 let chosen=[],undo
 for(const [k,i] of old[1]){
  const options=stations.get(norm(station))?.filter(r=>r.k===k)
  if(!options?.length)continue
  const match=options.reduce((a,v)=>Math.abs(v.i-i)<Math.abs(a.i-i)?v:a)
  chosen.push([k,match.i,match.i===0])
 }
 const browse=new ObservableBoolean(true),search=new ObservableBoolean(false),lines=new ObservableBoolean(false),layout=new ObservableBoolean(false)
 const input=new ObservableString(prefill,writable)
 const city=new ObservableBoolean(old[2]==='intercity',writable)
 const dir=new ObservableNumber(request?.dir??facing,writable)
 const title=new ObservableString(''),hint=new ObservableString(''),summary=new ObservableString('')
 const back=new ObservableBoolean(false),empty=new ObservableBoolean(true),reset=new ObservableString('清空选择')
 const noReset=new ObservableBoolean(true),paging=new ObservableBoolean(false),noResults=new ObservableBoolean(false)
 const start=new ObservableBoolean(true),end=new ObservableBoolean(true)
 const reorder=new ObservableBoolean(false),position=new ObservableNumber(1,writable),limit=new ObservableNumber(2)
 const top=new ObservableBoolean(true),bottom=new ObservableBoolean(true),current=new ObservableString('')
 const cityLocked=new ObservableBoolean(false),styleHint=new ObservableString('')
 const action=new ObservableString(''),status=new ObservableString('')
 const capacity=()=>city.getData()?2:6
 const candidates=()=>stations.get(norm(station))??[]
 const data=()=>{
  const [k,i]=chosen[0],name=bus.routes[k][1][i]
  const row=city.getData()?[name,chosen,'intercity']:[name,chosen]
  return {row,id:slots.get(lookupKey(row))}
 }
 let matches=[]
 function find(){
  const q=input.getData().trim()
  const exact=stations.get(norm(q))?.[0].name
  matches=q?stationNames.filter(name=>name!==exact&&name.includes(q)):stationNames
  if(exact)matches.unshift(exact)
  page=0
 }
 function select(name){
  if(station)drafts.set(norm(station),{chosen,undo,city:city.getData()})
  station=name
  const draft=drafts.get(norm(name))
  chosen=draft?.chosen??[]
  undo=draft?.undo
  if(draft)city.setData(draft.city)
  view='lines';page=0;draw()
 }
 function pick({k,i}){
  const at=chosen.findIndex(v=>v[0]===k)
  if(at>=0&&chosen[at][1]===i)chosen.splice(at,1)
  else if(at>=0)chosen[at]=[k,i,i===0]
  else if(chosen.length<capacity())chosen.push([k,i,i===0])
  else{return hint.setData((city.getData()?'城际站最多两条':'普通站最多六条')+'。再点已选线路可取消。')}
  undo=undefined;draw()
 }
 function move(delta){
  if(view!=='layout'||closed)return
  const i=position.getData()-1,j=i+delta
  if(!Number.isInteger(i)||!chosen[i]||!chosen[j])return
  chosen.splice(j,0,chosen.splice(i,1)[0])
  position.setData(j+1)
  draw()
 }
 function cursor(){
  const i=position.getData()-1
  if(view!=='layout'||!Number.isInteger(i)||!chosen[i])return
  top.setData(!i);bottom.setData(i===chosen.length-1)
  current.setData(itemText(chosen[i]))
 }
 function draw(note=''){
  if(closed)return
  const searching=view==='search',editing=view==='lines',review=view==='layout'
  const list=searching?matches:candidates()
  const pages=Math.max(1,Math.ceil(list.length/pageSize))
  page=Math.min(Math.max(0,page),pages-1)
  browse.setData(!review);search.setData(searching);lines.setData(editing);layout.setData(review)
  title.setData(searching?'选择公交站':station+' · '+(city.getData()?'城际':'普通')+' '+chosen.length+'/'+capacity())
  back.setData(searching&&!!station)
  const num=pages>1?' · '+(page+1)+'/'+pages:''
  const query=input.getData().trim()
  hint.setData(note||(searching?(list.length?'匹配 '+list.length+' 站'+num:'没有找到「'+[...query].slice(0,20).join('')+'」。试试更短的站名。'):
   editing?'点选方向，再点取消。按选择顺序排版'+num:''))
  noResults.setData(searching&&!list.length)
  paging.setData(!review&&pages>1)
  start.setData(!page);end.setData(page===pages-1)
  for(const [j,entry] of rows.entries()){
   const r=review?undefined:list[page*pageSize+j]
   entry.visible.setData(!!r)
   if(!r)continue
   const selected=editing?chosen.findIndex(a=>a[0]===r.k&&a[1]===r.i):-1
   entry.label.setData(searching?r:(selected<0?'':(selected+1)+' · ')+itemText([r.k,r.i]))
   entry.icon.setData('textures/ui/ldbus_'+(selected<0?'off':'on')+'.png')
  }
  empty.setData(!chosen.length)
  reset.setData(undo?'撤销清空':'清空选择')
  noReset.setData(!chosen.length&&!undo)
  cityLocked.setData(chosen.length>2)
  styleHint.setData(chosen.length>2?'取消线路，减至两条后可切换。':'普通站每面三条，城际站每面一条。')
  if(!review)return
  const perSide=capacity()/2
  summary.setData(chosen.map((v,i)=>(i<perSide?'正':'背')+(i%perSide+1)+'  '+itemText(v,true)).join('\n')+
   (chosen.length<=perSide?'\n背面显示公益标语':''))
  limit.setData(Math.max(2,chosen.length));reorder.setData(chosen.length>1);cursor()
  const immediate=data().id!==undefined
  action.setData(immediate?'应用到站牌':'保存并等待编译')
  status.setData((request?.row?'将替换上次待生成的配置。':'')+
   (immediate?'保存后立即更新整杆。':'下次开服前编译，生成前保留原牌。'))
 }
 form.header(title)
 form.textField('查找站名',input,{visible:search,description:'输入部分站名，再点选下方站点。'})
 form.button('返回当前站',()=>{if(view==='search'&&station){view='lines';page=0;draw()}},{visible:back})
 form.multiButtonRow([
  button('更换站点',()=>{if(view==='lines'){view='search';input.setData('');find();draw()}}),
  button(reset,()=>{
   if(view!=='lines'||closed)return
   if(undo){chosen=undo;undo=undefined}
   else if(chosen.length){undo=chosen;chosen=[]}
   draw()
  },{disabled:noReset})
 ],{visible:lines})
 form.toggle('城际站牌',city,{visible:lines,disabled:cityLocked,description:styleHint})
 form.label(hint,{visible:browse})
 form.button('显示全部站点',()=>{if(view==='search')input.setData('')},{visible:noResults})
 const rows=[]
 for(let j=0;j<pageSize;j++){
  const label=new ObservableString(''),visible=new ObservableBoolean(false)
  const icon=new ObservableString('textures/ui/ldbus_off.png')
  rows.push({label,visible,icon})
  form.button(label,()=>{
   if(closed||view==='layout')return
   const i=page*pageSize+j
   if(view==='search'){if(matches[i])select(matches[i])}
   else if(candidates()[i])pick(candidates()[i])
  },{visible,imageDetails:{imageSrc:icon,imagePackId:'cbb6be12-6b37-4448-9522-662cd94aa301'}})
 }
 form.multiButtonRow([
  button('上一页',()=>{if(page>0){page--;draw()}},{disabled:start}),
  button('下一页',()=>{if(!end.getData()){page++;draw()}},{disabled:end})
 ],{visible:paging})
 form.button('查看排版与朝向',()=>{
  if(view!=='lines'||!chosen.length||closed)return
  position.setData(1);view='layout';draw()
 },{visible:lines,disabled:empty})
 form.label(summary,{visible:layout})
 form.slider('选择要移动的线路卡',position,1,limit,{visible:reorder,step:1,fixedFormatDigits:0,description:current})
 form.multiButtonRow([
  button('上移',()=>move(-1),{disabled:top}),
  button('下移',()=>move(1),{disabled:bottom})
 ],{visible:reorder})
 form.divider({visible:layout})
 form.dropdown('正面朝向',dir,['北','西','南','东'].map((label,value)=>({label,value})),{visible:layout})
 form.button('返回选线',()=>{if(view==='layout'){view='lines';draw()}},{visible:layout})
 form.label(status,{visible:layout})
 form.button(action,()=>{
  // The native X can dismiss the form before show() settles this tick.
  if(closed||view!=='layout'||!chosen.length||!form.isShowing())return
  try{
   const issue=editable(p,b)
   if(issue)return status.setData(issue)
   if(session.invalid||active.get(p.id)!==session||world.getDynamicProperty(address)!==pending||identity(b)!==installed||direction(b)!==facing)
    return status.setData('站牌已变动。请关闭后重新打开，核对最新内容。')
   if(![0,1,2,3].includes(dir.getData()))return status.setData('请选择站牌正面朝向。')
   if(chosen.length>capacity()||!chosen.every(([k,i])=>norm(bus.routes[k][1][i])===norm(station)))
    return status.setData('线路与站点不匹配。请返回选线，重新选择。')
   const {row,id}=data()
   if(id!==undefined){
    if(!apply(b,id,dir.getData()))return status.setData('站牌不完整。请修复后重新打开。')
   }else{
    const s=JSON.stringify(row)
    world.setDynamicProperty(address,JSON.stringify({dim:b.dimension.id,loc:b.location,row,dir:dir.getData(),from:installed,facing}))
    console.warn('LDSIGN_BUS '+encodeURIComponent(s))
    forget(address)
   }
   closed=true
   p.sendMessage(station+(id!==undefined?'站牌已更新。':'站牌已保存，等待下次开服前编译。'))
   form.close()
  }catch(err){
   console.warn('[LDSign bus] '+err)
   if(!closed)status.setData('未能保存。已保留选择，请检查站杆是否完整后再试。')
  }
 },{visible:layout})
 form.closeButton()
 input.subscribe(()=>{if(view==='search'){find();draw()}})
 position.subscribe(cursor)
 city.subscribe(()=>{
  if(view==='search'||closed)return
  if(city.getData()&&chosen.length>2){city.setData(false);hint.setData('请先将线路减至两条。');return}
  draw()
 })
 if(view==='search')find()
 draw(chosen.length<old[1].length?'部分线路已调整，请核对后重新选择。':
  request?.row?'正在编辑待生成的配置。':!old[0]&&station?'已预选附近站点，请核对站名。':'')
 try{await form.show()}finally{closed=true}
}
world.afterEvents.playerLeave.subscribe(({playerId})=>{
 active.delete(playerId)
 if(timer!==undefined&&!world.getAllPlayers().some(p=>p.id!==playerId))stop()
})
world.beforeEvents.playerInteractWithBlock.subscribe(e=>{
 const p=e.player,m=parts(e.block.typeId)
 if(!m)return
 if(!p.hasTag('ldsign.edit')){
  if(e.isFirstEvent!==false)system.run(()=>{if(p.isValid)p.sendMessage('编辑公交站牌需要权限，请联系管理员。')})
  return
 }
 e.cancel=true
 const id=p.id
 if(active.has(id)||e.isFirstEvent===false)return
 const b=+m[2]?e.block.below(+m[2]):e.block
 const session={address:key(b)}
 active.set(id,session)
 system.run(async()=>{
  try{
   if(active.get(id)!==session)return
   const issue=editable(p,b)
   if(issue){if(p.isValid)p.sendMessage(issue);return}
   await edit(p,b,session)
  }catch(err){
   console.warn('[LDSign bus] '+err)
   if(p.isValid)p.sendMessage('无法打开站牌。请靠近完整的站杆再试。')
  }finally{if(active.get(id)===session)active.delete(id)}
 })
})
