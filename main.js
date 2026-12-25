import {world,system,BlockPermutation} from "@minecraft/server"
import {CustomForm,ObservableString,ObservableBoolean,ObservableNumber} from "@minecraft/server-ui"
import {roads} from "./index.js"
import {compose} from './compose.js'
const custom=b=>b.typeId.startsWith('ldsy:custom_')
function labels(b){
 return b.dimension.getEntities({type:'ldsy:label',location:b.center(),maxDistance:0.35})
}
const alphabet=" ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-'&/"
const styles=['e','n','be','bn']
const keyOf=(name,en,a)=>JSON.stringify([name,en,a])
const index=new Map(roads.map((r,i)=>[keyOf(...r),i]))
function queue(name,en,a){
 console.warn('LDSIGN_QUEUE '+encodeURIComponent(keyOf(name,en,a)))
}
function writeName(b,name,axis,slots,en){
 const old=custom(b)?labels(b):[]
 const label=b.dimension.spawnEntity('ldsy:label',b.center())
 try{
  label.setRotation({x:0,y:0})
  label.setDynamicProperty('ldsy:name',name)
  label.setProperty('ldsy:length',slots.length)
  label.setProperty('ldsy:axis',Number(axis.endsWith('n')))
  label.setDynamicProperty('ldsy:en',en)
  label.setProperty('ldsy:color',Math.min(2,styles.indexOf(axis)))
  label.setProperty('ldsy:count',en.length)
  for(let i=0;i<en.length;i+=2){
   label.setProperty('ldsy:t'+i/2,alphabet.indexOf(en[i])+64*alphabet.indexOf(en[i+1]??' '))
  }
  slots.forEach((id,i)=>label.setProperty('ldsy:g'+i,id))
  b.setPermutation(BlockPermutation.resolve('ldsy:custom_'+axis))
 }catch(e){label.remove();throw e}
 old.forEach(e=>e.remove())
 queue(name,en,axis)
}
world.afterEvents.playerBreakBlock.subscribe(({block,brokenBlockPermutation})=>{
 if(brokenBlockPermutation.type.id.startsWith('ldsy:custom_'))labels(block).forEach(e=>e.remove())
})
world.afterEvents.entityLoad.subscribe(({entity})=>{
 if(entity.typeId!=='ldsy:label')return
 system.run(()=>{
  if(!entity.isValid)return
  const b=entity.dimension.getBlock(entity.location)
  if(!b)return
  if(!custom(b)){entity.remove();return}
  const name=entity.getDynamicProperty('ldsy:name'),axis=b.typeId.slice(12)
  if(!name)return
  const en=entity.getDynamicProperty('ldsy:en')
  const id=en?index.get(keyOf(name,en,axis)):roads.findIndex(r=>r[0]===name&&r[2]===axis)
  if(id>=0)select(b,id)
  else if(en)queue(name,en,axis)
  else{
   const result=compose(name)
   if(result.slots)writeName(b,name,axis,result.slots,result.py.replace(/ /g,'').slice(0,24))
  }
 })
})

const active=new Set(), letters=['临滨','东江','路街']
const normal=s=>s.toUpperCase().replace(/\s/g,'')
const names=roads.map(([n,py])=>normal(n+' '+py))
const head=b=>b&&/^ldsy:(nanshuncheng|qingniannan|live|live_ns|custom_b?[en]|road\d+)$/.test(b.typeId)
function current(b){
 if(custom(b)){
  const e=labels(b)[0]
  return [e?.getDynamicProperty('ldsy:name')??'',e?.getDynamicProperty('ldsy:en')??'',b.typeId.slice(12)]
 }
 if(b.typeId.startsWith('ldsy:road'))return roads[Number(b.typeId.slice(9))*8+b.permutation.getState('ldsy:slot')]??roads[Number(b.typeId.slice(9))*8]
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
 const f=new CustomForm(p,'临东路牌')
 const style=new ObservableNumber(styles.indexOf(old[2]),{clientWritable:true})
 const axis=()=>styles[style.getData()]
 const input=new ObservableString(custom(b)?old[0]:'',{clientWritable:true})
 const english=new ObservableString(old[1]||'',{clientWritable:true})
 let previousName=old[0],autoEnglish=old[1]||''
 const showEnglish=new ObservableBoolean(custom(b))
 const status=new ObservableString(''),switchLabel=new ObservableString('')
 const canPrev=new ObservableBoolean(false),canNext=new ObservableBoolean(false)
 const ready=new ObservableBoolean(false)
 const slots=Array.from({length:3},()=>({label:new ObservableString(''),visible:new ObservableBoolean(false),id:-1}))
 let editing=custom(b),page=0,closed=false,query='',draft=old[0]
 function proposal(){
  const name=input.getData().trim()
  const typed=english.getData().trim().toUpperCase()
  const id=typed&&typed!==autoEnglish?index.get(keyOf(name,typed,axis())):roads.findIndex(([n,,a])=>n===name&&a===axis())
  if(id>=0)return {id,name,py:roads[id][1]}
  const result=compose(name)
  if(result.error)return result
  const py=typed||result.py.replace(/ /g,'')
  if(py.length>24||Array.from(py).some(c=>!alphabet.includes(c)))return {error:'英文限 24 位，请使用字母、数字或常用标点'}
  return {id:-1,name,slots:result.slots,py}
 }
 function apply(id){
  if(closed||![0,1,2,3].includes(style.getData()))return
  if(!valid(p,b)||(custom(b)&&keyOf(...current(b))!==keyOf(...old))||!b.permutation.matches(original.type.id,original.getAllStates())){
   status.setData('路牌或权限已变动，请重新打开')
   return
  }
  if(editing){
   if(id!==undefined)return
   const result=proposal()
   if(result.error)return
   if(result.id>=0)select(b,result.id)
   else writeName(b,result.name,axis(),result.slots,result.py)
  }else{
   if(!slots.some(v=>v.id===id)||roads[id]?.[2]!==axis())return
   select(b,id)
  }
  closed=true
  f.close()
 }
 function redraw(){
  if(closed)return
  showEnglish.setData(editing)
  switchLabel.setData(editing?'返回预设':'自定义路名')
  const hits=[],q=normal(input.getData().slice(0,64))
  if(!editing)names.forEach((n,i)=>{if(roads[i][2]===axis()&&n.includes(q))hits.push(i)})
  const pages=Math.max(1,Math.ceil(hits.length/3))
  page=Math.max(0,Math.min(page,pages-1))
  if(editing){
   const r=proposal()
   status.setData(r.error||(r.name+'  ·  '+(r.id>=0?'使用预设':'下次重启固化')+'\n'+r.py))
   ready.setData(!r.error)
  }else{
   status.setData(hits.length?'预设  '+(page+1)+' / '+pages:'该方向无匹配，可切换款式或自定义')
   ready.setData(false)
  }
  slots.forEach((v,k)=>{
   const i=hits[3*page+k]
   v.id=i??-1
   v.visible.setData(i!==undefined)
   if(i!==undefined)v.label.setData(roads[i][0]+' · '+roads[i][1])
  })
  canPrev.setData(page>0)
  canNext.setData(page+1<pages)
 }
 f.dropdown('款式',style,[{label:'东西 · 蓝',value:0},{label:'南北 · 绿',value:1},{label:'棕色 · 东西',value:2},{label:'棕色 · 南北',value:3}])
 const prompt=new ObservableString('')
 function refresh(){
  page=0
  prompt.setData(editing?'路名（2 至 6 字，可含数字）':'搜索路名或拼音')
  redraw()
 }
 f.textField(prompt,input)
 f.textField('英文（留空自动拼音）',english,{visible:showEnglish})
 f.label(status)
 f.button('应用',()=>apply(),{visible:ready})
 for(const v of slots)f.button(v.label,()=>apply(v.id),{visible:v.visible})
 f.button(switchLabel,()=>{
  if(editing)draft=input.getData()
  else{
   query=input.getData()
   if(query.trim()&&!compose(query.trim()).error){draft=query.trim();english.setData('')}
  }
  editing=!editing
  input.setData(editing?draft:query)
  refresh()
 })
 f.multiButtonRow([{label:'上页',onClick:()=>{page--;redraw()},options:{visible:canPrev}},{label:'取消',onClick:()=>{closed=true;f.close()}},{label:'下页',onClick:()=>{page++;redraw()},options:{visible:canNext}}])
 english.subscribe(redraw)
 input.subscribe(()=>{
  const name=input.getData().trim()
  if(editing&&previousName!==name){
   previousName=name
   const generated=compose(name).py?.replace(/ /g,'')??''
   if(!english.getData()||english.getData()===autoEnglish){
    autoEnglish=generated.length<=24?generated:''
    english.setData(autoEnglish)
   }
  }
  refresh()
 })
 style.subscribe(refresh)
 refresh()
 try{await f.show()}finally{closed=true}
}
function completeHead(block){
 let top=block
 for(let i=0;i<2&&top?.typeId==='ldsy:pole';i++)top=top.above()
 return head(top)&&top.below()?.typeId==='ldsy:pole'&&top.below(2)?.typeId==='ldsy:pole'?top:undefined
}
world.beforeEvents.playerInteractWithBlock.subscribe(e=>{
 const p=e.player,block=e.block
 if(!p.hasTag('ldsign.edit')||!(head(block)||block.typeId==='ldsy:pole'))return
 // Leave unfinished assemblies to normal block placement.
 let top
 try{top=completeHead(block)}catch{return}
 if(!top)return
 e.cancel=true
 if(e.isFirstEvent===false||active.has(p.id))return
 const id=p.id,dim=block.dimension,loc=top.location
 active.add(id)
 system.run(async()=>{
  try{
   const b=dim.getBlock(loc)
   if(head(b))await show(p,b)
  }catch(err){console.warn(String(err))}finally{active.delete(id)}
 })
})


