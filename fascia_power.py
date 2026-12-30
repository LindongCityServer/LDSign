"""Patch generated LDSign fascia blocks in memory. The RP owner supplies *_on textures."""
import json
import re

MAT="minecraft:material_instances"
EMIT="minecraft:light_emission"
COMP="ldsy:fascia_power"

def _lit(block):
    state=block["description"]["states"]
    state["ldsy:lit"]=[False, True]
    base=block["components"]
    base.update({"minecraft:redstone_consumer":{"min_power":0,"propagates_power":False}, COMP:{},EMIT:0})
    rules=block.setdefault("permutations", [])
    allslots=state.get("ldsy:slot",[0])
    materials={0:base[MAT]}
    for p in rules:
        if MAT not in p["components"]:
            continue
        m=re.fullmatch(r"q\.block_state\('ldsy:slot'\)\s*==\s*(\d+)",p["condition"])
        if not m:
            raise ValueError("Unexpected fascia slot: "+p["condition"])
        materials[int(m.group(1))]=p["components"][MAT]
    if set(allslots)!=set(materials):
        raise ValueError("Fascia slot / material mismatch")
    groups={}
    for slot,mat in materials.items():
        groups.setdefault(json.dumps(mat,sort_keys=True),[]).append(slot)
    for data,slots in groups.items():
        lit=json.loads(data)
        for m in lit.values():
            m["texture"]+="_on"
        condition="q.block_state('ldsy:lit')"
        if len(slots)!=len(allslots):
            condition+=" && ("+" || ".join("q.block_state('ldsy:slot') == "+str(i) for i in slots)+")"
        rules.append({"condition":condition,"components":{MAT:lit,EMIT:12}})

def apply(bp,rp):
    """bp and rp map pack-relative POSIX paths to bytes. Only BP is changed."""
    name="scripts/fascia.js"
    script=bp[name].decode("utf-8-sig").replace("\r\n","\n")
    if COMP in script:
        return
    patches={}
    for path,data in bp.items():
        if re.fullmatch(r"blocks/fascia\d+\.json",path):
            obj=json.loads(data)
            _lit(obj["minecraft:block"])
            patches[path]=json.dumps(obj,ensure_ascii=False,separators=(',',':')).encode()
    if not patches:
        raise ValueError("No generated fascia blocks")
    for old,new in [
        (" waiting.delete(w)\n return {pending:"," waiting.delete(w)\n if(current)queueFasciaPower(a)\n else forgetFasciaPower(k)\n return {pending:"),
        ("if(k.startsWith('ldsy:fas_wait_'))waiting.add(k)","if(k.startsWith('ldsy:fas_wait_'))waiting.add(k)\n else if(k.startsWith(powerDirty))resumeFasciaPower(k)"),
        ("// A queued change",POWER+"\n// A queued change")]:
        if script.count(old)!=1:
            raise ValueError("Expected one fascia patch point: "+repr(old))
        script=script.replace(old,new,1)
    patches[name]=script.encode()
    bp.update(patches)

POWER=r"""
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
function queueFasciaPower(a){
 const k=key(a)
 if(powerJobs.has(k))return
 const {dimension,x,y,z}=a,job={dimension,x,y,z}
 powerJobs.set(k,job)
 const run=()=>{
  if(powerJobs.get(k)!==job)return
  const raw=read(k)
  if(!raw||syncFasciaPower(job,JSON.parse(raw))){forgetFasciaPower(k);return}
  if(read(powerDirty+k)===undefined)
   world.setDynamicProperty(powerDirty+k,JSON.stringify({id:dimension.id,x,y,z}))
  system.runTimeout(run,100)
 }
 system.run(run)
}
function syncFasciaPower(a,{row,d}){
 const w=row[2]??7,ids=slots(row),blocks=[]
 if(!ids)return true
 const [nx,nz]=dirs[d]
 if(!a.dimension.isChunkLoaded({x:a.x,y:a.y,z:a.z})||
    !a.dimension.isChunkLoaded({x:a.x+nz*(w-1),y:a.y,z:a.z-nx*(w-1)}))return false
 let lit=false
 for(let y=0;y<2;y++)for(let x=0;x<w;x++){
  const b=cell(a,d,x,y)
  if(!b)return false
  if(!matches(b,ids[x+(1-y)*w],d))return true
  blocks.push(b)
  if(!lit&&(b.getRedstonePower()??0)>0)lit=true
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
  if(dy>=0&&dy<2&&dx*nx+dz*nz===0&&u>=0&&u<last.w)return
 }
 // Probe anchor records, not unloaded blocks. No world-wide board index.
 for(let y=0;y<2;y++)for(let x=0;x<12;x++){
  const a={dimension:b.dimension,x:b.x-nz*x,y:b.y-y,z:b.z+nx*x}
  const raw=read(key(a))
  if(!raw)continue
  const old=JSON.parse(raw),w=old.row[2]??7
  if(old.d!==d||x>=w)continue
  const ids=slots(old.row)
  if(ids&&matches(b,ids[x+(1-y)*w],d)){
   queueFasciaPower(a)
   lastFasciaPower={tick,d,a,w,k:key(a)}
   return
  }
 }
}
system.beforeEvents.startup.subscribe(({blockComponentRegistry})=>{
 blockComponentRegistry.registerCustomComponent('ldsy:fascia_power',{onRedstoneUpdate:fasciaRedstone})
})
"""
