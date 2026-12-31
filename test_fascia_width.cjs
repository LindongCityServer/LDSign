const assert=require('node:assert/strict'),fs=require('node:fs')
const src=fs.readFileSync('fascia.js','utf8').replace(/^import .*$/gm,'').replaceAll('export ','')
const fascia=JSON.parse(fs.readFileSync('dist/fascia/index.json'))
const props=new Map(),event={subscribe(){}}
const world={getDynamicProperty:k=>props.get(k),setDynamicProperty:(k,v)=>v===undefined?props.delete(k):props.set(k,v),afterEvents:{worldLoad:event},beforeEvents:{playerBreakBlock:event,playerInteractWithBlock:event}}
world.getDynamicPropertyIds=()=>[...props.keys()]
let onload
world.afterEvents.worldLoad={subscribe(fn){onload=fn}}
const system={beforeEvents:{startup:event},run(){},runTimeout(){}}
const perm={resolve:(typeId,states={})=>({typeId,getState:k=>states[k]})}
const shapes=new Set(),timers=[]
const drawer={addShape:t=>shapes.add(t),removeShape:t=>shapes.delete(t)}
class Text{constructor(loc,label){Object.assign(this,{loc,label})}}
const preview=Function('world','system','fascia','DebugText','debugDrawer',src+'\nreturn preview')(
 world,{...system,runTimeout(fn,t){assert.equal(t,300);timers.push(fn)}},fascia,Text,drawer)
const {slots,saveFascia,key,request,defaults,legacySlots,resolve,cell,retryFascia,placeBetween,dirs}=Function('world','system','BlockPermutation','fascia',src+'\nreturn {slots,saveFascia,key,request,defaults,legacySlots,resolve,cell,retryFascia,placeBetween,dirs}')(world,system,perm,fascia)
for(let d=0;d<4;d++){
 const map=new Map()
 const dimension={id:'minecraft:overworld',getBlock(loc){
  const k=[loc.x,loc.y,loc.z].join(',')
  if(!map.has(k))map.set(k,{...loc,dimension,location:loc,typeId:'minecraft:air',isAir:true,setPermutation(p){this.permutation=p;this.typeId=p.typeId;this.isAir=p.typeId==='minecraft:air'}})
  return map.get(k)
 }}
 const a=dimension.getBlock({x:0,y:0,z:0})
 const editor={}
 const [nx,nz]=dirs[d]
 preview(editor,a,d,['公司','车队',8,0,1])
 const [text]=shapes
 assert.deepEqual(text.loc,{dimension,x:.5+3.5*nz,y:2.45,z:.5-3.5*nx})
 assert.equal(text.label,'车队\n公司')
 assert.deepEqual(text.visibleTo,[editor])
 preview(editor,a,d,['','新车队',1,0,0])
 timers.shift()()
 assert.equal(shapes.size,1)
 assert.equal([...shapes][0].label,'新车队')
 timers.shift()()
 assert.equal(shapes.size,0)
 preview(editor,a,d,defaults)
 preview(editor,a,d,null)
 assert.equal(shapes.size,0)
 timers.shift()()
 function save(row,pending=false){
  const k=key(a),w=request(k)
  const result=saveFascia(a,d,row,props.get(k),props.get(w))
  assert.equal(result.pending,pending)
  assert.equal([...map.values()].filter(b=>!b.isAir).length,row?(row[2]<=5?1:2)*row[2]:0)
  if(pending)assert.deepEqual(JSON.parse(props.get(w)).fascia,row)
 }
 world.getDimension=()=>dimension
 const row=[...defaults,12,0,0],old=legacySlots(row)
 if(old){
  for(let y=0;y<2;y++)for(let x=0;x<12;x++)cell(a,d,x,y).setPermutation(resolve(old[x+12*(1-y)],d))
  props.set(key(a),JSON.stringify({row,d}))
  onload()
  retryFascia()
  assert.equal(JSON.parse(props.get(key(a))).centered,2)
  assert.equal(saveFascia(a,d,row,props.get(key(a))).changed,0)
 }
 for(const width of [7,1,12,2,9,3,8,4,10,5,11,7])save([...defaults,width,0,0])
 save(['尚未生成的公司','测试车队',12,6,1],true)
 save(JSON.parse(props.get(request(key(a)))).restore)
 save(null)
 const player={id:'p',sendMessage(){}}
 const wall=(u,y)=>dimension.getBlock({x:u*nz-nx,y,z:-u*nx-nz})
 for(const width of [1,2,3,4,5,7,8,9,10,11,12]){
  const h=width<=5?1:2
  for(const order of [[wall(0,0),wall(width-1,h-1)],[wall(width-1,h-1),wall(0,0)]]){
   for(const b of order)placeBetween(player,b,d)
   assert.equal(JSON.parse(props.get(key(a))).row[2],width)
   assert.equal([...map.values()].filter(b=>!b.isAir).length,width*h)
   save(null)
  }
 }
}
console.log('All eleven widths and A/B, four orientations, pending resize, cancel and removal OK')
