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
// Invalidate an open edit even when a player replaces a part with an identical one.
function changedPart(block){
 for(const edit of active.values()){
  const {x,y,z}=edit.loc
  if(block.x===x&&block.z===z&&block.y<=y&&block.y>=y-2&&block.dimension.id===edit.dim)edit.changed=true
 }
}
world.afterEvents.playerPlaceBlock.subscribe(({block})=>{
 if(active.size)changedPart(block)
 if(block.typeId==='ldsy:pole'){setFoot(block);setFoot(block.above())}
})
world.afterEvents.playerBreakBlock.subscribe(({block,brokenBlockPermutation})=>{
 if(active.size)changedPart(block)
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

const active=new Map(), letters=['临滨','东江','路街']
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
function mounted(p,b){
 if(!p.isValid||!p.hasTag('ldsign.edit')||!b?.isValid||!head(b)||p.dimension.id!==b.dimension.id||
    Math.hypot(p.location.x-b.x,p.location.y-b.y,p.location.z-b.z)>=8)return
 const upper=b.below(),lower=b.below(2)
 if(!upper?.isValid||!lower?.isValid||upper.typeId!=='ldsy:pole'||lower.typeId!=='ldsy:pole')return
 return {upper,lower}
}
const matches=(block,perm)=>block.permutation.matches(perm.type.id,perm.getAllStates())
function missingFoot(lower){
 if(lower.permutation.getState('ldsy:foot')!==false)return false
 const under=lower.below()
 return !!under?.isValid&&under.typeId!=='ldsy:pole'
}
function select(b,i){
 if(!Number.isInteger(i)||!roads[i])throw Error('unknown road')
 const old=custom(b)?labels(b):[]
 b.setPermutation(BlockPermutation.resolve('ldsy:road'+Math.floor(i/8),{'ldsy:slot':i%8}))
 old.forEach(e=>e.remove())
}
// Preview is read-only. Repair and Apply are separate, explicit single-block actions.
const packId='cbb6be12-6b37-4448-9522-662cd94aa301'
const styleNames=['蓝色 · 东西向','绿色 · 南北向','棕色 · 东西向','棕色 · 南北向']
const endNames={w:'西端',e:'东端',s:'南端',n:'北端','':'两端通行'}
const texture=(id,a,end)=>'textures/blocks/'+(id>=0?'ldy_'+id:'custom_'+a+(end?'_'+end:''))+'.png'
const generated=name=>{
 const py=compose(name).py
 return py&&py.length<=32?py:''
}
const shorten=(s,n)=>Array.from(s).length>n?Array.from(s).slice(0,n-1).join('')+'…':s
const writable={clientWritable:true}
async function show(p,b,edit){
 const parts=mounted(p,b)
 if(!parts||edit?.changed)return
 const original=b.permutation,old=current(b),upper=parts.upper.permutation
 let lower=parts.lower.permutation
 const repairable=new ObservableBoolean(missingFoot(parts.lower))
 const repairNote=new ObservableString('支杆缺少底座。修复只补底座，保留当前草稿。')
 const f=new CustomForm(p,'编辑路名牌')
 const tabs=['选预设','填路名','调款式'].map(label=>({label,active:new ObservableBoolean(false)}))
 const [find,write,review]=tabs.map(t=>t.active)
 let closed=false,tab,selected=old,hasDraft=custom(b),draftStyle
 const style=new ObservableNumber(styles.indexOf(old[2]),writable)
 const terminal=new ObservableNumber(ends(old[2]).indexOf(old[3]??''),writable)
 const axis=()=>styles[style.getData()]
 const endpoint=()=>axis()&&ends(axis())[terminal.getData()]
 let vertical=old[2].endsWith('n')
 const firstEnd=new ObservableString(''),secondEnd=new ObservableString('')
 const search=new ObservableString('',writable),sameStyle=new ObservableBoolean(true,writable)
 const searchLabel=new ObservableString(''),resultCount=new ObservableString('')
 const page=new ObservableNumber(1,writable),limit=new ObservableNumber(2)
 const many=new ObservableBoolean(false),paging=new ObservableBoolean(false)
 const atStart=new ObservableBoolean(true),atEnd=new ObservableBoolean(true)
 const rows=Array.from({length:3},()=>({label:new ObservableString(''),visible:new ObservableBoolean(false)}))
 let hits=[],pages=1
 const name=new ObservableString(old[0],writable)
 const english=new ObservableString(old[1]||generated(old[0]),writable)
 const feedback=new ObservableString(''),invalid=new ObservableBoolean(false)
 const resetPy=new ObservableBoolean(false)
 const preview=new ObservableString(''),image=new ObservableString(texture(-1,old[2],old[3]))
 const caption=new ObservableString(''),status=new ObservableString('')
 const deferred=new ObservableBoolean(false),acceptBlank=new ObservableBoolean(false,writable)
 const disableApply=new ObservableBoolean(true),action=new ObservableString('应用到路牌')
 function drawPage(){
  if(closed)return
  const n=Math.max(1,Math.min(pages,Math.round(page.getData())||1))
  if(page.getData()!==n)page.setData(n)
  paging.setData(tab===0&&pages>1)
  many.setData(tab===0&&pages>3)
  atStart.setData(n===1)
  atEnd.setData(n===pages)
  const q=shorten(search.getData().trim(),12)
  resultCount.setData(hits.length?hits.length+' 项　'+n+' / '+pages+' 页　点选预览':
   (q?'未找到「'+q+'」。':'没有匹配的预设。')+(sameStyle.getData()?'关闭款式筛选或填路名。':'换个关键词或填路名。'))
  rows.forEach((row,k)=>{
   const road=roads[hits[(n-1)*rows.length+k]]
   row.visible.setData(tab===0&&!!road)
   if(!road)return
   const [cn,en,a]=road
   row.label.setData(shorten(cn,12)+' · '+(sameStyle.getData()?shorten(en,15):styleNames[styles.indexOf(a)]))
  })
 }
 function filter(){
  if(closed)return
  const q=normal(search.getData()),seen=new Set()
  hits=[]
  names.forEach((n,i)=>{
   const [cn,en,a]=roads[i]
   if((sameStyle.getData()&&a!==axis())||!n.includes(q))return
   const key=keyOf(cn,en,a)
   if(!seen.has(key)){hits.push(i);seen.add(key)}
  })
  pages=Math.max(1,Math.ceil(hits.length/rows.length))
  if(page.getData()!==1)page.setData(1)
  limit.setData(Math.max(2,pages))
  drawPage()
 }
 function proposal(){
  const cn=selected?selected[0]:name.getData().trim()
  const en=selected?(selected[1]||generated(cn)):english.getData().trim()
  const result=compose(cn)
  if(result.error)return result
  if(!en)return {error:'请填写副名称，可用拼音或英文。'}
  if(cn.includes('§')||en.includes('§'))return {error:'路名和副名称不能使用 § 格式码。'}
  if(en.length>32)return {error:'副名称超过 32 个字符，请缩短。'}
  if(/[\x00-\x1f]/.test(en))return {error:'副名称请写在一行内。'}
  if(!axis()||endpoint()===undefined)return {error:'请重新选择款式和道路尽头。'}
  const key=keyOf(cn,en,axis(),endpoint()),id=index.get(key)??-1
  return {id,cn,en,slots:result.slots,same:key===keyOf(old[0],old[1]||generated(old[0]),old[2],old[3]),
   blank:id<0&&(result.slots.includes(0)||!/^[ -~]+$/.test(en))}
 }
 function checkDraft(){
  if(closed||tab!==1)return
  const result=proposal(),py=generated(name.getData().trim())
  resetPy.setData(!!py&&english.getData()!==py)
  invalid.setData(!!result.error)
  feedback.setData(result.error||(!py?'请核对手填副名称。':py===english.getData()?'拼音随路名更新。':'已保留手填副名称。'))
 }
 function refreshPreview(){
  if(closed||tab!==2)return
  const r=proposal()
  disableApply.setData(!!r.error||r.same||(r.blank&&!acceptBlank.getData()))
  deferred.setData(!!r.blank)
  if(r.error){
   action.setData('应用到路牌')
   preview.setData('')
   image.setData(texture(-1,axis()||old[2],endpoint()))
   caption.setData('双面底板')
   status.setData(r.error+' 可返回「填路名」修改。')
   return
  }
  preview.setData(r.cn+'\n'+r.en)
  image.setData(texture(r.id,axis(),endpoint()))
  caption.setData((r.id>=0?'双面预览':'双面底板')+' · '+endNames[endpoint()])
  status.setData(r.same?'已是当前牌面。':r.id>=0?'应用后立即换成预设路牌。':
   r.blank?'字库暂不支持此文字。应用后牌面会空白，需服主编译并更新资源包。':'应用后立即显示文字，编译后可作为预设。')
  action.setData(r.blank?'保存并等待编译':'应用到路牌')
 }
 function changeStyle(){
  if(closed)return
  if(!axis()){resetPreview();return}
  const next=axis().endsWith('n')
  firstEnd.setData(next?'南端':'西端')
  secondEnd.setData(next?'北端':'东端')
  if(vertical!==next)terminal.setData(0)
  vertical=next
  searchLabel.setData('只看'+styleNames[style.getData()])
  if(sameStyle.getData())filter()
  resetPreview()
 }
 function resetPreview(){
  if(closed)return
  if(acceptBlank.getData())acceptBlank.setData(false)
  refreshPreview()
 }
 function go(next){
  if(closed||next===tab)return
  if(next===0&&!selected)draftStyle=[style.getData(),terminal.getData()]
  if(next===1){
   if(selected&&draftStyle){
    style.setData(draftStyle[0])
    terminal.setData(draftStyle[1])
   }
   const q=search.getData().trim()
   if(!hasDraft){
    const [cn,en]=tab===0&&q&&!compose(q).error?[q,'']:selected
    previousName=cn
    name.setData(cn)
    english.setData(en||generated(cn))
   }
   hasDraft=true
   selected=null
  }
  tab=next
  tabs.forEach(({active},i)=>active.setData(i===next))
  drawPage()
  if(next!==2)deferred.setData(false)
  if(next!==1)resetPy.setData(false)
  if(next===1)checkDraft()
  if(next===2)resetPreview()
 }
 function target(message){
  const live=b.dimension.getBlock(b.location)
  const rods=mounted(p,live)
  if(!rods){
   message.setData('未应用。请靠近完整路牌并确认编辑权限，再试一次。')
   return
  }
  if(edit?.changed||!matches(live,original)||!matches(rods.upper,upper)||!matches(rods.lower,lower)||
     (custom(live)&&keyOf(...current(live))!==keyOf(...old))){
   message.setData('路牌已被修改。请关闭后重新打开，核对最新牌面。')
   return
  }
  return {live,lower:rods.lower}
 }
 function repair(){
  if(closed||!repairable.getData()||!f.isShowing())return
  try{
   const pole=target(repairNote)?.lower
   if(!pole)return
   if(!missingFoot(pole)){
    repairNote.setData('无法确认支杆下方的方块。请检查支杆后重试。')
    return
   }
   const fixed=lower.withState('ldsy:foot',true)
   pole.setPermutation(fixed)
   lower=fixed
   repairable.setData(false)
   repairNote.setData('支杆已修复。换牌仍需单独应用。')
  }catch(err){
   console.warn('[LDSign road] '+String(err))
   repairNote.setData('未能修复支杆。请检查路牌后重试。')
  }
 }
 function apply(){
  if(closed||tab!==2||disableApply.getData()||!f.isShowing())return
  const r=proposal()
  if(r.error||r.same||(r.blank&&!acceptBlank.getData()))return
  try{
   const live=target(status)?.live
   if(!live)return
   if(r.id>=0)select(live,r.id)
   else writeName(live,r.cn,axis(),r.slots,r.en,endpoint())
  }catch(err){
   console.warn('[LDSign road] '+String(err))
   status.setData('未能完成换牌。输入已保留，请检查路牌和支柱。')
   return
  }
  closed=true
  f.close()
 }
 f.label('当前　'+(old[0]||'未命名')+' · '+styleNames[styles.indexOf(old[2])])
 if(repairable.getData()){
  f.label(repairNote)
  f.button('修复支杆',repair,{visible:repairable})
 }
 f.multiButtonRow(tabs.map(({label,active},i)=>({label,onClick:()=>go(i),options:{disabled:active}})))
 f.divider()
 f.textField('路名或拼音',search,{visible:find,tooltip:'输入部分路名即可筛选。清空可查看全部。'})
 f.toggle(searchLabel,sameStyle,{visible:find})
 f.label(resultCount,{visible:find})
 rows.forEach(({label,visible},k)=>f.button(label,()=>{
  if(closed||tab!==0||!visible.getData())return
  const row=roads[hits[(page.getData()-1)*rows.length+k]]
  if(!row)return
  selected=row
  const a=styles.indexOf(row[2])
  if(style.getData()!==a)style.setData(a)
  terminal.setData(ends(row[2]).indexOf(row[3]??''))
  go(2)
 },{visible}))
 f.slider('页码',page,1,limit,{step:1,visible:many})
 f.multiButtonRow([-1,1].map(step=>({label:step<0?'上一页':'下一页',onClick:()=>{
  const next=page.getData()+step
  if(!closed&&tab===0&&next>0&&next<=pages)page.setData(next)
 },options:{disabled:step<0?atStart:atEnd}})),{visible:paging})
 f.textField('路名（最多 24 字符）',name,{visible:write})
 f.textField('副名称（最多 32 字符）',english,{visible:write,tooltip:'可手填拼音或英文，手填后停止自动更新。'})
 f.label(feedback,{visible:write})
 f.button('恢复自动拼音',()=>{
  if(!closed&&tab===1&&resetPy.getData())english.setData(generated(name.getData().trim()))
 },{visible:resetPy})
 f.button('预览并选款式',()=>{if(tab===1&&!invalid.getData())go(2)},{visible:write,disabled:invalid})
 f.dropdown('颜色与走向',style,styleNames.map((label,value)=>({label,value})),{visible:review})
 f.dropdown('道路尽头',terminal,[{label:'无',value:0},{label:firstEnd,value:1},{label:secondEnd,value:2}],
  {visible:review,description:'切换道路走向会清除尽头标记。'})
 f.header(caption,{visible:review})
 f.image(image,packId,{width:0.66,visible:review})
 f.label('上图为正面，下图为背面。底部色条用于支杆。',{visible:review})
 f.label(preview,{visible:review})
 f.label(status,{visible:review})
 f.toggle('接受暂时空白',acceptBlank,{visible:deferred})
 f.button(action,apply,{visible:review,disabled:disableApply})
 f.spacer()
 f.closeButton()
 search.subscribe(filter)
 sameStyle.subscribe(filter)
 page.subscribe(drawPage)
 let previousName=old[0]
 name.subscribe(()=>{
  if(closed||selected)return
  const cn=name.getData().trim()
  if(english.getData()===generated(previousName)||!english.getData())english.setData(generated(cn))
  previousName=cn
  if(tab===2)resetPreview()
  else checkDraft()
 })
 english.subscribe(()=>{
  if(closed||selected)return
  if(tab===2)resetPreview()
  else checkDraft()
 })
 style.subscribe(changeStyle)
 terminal.subscribe(resetPreview)
 acceptBlank.subscribe(refreshPreview)
 changeStyle()
 go(custom(b)?1:0)
 try{await f.show()}finally{closed=true}
}
function completeHead(block){
 let top=block
 for(let i=0;i<2&&top?.typeId==='ldsy:pole';i++)top=top.above()
 return head(top)&&top.below()?.typeId==='ldsy:pole'&&top.below(2)?.typeId==='ldsy:pole'?top:undefined
}
world.beforeEvents.playerInteractWithBlock.subscribe(e=>{
 const p=e.player,block=e.block
 if(!(head(block)||block.typeId==='ldsy:pole'))return
 // Leave unfinished assemblies to normal block placement.
 let top
 try{top=completeHead(block)}catch{return}
 if(!top)return
 if(!p.hasTag('ldsign.edit')){
  if(e.isFirstEvent!==false)system.run(()=>{if(p.isValid)p.sendMessage('编辑路名牌需要权限，请联系管理员。')})
  return
 }
 e.cancel=true
 if(e.isFirstEvent===false||active.has(p.id))return
 const id=p.id,dim=block.dimension,loc=top.location
 const edit={dim:dim.id,loc,changed:false}
 active.set(id,edit)
 system.run(async()=>{
  try{
   const b=dim.getBlock(loc)
   if(head(b))await show(p,b,edit)
  }catch(err){console.warn(String(err))}finally{active.delete(id)}
 })
})


