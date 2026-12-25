import {world,system,BlockPermutation} from "@minecraft/server"
import {CustomForm,ObservableString,ObservableBoolean} from "@minecraft/server-ui"
import {roads} from "./index.js"
const active=new Set(), letters=['临滨','东江','路街']
const normal=s=>s.toUpperCase().replace(/\s/g,'')
const names=roads.map(([n,py])=>normal(n+' '+py))
const head=b=>b&&/^ldsy:(nanshuncheng|qingniannan|live|live_ns|road\d+)$/.test(b.typeId)
function current(b){
 if(b.typeId.startsWith('ldsy:road'))return roads[Number(b.typeId.slice(9))*8+b.permutation.getState('ldsy:slot')]
 if(b.typeId.startsWith('ldsy:live'))return [letters.map((v,i)=>v[b.permutation.getState('ldsy:g'+i)]).join(''),'',b.typeId.endsWith('_ns')?'n':'e']
 return b.typeId==='ldsy:qingniannan'?['青年南大街','','n']:['南顺城路','','e']
}
const valid=(p,b)=>p.isValid&&p.hasTag('ldsign.edit')&&b.isValid&&head(b)&&p.dimension.id===b.dimension.id&&Math.hypot(p.location.x-b.x,p.location.y-b.y,p.location.z-b.z)<8&&b.below()?.typeId==='ldsy:pole'&&b.below(2)?.typeId==='ldsy:pole'
function select(b,i){
 if(!Number.isInteger(i)||!roads[i])throw Error('unknown road')
 b.setPermutation(BlockPermutation.resolve('ldsy:road'+Math.floor(i/8),{'ldsy:slot':i%8}))
}
async function show(p,b){
 if(!valid(p,b))return
 const original=b.permutation,old=current(b)
 const f=new CustomForm(p,'临东路牌'),input=new ObservableString('',{clientWritable:true}),status=new ObservableString('')
 let page=0,closed=false
 const slots=Array.from({length:3},()=>({label:new ObservableString(''),visible:new ObservableBoolean(false),id:-1}))
 const canPrev=new ObservableBoolean(false),canNext=new ObservableBoolean(false),ink=new ObservableBoolean(false)
 function apply(i){
  if(closed)return
  const s=input.getData().trim()
  if(!valid(p,b)||!b.permutation.matches(original.type.id,original.getAllStates())){status.setData('路牌或权限已变动，请重新打开');return}
  if(i===-2){
   if(s.length!==3||!letters.every((v,j)=>v.includes(s[j])))return
   b.setPermutation(BlockPermutation.resolve(old[2]==='n'?'ldsy:live_ns':'ldsy:live',Object.fromEntries(letters.map((v,j)=>['ldsy:g'+j,v.indexOf(s[j])]))))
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
  ink.setData(!hits.length&&q.length===3&&letters.every((v,j)=>v.includes(q[j])))
 }
 f.label('当前　'+old[0]);f.textField('输入路名或拼音，点选后立即换牌',input)
 f.label(status)
 for(const v of slots){f.spacer({visible:v.visible});f.button(v.label,()=>apply(v.id),{visible:v.visible})}
 f.button('按现有方向组合笔画',()=>apply(-2),{visible:ink})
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
