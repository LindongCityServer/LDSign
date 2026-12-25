import {world,system,BlockPermutation} from "@minecraft/server"
import {CustomForm,ObservableString,ObservableBoolean} from "@minecraft/server-ui"
import {roads} from "./index.js"
import {compose} from './compose.js'
const custom=b=>b.typeId.startsWith('ldsy:custom_')
function labels(b){
 return b.dimension.getEntities({type:'ldsy:label',location:b.center(),maxDistance:0.35})
}
function writeName(b,name,axis,slots){
 const old=custom(b)?labels(b):[]
 const label=b.dimension.spawnEntity('ldsy:label',b.center())
 try{
  label.setRotation({x:0,y:0})
  label.setDynamicProperty('ldsy:name',name)
  label.setProperty('ldsy:length',slots.length)
  label.setProperty('ldsy:axis',Number(axis==='n'))
  slots.forEach((id,i)=>label.setProperty('ldsy:g'+i,id))
  b.setPermutation(BlockPermutation.resolve('ldsy:custom_'+axis))
 }catch(e){label.remove();throw e}
 old.forEach(e=>e.remove())
}
world.afterEvents.playerBreakBlock.subscribe(({block,brokenBlockPermutation})=>{
 if(brokenBlockPermutation.type.id.startsWith('ldsy:custom_'))labels(block).forEach(e=>e.remove())
})
world.afterEvents.entityLoad.subscribe(({entity})=>{
 if(entity.typeId!=='ldsy:label')return
 system.run(()=>{
  if(!entity.isValid)return
  const b=entity.dimension.getBlock(entity.location)
  if(b&&!custom(b))entity.remove()
 })
})

const active=new Set(), letters=['临滨','东江','路街']
const normal=s=>s.toUpperCase().replace(/\s/g,'')
const names=roads.map(([n,py])=>normal(n+' '+py))
const head=b=>b&&/^ldsy:(nanshuncheng|qingniannan|live|live_ns|custom_[en]|road\d+)$/.test(b.typeId)
function current(b){
 if(custom(b))return [labels(b)[0]?.getDynamicProperty('ldsy:name')??'待修复','',b.typeId.slice(-1)]
 if(b.typeId.startsWith('ldsy:road'))return roads[Number(b.typeId.slice(9))*8+b.permutation.getState('ldsy:slot')]
 if(b.typeId.startsWith('ldsy:live'))return [letters.map((v,i)=>v[b.permutation.getState('ldsy:g'+i)]).join(''),'',b.typeId.endsWith('_ns')?'n':'e']
 return b.typeId==='ldsy:qingniannan'?['青年南大街','','n']:['南顺城路','','e']
}
const valid=(p,b)=>p.isValid&&p.hasTag('ldsign.edit')&&b.isValid&&head(b)&&p.dimension.id===b.dimension.id&&Math.hypot(p.location.x-b.x,p.location.y-b.y,p.location.z-b.z)<8&&b.below()?.typeId==='ldsy:pole'&&b.below(2)?.typeId==='ldsy:pole'
function select(b,i){
 if(!Number.isInteger(i)||!roads[i])throw Error('unknown road')
 const old=custom(b)?labels(b):[]
 b.setPermutation(BlockPermutation.resolve('ldsy:road'+Math.floor(i/8),{'ldsy:slot':i%8}))
 old.forEach(e=>e.remove())
}
async function show(p,b){
 if(!valid(p,b))return
 const original=b.permutation,old=current(b)
 const f=new CustomForm(p,'临东路牌'),input=new ObservableString('',{clientWritable:true}),status=new ObservableString('')
 let page=0,closed=false
 const slots=Array.from({length:3},()=>({label:new ObservableString(''),visible:new ObservableBoolean(false),id:-1}))
 const canPrev=new ObservableBoolean(false),canNext=new ObservableBoolean(false),ink=new ObservableBoolean(false),preview=new ObservableString("")
 function apply(i){
  if(closed)return
  const s=input.getData().trim()
  if(!valid(p,b)||(custom(b)&&current(b)[0]!==old[0])||!b.permutation.matches(original.type.id,original.getAllStates())){status.setData('路牌或权限已变动，请重新打开');return}
  if(i===-2){
   const result=compose(s)
   if(result.error)return
   writeName(b,s,old[2],result.slots)
  }else if(i>=0)select(b,i)
  else return
  closed=true;f.close()
 }
 function redraw(){
  if(closed)return
  const q=normal(input.getData().slice(0,64)),hits=[]
  names.forEach((n,i)=>{if(n.includes(q))hits.push(i)})
  const pages=Math.max(1,Math.ceil(hits.length/3));page=Math.max(0,Math.min(page,pages-1))
  status.setData(hits.length?'共 '+hits.length+' 个牌面　'+(page+1)+' / '+pages:'未找到对应牌面')
  slots.forEach((v,k)=>{
   const i=hits[3*page+k];v.id=i??-1
   v.visible.setData(i!==undefined)
   if(i!==undefined)v.label.setData(roads[i][0]+(roads[i][2]==='e'?'　东西 · 蓝':'　南北 · 绿'))
  })
  canPrev.setData(page>0);canNext.setData(page+1<pages)
  const name=input.getData().trim(),result=compose(name)
  ink.setData(!!result.slots)
  if(result.slots)preview.setData('自定义 · '+(old[2]==='n'?'南北':'东西')+' · '+result.py)
  else if(!hits.length)status.setData(result.error)

 }
 f.label('当前　'+old[0]);f.textField('搜索路名或拼音，输入 2 至 6 字可自定义（可含数字）',input)
 f.label(status)
 for(const v of slots){f.spacer({visible:v.visible});f.button(v.label,()=>apply(v.id),{visible:v.visible})}
 f.button(preview,()=>apply(-2),{visible:ink})
 f.multiButtonRow([{label:'上页',onClick:()=>{page--;redraw()},options:{visible:canPrev}},{label:'取消',onClick:()=>{closed=true;f.close()}},{label:'下页',onClick:()=>{page++;redraw()},options:{visible:canNext}}])
 input.subscribe(()=>{page=0;redraw()});redraw()
 try{await f.show()}finally{closed=true}
}
world.beforeEvents.playerInteractWithBlock.subscribe(e=>{
 const p=e.player,block=e.block
 if(!p.hasTag('ldsign.edit')||!(head(block)||block.typeId==='ldsy:pole'))return
 e.cancel=true
 if(e.isFirstEvent===false||active.has(p.id))return
 const id=p.id,dim=block.dimension,loc=block.location
 active.add(id)
 system.run(async()=>{
  try{
   let b=dim.getBlock(loc)
   for(let i=0;i<2&&b?.typeId==='ldsy:pole';i++)b=b.above()
   if(head(b))await show(p,b)
  }catch(err){console.warn(String(err))}finally{active.delete(id)}
 })
})


