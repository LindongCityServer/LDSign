import {world,system,BlockPermutation} from "@minecraft/server"
import {CustomForm,ObservableString,ObservableBoolean,ObservableNumber} from "@minecraft/server-ui"
import {roads} from "./index.js"
import {compose} from './compose.js'
const custom=b=>b.typeId.startsWith('ldsy:custom_')
function labels(b){
 return b.dimension.getEntities({type:'ldsy:label',location:b.center(),maxDistance:0.35})
}

const styles=['e','n','be','bn']
const ends=a=>a.endsWith('n')?['','s','n']:['','w','e']
const blockEnd=b=>ends(b.typeId.slice(12))[b.permutation.getState('ldsy:end')??0]
const keyOf=(name,en,a,end)=>JSON.stringify(end?[name,en,a,end]:[name,en,a])
const index=new Map(roads.map((r,i)=>[keyOf(...r),i]))
function queue(name,en,a,end){
 console.warn('LDSIGN_QUEUE '+encodeURIComponent(keyOf(name,en,a,end)))
}
function writeName(b,name,axis,slots,en,end=''){
 const state=ends(axis).indexOf(end)
 if(state<0)throw Error('invalid endpoint')
 const old=custom(b)?labels(b):[]
 const label=b.dimension.spawnEntity('ldsy:label',b.center())
 try{
  label.setRotation({x:0,y:0})
  label.setDynamicProperty('ldsy:name',name)
  label.setProperty('ldsy:axis',Number(axis.endsWith('n')))
  label.setDynamicProperty('ldsy:en',en)
  label.setProperty('ldsy:color',Math.min(2,styles.indexOf(axis)))
  const live=!slots.includes(0)&&/^[ -~]+$/.test(en)
  label.setProperty('ldsy:length',live?slots.length:0)
  label.setProperty('ldsy:count',live?en.length:0)
  if(live){
   for(let i=0;i<slots.length;i+=2)label.setProperty('ldsy:c'+i/2,slots[i]+4096*(slots[i+1]??0))
   for(let i=0;i<en.length;i+=3){
    let value=0
    for(let j=0;j<3;j++)value+=((en.charCodeAt(i+j)||32)-32)*128**j
    label.setProperty('ldsy:t'+i/3,value)
   }
  }
  b.setPermutation(BlockPermutation.resolve('ldsy:custom_'+axis,{'ldsy:end':state}))
 }catch(e){label.remove();throw e}
 old.forEach(e=>e.remove())
 queue(name,en,axis,end)
}
function setFoot(b){
 if(b?.typeId!=='ldsy:pole')return
 const foot=b.below()?.typeId!=='ldsy:pole'
 if(b.permutation.getState('ldsy:foot')!==foot)b.setPermutation(b.permutation.withState('ldsy:foot',foot))
}
world.afterEvents.playerPlaceBlock.subscribe(({block})=>{
 if(block.typeId==='ldsy:pole'){setFoot(block);setFoot(block.above())}
})
world.afterEvents.playerBreakBlock.subscribe(({block,brokenBlockPermutation})=>{
 if(brokenBlockPermutation.type.id==='ldsy:pole')setFoot(block.above())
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
  const end=blockEnd(b)
  const id=en?index.get(keyOf(name,en,axis,end)):roads.findIndex(r=>r[0]===name&&r[2]===axis&&(r[3]??'')===end)
  if(id>=0)select(b,id)
  else if(en)queue(name,en,axis,end)
  else{
   const result=compose(name)
   if(result.slots)writeName(b,name,axis,result.slots,result.py||name,end)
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
  return [e?.getDynamicProperty('ldsy:name')??'',e?.getDynamicProperty('ldsy:en')??'',b.typeId.slice(12),blockEnd(b)]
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
 setFoot(b.below(2))
 const original=b.permutation,old=current(b)
 const f=new CustomForm(p,'编辑路牌')
 const style=new ObservableNumber(styles.indexOf(old[2]),{clientWritable:true})
 const axis=()=>styles[style.getData()]
 const terminal=new ObservableNumber(ends(old[2]).indexOf(old[3]??''),{clientWritable:true})
 const firstEnd=new ObservableString(''),secondEnd=new ObservableString('')
 const endpoint=()=>ends(axis())[terminal.getData()]
 let vertical=axis().endsWith('n')
 function updateDirection(){
  const next=axis().endsWith('n')
  firstEnd.setData(next?'南端':'西端')
  secondEnd.setData(next?'北端':'东端')
  if(next!==vertical)terminal.setData(0)
  vertical=next
 }
 updateDirection()
 const input=new ObservableString(custom(b)?old[0]:'',{clientWritable:true})
 const english=new ObservableString(old[1]||'',{clientWritable:true})
 let previousName=old[0],autoEnglish=compose(old[0]).py||''
 const showEnglish=new ObservableBoolean(custom(b))
 const status=new ObservableString(''),switchLabel=new ObservableString('')
 const canPrev=new ObservableBoolean(false),canNext=new ObservableBoolean(false)
 const ready=new ObservableBoolean(false)
 const slots=Array.from({length:3},()=>({label:new ObservableString(''),visible:new ObservableBoolean(false),id:-1}))
 let editing=custom(b),page=0,closed=false,query='',draft=old[0]
 function proposal(){
  const name=input.getData().trim()
  const result=compose(name)
  if(result.error)return result
  const py=english.getData().trim()
  if(!py)return {error:'填写道路副名称，可用拼音或英文。'}
  if(py.length>32)return {error:'副名称最多 32 个字符，请缩短后再保存。'}
  if(/[\x00-\x1f]/.test(name+py))return {error:'请将每个名称写在一行。'}
  const id=index.get(keyOf(name,py,axis(),endpoint()))??-1
  return {id,name,slots:result.slots,py,deferred:result.slots.includes(0)||!/^[ -~]+$/.test(py)}
 }
 function apply(id){
  if(closed||![0,1,2].includes(terminal.getData())||![0,1,2,3].includes(style.getData()))return
  if(!valid(p,b)||(custom(b)&&keyOf(...current(b))!==keyOf(...old))||!b.permutation.matches(original.type.id,original.getAllStates())){
   status.setData('未保存。请靠近完整路牌，确认编辑权限后重新打开。')
   return
  }
  if(editing){
   if(id!==undefined)return
   const result=proposal()
   if(result.error)return
   if(result.id>=0)select(b,result.id)
   else writeName(b,result.name,axis(),result.slots,result.py,endpoint())
  }else{
   if(!slots.some(v=>v.id===id)||roads[id]?.[2]!==axis())return
   const [name,en]=roads[id]
   const exact=index.get(keyOf(name,en,axis(),endpoint()))
   if(exact!==undefined)select(b,exact)
   else writeName(b,name,axis(),compose(name).slots,en,endpoint())
  }
  closed=true
  f.close()
 }
 function redraw(){
  if(closed)return
  checkEnd()
  showEnglish.setData(editing)
  switchLabel.setData(editing?'从预设选择':'自己填写路名')
  const hits=[],q=normal(input.getData().slice(0,64))
  if(!editing){
   const seen=new Set()
   names.forEach((n,i)=>{
    const [name,en,a]=roads[i]
    if(a!==axis()||!n.includes(q))return
    const base=keyOf(name,en,a)
    if(!seen.has(base)){hits.push(i);seen.add(base)}
   })
  }
  const pages=Math.max(1,Math.ceil(hits.length/3))
  page=Math.max(0,Math.min(page,pages-1))
  if(editing){
   const r=proposal()
   status.setData(r.error||(r.id>=0?'已有同款，保存后立即换牌。':r.deferred?'此字形需重启后显示。保存后暂时显示空白牌。':'保存后立即显示，重启后加入预设。'))
   ready.setData(!r.error)
  }else{
   status.setData(hits.length?'点选即可换牌　'+(page+1)+' / '+pages:'没有匹配的预设。换个款式，或自己填写路名。')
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
 f.dropdown('道路尽头',terminal,[{label:'无',value:0},{label:firstEnd,value:1},{label:secondEnd,value:2}])
 const prompt=new ObservableString('')
 function refresh(){
  page=0
  prompt.setData(editing?'道路主名称（最多 24 字）':'搜索路名或拼音')
  redraw()
 }
 f.textField(prompt,input)
 f.textField('道路副名称（最多 32 字，可改写拼音）',english,{visible:showEnglish})
 f.label(status)
 const changeEnd=new ObservableBoolean(false)
 function checkEnd(){
  changeEnd.setData(!editing&&!!old[0]&&!!old[1]&&axis()===old[2]&&endpoint()!==(old[3]??''))
 }
 f.button('保存路牌',()=>apply(),{visible:ready})
 for(const v of slots)f.button(v.label,()=>apply(v.id),{visible:v.visible})
 f.button('只修改当前路牌的尽头',()=>{
  if(!changeEnd.getData())return
  editing=true
  input.setData(old[0])
  english.setData(old[1])
  apply()
 },{visible:changeEnd})
 f.button(switchLabel,()=>{
  if(editing)draft=input.getData()
  else{
   query=input.getData()
   if(query.trim()&&!compose(query.trim()).error){draft=query.trim();previousName='';english.setData('')}
  }
  editing=!editing
  input.setData(editing?draft:query)
  refresh()
 })
 f.multiButtonRow([{label:'上一页',onClick:()=>{page--;redraw()},options:{visible:canPrev}},{label:'取消',onClick:()=>{closed=true;f.close()}},{label:'下一页',onClick:()=>{page++;redraw()},options:{visible:canNext}}])
 english.subscribe(redraw)
 input.subscribe(()=>{
  const name=input.getData().trim()
  if(editing&&previousName!==name){
   previousName=name
   const generated=compose(name).py??''
   if(!english.getData()||english.getData()===autoEnglish){
    autoEnglish=generated.length<=32?generated:''
    english.setData(autoEnglish)
   }
  }
  refresh()
 })
 terminal.subscribe(refresh)
 style.subscribe(()=>{if(styles[style.getData()]){updateDirection();refresh()}})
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


