import {DebugText,debugDrawer} from '@minecraft/debug-utilities'
import {world,system,BlockPermutation} from '@minecraft/server'
import {CustomForm,ObservableString,ObservableNumber,ObservableBoolean} from '@minecraft/server-ui'
import {fascia} from './fascia_index.js'

const dirs=[[0,-1],[-1,0],[0,1],[1,0]]
const banks=[new Set(),new Set()],parts=new Map()
for(const [key,ids] of fascia.parts){
 if(key[1])banks[key[0]].add(key[1])
 parts.set(JSON.stringify(key),ids)
}
const defaults=['临东客运集团有限公司','237路车队']
const waiting=new Set(),active=new Set(),reported=new Set()
const key=a=>'ldsy:fas_'+[a.dimension.id,a.x,a.y,a.z].join('_')
const request=k=>'ldsy:fas_wait_'+k.slice(9)
const read=k=>world.getDynamicProperty(k)
const id=n=>'ldsy:fascia'+Math.floor(n/16)
const isTile=b=>b?.typeId?.startsWith('ldsy:fascia')
const valid=r=>Array.isArray(r)&&(r.length===2||(r.length===5&&r.slice(2).every(Number.isInteger)&&
 ((r[2]>=7&&r[2]<=12&&r[3]>=0&&r[3]<=r[2]-2)||(r[2]>=1&&r[2]<=5&&r[3]===0))&&[0,1].includes(r[4])))&&
 r.slice(0,2).every((v,i)=>typeof v==='string'&&[...v].length<=(i?12:24)&&!/[§\u0000-\u001f]/.test(v))
export function layout(row){
 const [a,b,w=7,split=4,reverse=0]=row,usable=w-1
 if(w<=5)return [reverse,1-reverse].map(i=>[i,row[i],w,0,w])
 const units=s=>[...s].reduce((n,c)=>n+(c.codePointAt(0)<128?1:2),0)
 const u=units(a),v=units(b)
 const company=split||(u&&v?Math.max(1,Math.min(usable-1,Math.floor((2*usable*u+u+v)/(2*(u+v))))):u||!v?usable:0)
 let start=1
 const result=[]
 for(const i of [reverse,1-reverse]){
  const n=i?usable-company:company
  if(n)result.push([i,row[i],w,start,n])
  start+=n
 }
 return result
}
const centered=new Map(fascia.centered.map(([k,ids])=>[JSON.stringify(k),ids]))
export function slots(row){return centered.get(JSON.stringify(layout(row)))}
const oldCaptions=new Map(fascia.wideCaptions.map(([k,ids])=>[JSON.stringify(k),ids]))
const height=w=>w<=5?1:2
function installed(record){
 if(record.centered===2)return slots(record.row)
 return record.centered?oldCaptions.get(JSON.stringify(layout(record.row))):legacySlots(record.row)
}
function legacySlots(row){
 const w=row[2]??7,left=Math.floor((w-7)/2)
 if(w>7&&!fascia.extend)return
 const ids=[...Array(left).fill(fascia.extend?.[0]),...fascia.fixed.slice(0,7),
  ...Array(w-7-left).fill(fascia.extend?.[0]),left?fascia.extend[1]:fascia.fixed[7]]
 for(const key of layout(row)){
  const a=parts.get(JSON.stringify(key))
  if(!a)return
  ids.push(...a)
 }
 return ids
}
function cell(a,d,x,y){
 const [nx,nz]=dirs[d]
 return a.dimension.getBlock({x:a.x+nz*x,y:a.y+y,z:a.z-nx*x})
}
export function anchor(wall,d){
 const [x,z]=dirs[d]
 return wall.dimension.getBlock({x:wall.x+x,y:wall.y,z:wall.z+z})
}
function identify(b){
 const d=b.permutation.getState('ldsy:dir')
 for(let y=0;y<2;y++)for(let x=0;x<12;x++){
  const a=cell(b,d,-x,-y)
  if(!a)continue
  const raw=read(key(a))
  if(!raw)continue
  const old=JSON.parse(raw),w=old.row[2]??7
  if(old.d===d&&x<w&&y<height(w)&&matches(b,installed(old)[x+(height(w)-1-y)*w],d))return a
 }
}
function matches(b,n,d){
 return b.typeId===id(n)&&b.permutation.getState('ldsy:dir')===d&&(b.permutation.getState('ldsy:slot')??0)===n%16
}
function resolve(n,d){
 const states={'ldsy:dir':d}
 if(n%16||n+1<fascia.tiles.length)states['ldsy:slot']=n%16
 return BlockPermutation.resolve(id(n),states)
}
function report(row){
 const s=JSON.stringify(row)
 if(!reported.has(s)){console.warn('LDSIGN_FASCIA '+encodeURIComponent(s));reported.add(s)}
}

// A single pending job per board. Only interrupted chunk-boundary jobs need durable retries.
const powerDirty='ldsy:fas_dirty_',powerJobs=new Map()
function forgetFasciaPower(k){
 powerJobs.delete(k)
 if(read(powerDirty+k)!==undefined)world.setDynamicProperty(powerDirty+k,undefined)
}
function resumeFasciaPower(marker){
 const {id,x,y,z}=JSON.parse(read(marker))
 queueFasciaPower({dimension:world.getDimension(id),x,y,z})
}
function queueFasciaPower(a,source,level){
 const k=key(a)
 const existing=powerJobs.get(k)
 const {dimension,x,y,z}=a,job=existing??{dimension,x,y,z,levels:new Map()}
 // Coalesce by tile, not by board. Last native update wins for that tile.
 if(source)job.levels.set(key(source),level)
 if(existing)return
 powerJobs.set(k,job)
 const run=()=>{
  if(powerJobs.get(k)!==job)return
  const raw=read(k)
  try{
   if(!raw||syncFasciaPower(job,JSON.parse(raw))){forgetFasciaPower(k);return}
  }catch(e){console.warn('[LDSign] fascia power retry '+k+' '+e)}
  job.levels.clear()
  if(read(powerDirty+k)===undefined)
   world.setDynamicProperty(powerDirty+k,JSON.stringify({id:dimension.id,x,y,z}))
  system.runTimeout(run,100)
 }
 system.run(run)
}
function syncFasciaPower(a,record){
 const {row,d}=record,w=row[2]??7,ids=installed(record),blocks=[]
 if(!ids)return true
 const [nx,nz]=dirs[d]
 if(!a.dimension.isChunkLoaded({x:a.x,y:a.y,z:a.z})||
    !a.dimension.isChunkLoaded({x:a.x+nz*(w-1),y:a.y,z:a.z-nx*(w-1)}))return false
 let lit=false
 for(let y=0;y<height(w);y++)for(let x=0;x<w;x++){
  const b=cell(a,d,x,y)
  if(!b)return false
  if(!matches(b,ids[x+(height(w)-1-y)*w],d))return true
  blocks.push(b)
  if(!lit&&(a.levels.get(key(b))??b.getRedstonePower()??0)>0)lit=true
 }
 const changed=[]
 try{
  for(const b of blocks){
   const p=b.permutation
   if(p.getState('ldsy:lit')===lit)continue
   b.setPermutation(p.withState('ldsy:lit',lit))
   changed.push([b,p])
  }
 }catch(err){
  for(const [b,p] of changed)b.setPermutation(p)
  throw err
 }
 if(changed.length)console.warn('[LDSign] fascia '+key(a)+' '+(lit?'on':'off')+' '+changed.length+'/'+blocks.length)
 return true
}
// The engine re-emits initial levels after setPermutation. Coalesce only jobs
// still pending this tick. The job samples every input afresh before writing.
let lastFasciaPower
function fasciaRedstone({block:b,powerLevel,previousPowerLevel}){
 const p=b.permutation
 if(powerLevel===0&&previousPowerLevel===0&&!p.getState('ldsy:lit'))return
 const d=p.getState('ldsy:dir'),[nx,nz]=dirs[d],tick=system.currentTick
 const last=lastFasciaPower
 if(last?.tick===tick&&last.d===d&&last.a.dimension.id===b.dimension.id&&powerJobs.has(last.k)){
  const dx=b.x-last.a.x,dy=b.y-last.a.y,dz=b.z-last.a.z,u=dx*nz-dz*nx
  if(dy>=0&&dy<height(last.w)&&dx*nx+dz*nz===0&&u>=0&&u<last.w){
   queueFasciaPower(last.a,b,powerLevel)
   return
  }
 }
 // Probe anchor records, not unloaded blocks. No world-wide board index.
 for(let y=0;y<2;y++)for(let x=0;x<12;x++){
  const a={dimension:b.dimension,x:b.x-nz*x,y:b.y-y,z:b.z+nx*x}
  const raw=read(key(a))
  if(!raw)continue
  const old=JSON.parse(raw),w=old.row[2]??7
  if(old.d!==d||x>=w||y>=height(w))continue
  const ids=installed(old)
  if(ids&&matches(b,ids[x+(height(w)-1-y)*w],d)){
   queueFasciaPower(a,b,powerLevel)
   lastFasciaPower={tick,d,a,w,k:key(a)}
   return
  }
 }
}
system.beforeEvents.startup.subscribe(({blockComponentRegistry})=>{
 blockComponentRegistry.registerCustomComponent('ldsy:fascia_power',{onRedstoneUpdate:fasciaRedstone})
})

// Resize immediately even when a custom caption still needs baking.
export function saveFascia(a,d,row,expected=undefined,expectedWait=undefined){
 const k=key(a),w=request(k),before=read(k),saved=read(w)
 if(before!==expected||saved!==expectedWait)throw Error('门头已变更，请重新打开。')
 if(row!==null&&!valid(row))throw Error('请检查名称长度和分配格数，去掉格式符或换行。')
 const old=before&&JSON.parse(before),prior=old&&installed(old)
 if(old&&(!prior||old.d!==d)||!old&&!row)throw Error('门头索引不匹配。')
 const pending=row&&!slots(row)
 const width=row?.[2]??7
 const restore=saved?(JSON.parse(saved).restore??old?.row):old?.row
 const preview=old&&(old.row[2]??7)===width?old.row:['','',width,0,0]
 const current=pending?preview:row
 const next=current&&slots(current),plan=[]
 const was=prior?(old.row[2]??7):0,now=next?(current[2]??7):0,wanted=row?(row[2]??7):0
 for(let y=0;y<2;y++)for(let x=0;x<Math.max(was,now,wanted);x++){
  if(!(x<was&&y<height(was))&&!(x<now&&y<height(now)))continue
  const b=cell(a,d,x,y)
  if(!b)throw Error('请先加载整个门头所在区块。')
  const prev=x<was&&y<height(was)?prior[x+(height(was)-1-y)*was]:undefined,target=x<now&&y<height(now)?next[x+(height(now)-1-y)*now]:undefined
  if(prev!==undefined?!matches(b,prev,d):!b.isAir)
   throw Error(prev!==undefined?'门头不完整，已保留原方块。':'请从左下角向右、向上预留 '+wanted+' × '+height(wanted)+' 格空气。')
  if(prev!==target)plan.push([b,target!==undefined?resolve(target,d):BlockPermutation.resolve('minecraft:air'),b.permutation])
 }
 let done=0
 try{
  for(const [b,p] of plan){b.setPermutation(p);done++}
  world.setDynamicProperty(k,current?JSON.stringify({row:current,d,centered:2}):undefined)
  world.setDynamicProperty(w,pending?JSON.stringify({fascia:row,dimension:a.dimension.id,at:a.location,d,restore:restore??defaults}):undefined)
 }catch(err){
  for(const [b,,perm] of plan.slice(0,done))b.setPermutation(perm)
  world.setDynamicProperty(k,before)
  world.setDynamicProperty(w,saved)
  throw err
 }
 if(pending)report(row)
 waiting.delete(w)
 if(current)queueFasciaPower(a)
 else forgetFasciaPower(k)
 return {pending:!!pending,changed:done}
}
world.afterEvents.worldLoad.subscribe(()=>{
 for(const k of world.getDynamicPropertyIds())if(k.startsWith('ldsy:fas_wait_'))waiting.add(k)
 else if(k.startsWith(powerDirty))resumeFasciaPower(k)
 else if(k.startsWith('ldsy:fas_')){
  const match=/^ldsy:fas_(.+)_(-?\d+)_(-?\d+)_(-?\d+)$/.exec(k)
  if(!match)continue
  const record=JSON.parse(read(k))
  if(record.centered!==2&&slots(record.row)&&!read(request(k)))waiting.add(k)
 }
 if(waiting.size)system.runTimeout(pump,30)
})
export function retryFascia(){
 let left=Math.min(8,waiting.size)
 while(left--){
  const w=waiting.values().next().value
  waiting.delete(w)
  const raw=read(w)
  if(!raw)continue
  try{
   // Migrate existing boards only after checking every old tile.
   if(!w.startsWith('ldsy:fas_wait_')){
    const old=JSON.parse(raw)
    if(old.centered===2||read(request(w)))continue
    const [,dim,x,y,z]=/^ldsy:fas_(.+)_(-?\d+)_(-?\d+)_(-?\d+)$/.exec(w)
    const a=world.getDimension(dim).getBlock({x:+x,y:+y,z:+z})
    if(!a){waiting.add(w);continue}
    saveFascia(a,old.d,old.row,raw)
    continue
   }
   const {fascia:row,dimension,at,d}=JSON.parse(raw)
   if(!valid(row))continue
   if(!slots(row)){report(row);continue}
   const a=world.getDimension(dimension).getBlock(at)
   if(!a){waiting.add(w);continue}
   const old=read(key(a))
   if(!old||request(key(a))!==w)continue
   saveFascia(a,d,row,old,raw)
  }catch{waiting.add(w)}
 }
}
function pump(){
 retryFascia()
 if(waiting.size)system.runTimeout(pump,100)
}

const previews=new Map()
function clearPreview(k){
 const text=previews.get(k)
 if(!text)return
 previews.delete(k)
 try{debugDrawer.removeShape(text)}catch{try{text.setText('')}catch{}}
}
function preview(p,a,d,row){
 const k=key(a)
 clearPreview(k)
 if(!row)return
 const [company,team,w=7,,flip]=row
 const label=(flip?[team,company]:[company,team]).filter(Boolean).join('\n')
 if(!label)return
 const [nx,nz]=dirs[d],offset=(w-1)/2
 try{
  const text=new DebugText({dimension:a.dimension,x:a.x+.5+nz*offset,y:a.y+height(w)+.45,z:a.z+.5-nx*offset},label)
  text.scale=.5
  text.defaultVisibleToAll=false
  text.visibleTo=[p]
  debugDrawer.addShape(text,a.dimension)
  previews.set(k,text)
  system.runTimeout(()=>{if(previews.get(k)===text)clearPreview(k)},300)
 }catch{clearPreview(k)}
}
async function edit(p,b,d,existing){
 const wallType=b.typeId
 const a=existing?identify(b):anchor(b,d)
 if(!a)throw Error('找不到门头左下角，请确认区块已加载。')
 const k=key(a),old=read(k),pending=read(request(k))
 if(!!old!==existing)throw Error('此处已有门头，请直接点击牌面。')
 const record=old&&JSON.parse(old)
 if(record)d=record.d
 const row=pending?JSON.parse(pending).fascia:record?.row??defaults
 const form=new CustomForm(p,existing?'编辑临东公交门头':'放置临东公交门头')
 const fields=row.slice(0,2).map(v=>new ObservableString(v,{clientWritable:true})),info=new ObservableString('')
 const widths=[7,8,9,10,11,12,1,2,3,4,5]
 const width=new ObservableNumber(widths.indexOf(row[2]??7),{clientWritable:true})
 const split=new ObservableNumber(row[3]??(existing?4:0),{clientWritable:true})
 const flip=new ObservableBoolean(!!row[4],{clientWritable:true})
 if(!existing)form.label('从左下角向右铺设。')
 form.dropdown('门头尺寸（宽 × 高）',width,widths.map((w,value)=>({label:w+' × '+height(w)+' 格',value})))

 form.textField('公司名称（最多 24 字）',fields[0])
 form.textField('车队名称（最多 12 字）',fields[1])
 const cycle=i=>{
  const names=[...banks[i].keys()]
  fields[i].setData(names[(names.indexOf(fields[i].getData())+1)%names.length])
 }
 if(banks.some(bank=>bank.size>1))form.multiButtonRow([
  {label:'切换公司',onClick:()=>cycle(0)},
  {label:'切换车队',onClick:()=>cycle(1)}])
 const showSplit=new ObservableBoolean(width.getData()<6)
 form.dropdown('公司宽度（余下给车队）',split,Array.from({length:11},(_,value)=>({label:value?value+' 格':'自动分配',value})),{visible:showSplit})
 form.toggle('车队在左',flip)
 const values=()=>[...fields.map(f=>f.getData().trim()),widths[width.getData()],width.getData()>=6?0:split.getData(),Number(flip.getData())]
 const refresh=()=>{
  const v=values()
  if(v[2]<=5){info.setData('小门头自动排版 ｜ '+(slots(v)?'立即生效':'文字开服生成'));return}
  if(v[3]>v[2]-2){info.setData('公司最多占 '+(v[2]-2)+' 格，请调小或选自动。');return}
  const detail=layout(v).map(([i,,,,n])=>(i?'车队':'公司')+n+'格').join(' · ')
  info.setData(detail+' ｜ '+(slots(v)?'立即生效':'文字开服生成'))
 }
 width.subscribe(()=>{
  showSplit.setData(width.getData()<6)
  if(split.getData()>widths[width.getData()]-2)split.setData(0)
  refresh()
 })
 for(const field of [...fields,split,flip])field.subscribe(refresh)
 refresh()
 form.label(info)

 function commit(value){
  if(!p.isValid)return
  const problem=fasciaIssue(p,b,wallType)
  if(problem){info.setData(problem);p.sendMessage(problem);return}
  try{
   const result=saveFascia(a,d,value,old,pending)
   preview(p,a,d,value)
   p.sendMessage(!value?'门头已拆除。':result.pending?'框架已保存，开服后自动更新文字。':'门头已更新。')
   form.close()
  }catch(e){info.setData(String(e))}
 }
 form.button('保存门头',()=>commit(values()))
 if(pending)form.button('取消待生成的修改',()=>commit(JSON.parse(pending).restore??record.row))
 if(old){
  let confirm=false
  form.button('拆除整牌',()=>{
   if(confirm)commit(null)
   else{confirm=true;info.setData('再点一次拆除，待生成内容也会取消。')}
  })
 }
 await form.show()
}
world.beforeEvents.playerBreakBlock.subscribe(e=>{
 if(isTile(e.block))e.cancel=true
})
const fasciaTool='ldsy:bus_fascia'
const fasciaDenied='放置或编辑公交门头需要 ldsign.edit 权限，请联系管理员。'
function fasciaIssue(p,b,type){
 if(!p.hasTag('ldsign.edit'))return fasciaDenied
 if(!b.isValid||p.dimension.id!==b.dimension.id||b.isAir||b.typeId!==type)
  return '墙面已变化，请重新点选。'
 if(Math.hypot(p.location.x-b.x,p.location.y-b.y,p.location.z-b.z)>10)
  return '请靠近门头后重试。'
}
const corners=new Map()
function placeBetween(p,b,d){
 const first=corners.get(p.id)
 if(!first||first.dim!==b.dimension.id||system.currentTick-first.tick>1200){
  corners.set(p.id,{dim:b.dimension.id,loc:b.location,d,type:b.typeId,tick:system.currentTick})
  p.sendMessage('已选 A 点，请点同墙面的 B 点。同格再点放置 1×1，潜行点墙手动设置。')
  return
 }
 const [nx,nz]=dirs[d],dx=b.x-first.loc.x,dz=b.z-first.loc.z
 const span=dx*nz-dz*nx,w=Math.abs(span)+1,h=Math.abs(b.y-first.loc.y)+1
 corners.delete(p.id)
 if(first.d!==d||dx*nx+dz*nz!==0)throw Error('两点需在同一墙面，请重新选 A 点。')
 if(!((h===1&&w<=5)||(h===2&&w>=7&&w<=12)))throw Error('请选择宽 1～5 格、高 1 格，或宽 7～12 格、高 2 格。请重选 A 点。')
 if(b.dimension.getBlock(first.loc)?.typeId!==first.type)throw Error('A 点已变化，请重新选择。')
 const start=span<0?b:first.loc
 const a=b.dimension.getBlock({x:start.x+nx,y:Math.min(b.y,first.loc.y),z:start.z+nz})
 if(!a)throw Error('请先加载门头所在区块。')
 const result=saveFascia(a,d,[...defaults,w,0,0])
 p.sendMessage('已放置 '+w+' × '+h+' 格门头。'+(result.pending?'开服后更新文字。':'点击牌面可编辑。'))
}
world.beforeEvents.playerInteractWithBlock.subscribe(e=>{
 const p=e.player,b=e.block,held=e.itemStack?.typeId,existing=isTile(b)
 const tool=held===fasciaTool,paper=held==='minecraft:paper'&&p.isSneaking
 if(!existing&&!tool&&!paper)return
 // Other LDSign blocks own their own editors even if event callbacks run in reverse.
 if(e.cancel||!existing&&b.typeId.startsWith('ldsy:'))return
 const d=['North','West','South','East'].indexOf(e.blockFace)
 e.cancel=true
 if(e.isFirstEvent===false||active.has(p.id))return
 const pid=p.id,type=b.typeId,permitted=p.hasTag('ldsign.edit')
 active.add(pid)
 system.run(async()=>{
  try{
   if(!p.isValid)return
   const issue=permitted?fasciaIssue(p,b,type):fasciaDenied
   if(issue){p.sendMessage(issue);return}
   if(!existing&&d<0){p.sendMessage('请点击墙的侧面。');return}
   if(tool&&!existing&&!p.isSneaking)return placeBetween(p,b,d)
   corners.delete(pid)
   await edit(p,b,d,existing)
  }catch(err){if(p.isValid)p.sendMessage(String(err))}
  finally{active.delete(pid)}
 })
})
