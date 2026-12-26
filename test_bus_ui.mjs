import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
const source=readFileSync('bus.js','utf8').replace(/^import .*$/gm,'')
const routes=Object.fromEntries(Array.from({length:7},(_,i)=>['k'+i,[i+'路',i===5?['市府广场','临东站','青年大街']:['临东站','青年大街'],[]]]))
let form,stored
class Value {
 constructor(v){this.v=v}
 getData(){return this.v}
 setData(v){this.v=v;this.fn?.()}
 subscribe(fn){this.fn=fn}
}
class Form {
 constructor(){form=this;this.buttons=[];this.labels=[];this.images=[]}
 textField(_,v){this.input=v}
 dropdown(){}
 toggle(_,v){this.city=v}
 label(v){this.info=v}
 button(label,click,opts){this.images.push(opts?.imageDetails?.imageSrc);this.labels.push(label);this.buttons.push(click)}
 multiButtonRow(v){this.nav=v}
 show(){}
 close(){}
}
const event={subscribe(){}}
const world={beforeEvents:{playerInteractWithBlock:event},afterEvents:{playerPlaceBlock:event,playerBreakBlock:event},
 getDynamicProperty(){return stored},setDynamicProperty(k,v){stored=v}}
const empty={heads:[0],owners:[[0,0,0]],panels:[[0,0,0]],repairs:[]}
const edit=Function('world','system','bus','CustomForm','ObservableString','ObservableBoolean','ObservableNumber','console',source+'\nreturn edit')(world,{runInterval(){}},{...empty,routes,slots:[['',[]]]},Form,Value,Value,Value,{warn(){}})
const b={typeId:'ldsy:bus0_0',permutation:{getState:()=>0},dimension:{id:'overworld'},above:i=>({permutation:{getState:()=>0},typeId:'ldsy:bus0_'+i})}
await edit({hasTag:()=>true,dimension:b.dimension,sendMessage(){}},b)
form.input.setData('临东站')
assert.equal(form.labels[0].v,'0路　往 青年大街')
assert.equal(form.images[0].v,'textures/ui/ldbus_off.png')
form.buttons[0]()
assert.equal(form.images[0].v,'textures/ui/ldbus_on.png')
form.buttons[0]()
assert.match(form.info.v,/已选 0\/6/)
form.buttons[0]()
for(let i=1;i<6;i++)form.buttons[i]()
form.nav[2].onClick()
form.buttons[0]()
assert.match(form.info.v,/最多六条/)
form.buttons[6]()
const [station,items]=JSON.parse(stored).row
assert.equal(station,'临东站')
assert.equal(items.length,6)
assert.deepEqual(items[0],['k0',0,true])
assert.deepEqual(items[5],['k5',1,false])
console.log('bus DDUI mock OK')

// An existing, shifted route index must apply to every layer without a queue entry.
const blocks=Array.from({length:5},(_,i)=>({
 typeId:'ldsy:bus0_'+i,permutation:{getState:k=>k==='ldsy:dir'?2:0},
 setPermutation(next){this.typeId=next.id;this.permutation=next}
}))
const base=Object.assign(blocks[0],{dimension:b.dimension,above:i=>blocks[i]})
const resolve=(id,states)=>({id,states})
const indexed=Function('world','system','bus','CustomForm','ObservableString','ObservableBoolean','ObservableNumber','BlockPermutation',source+'\nreturn edit')(world,{runInterval(){}},{routes,slots:[['',[]],['临东站',[['k0',1,false]]]],active:[0,1],owners:[[0,0,0],[0,0,1]],panels:[[0,0,0],[0,0,3]],heads:[0,1],repairs:[]},Form,Value,Value,Value,{resolve})
stored=undefined
await indexed({hasTag:()=>true,dimension:b.dimension,sendMessage(){}},base)
form.input.setData('临东站')
form.buttons[0]()
form.buttons[6]()
assert.equal(stored,undefined)
blocks.forEach((block,i)=>{
 assert.equal(block.typeId,'ldsy:bus'+(i>=3?1:0)+'_'+i)
 assert.deepEqual(block.permutation.states,i===3?{'ldsy:dir':2,'ldsy:panel':3}:i?{'ldsy:dir':2}:{})
})
console.log('immediate indexed update OK')

const fresh={heads:[0,1,2],owners:[[0,0,0],[0,0,1],[2,2,2]],panels:Array(3).fill([0,0,0]),repairs:[],routes,slots:[['',[]],['临东站',[['k0',0,true]]],['临东站',[['k0',0,true]],'intercity']],legacy:1,points:[[-1,32,'临东站'],[21,32,'青年大街']]}
const api=Function('world','system','bus','CustomForm','ObservableString','ObservableBoolean','ObservableNumber',source+'\nreturn {edit,nearest,blockId}')(world,{runInterval(){}},fresh,Form,Value,Value,Value)
const place={...b,x:0,z:31}
assert.equal(api.nearest({...place,x:80}),'')
assert.equal(api.nearest({...place,dimension:{id:'nether'}}),'')
assert.equal(api.blockId(1,2),'ldsy:bus0_2')
assert.equal(api.blockId(2,2),'ldsy:bus2_2')
await api.edit({hasTag:()=>true,dimension:b.dimension},place)
assert.equal(form.input.v,'临东站')
assert.equal(form.nav[1].label,'清空')
for(let i=0;i<3;i++)form.buttons[i]()
form.city.setData(true)
assert.equal(form.city.v,false)
form.nav[1].onClick()
form.city.setData(true)
for(let i=0;i<3;i++)form.buttons[i]()
assert.match(form.info.v,/最多两条/)
console.log('nearest, shared layers and intercity limits OK')
