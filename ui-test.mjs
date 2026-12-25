import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {roads} from './index.js'
import {compose} from './compose.js'
class Value {
 constructor(x){this.x=x}
 getData(){return this.x}
 setData(x){this.x=x;this.fn?.()}
 subscribe(fn){this.fn=fn}
}
let form
class Form {
 constructor(){form=this;this.buttons=[]}
 dropdown(label,v,items){
  if(label==='道路尽头'){this.end=v;this.ends=items;return}
  this.style=v;assert.deepEqual(items.map(x=>x.value),[0,1,2,3])}
 textField(_,v){if(!this.input)this.input=v;else this.english=v}
 label(v){this.status=v}
 button(label,click,opt){this.buttons.push({label,click,opt})}
 multiButtonRow(items){this.nav=items}
 show(){return new Promise(resolve=>this.close=resolve)}
}
const world={afterEvents:{playerPlaceBlock:{subscribe(){}},playerBreakBlock:{subscribe(){}},entityLoad:{subscribe(){}}}}
const source=readFileSync(new URL('./main.js',import.meta.url),'utf8').split('world.beforeEvents')[0].replace(/^import .*$/gm,'')
const show=Function('roads','compose','world','CustomForm','ObservableNumber','ObservableString','ObservableBoolean','BlockPermutation',source+'\nreturn show')(roads,compose,world,Form,Value,Value,Value,{resolve:(id,state)=>{b.state=state;return id}})
const dimension={spawnEntity:()=>({setRotation(){},setProperty(){},setDynamicProperty(){}})}
const p={dimension,isValid:true,hasTag:()=>true,location:{x:0,y:0,z:0}}
const b={dimension,x:0,y:0,z:0,typeId:'ldsy:nanshuncheng',isValid:true,below:()=>({typeId:'ldsy:pole',below:()=>null,permutation:{getState:()=>true}}),center:()=>p.location,
 permutation:{type:{},getAllStates(){},matches:()=>true},setPermutation(id){this.result=id}}
for(const [name,axis,expected] of [['临东路',0,/^ldsy:road/],['星河路',1,/^ldsy:custom_n$/],['星河路',0,/^ldsy:custom_e$/],['临东路',3,/^ldsy:road/],['星河路',2,/^ldsy:custom_be$/]]){
 const task=show(p,b)
 form.style.setData(axis)
 form.input.setData(name)
 form.buttons.at(-1).click()
 assert.equal(form.input.getData(),name)
 form.input.setData('龘路')
 assert.equal(form.buttons[0].opt.visible.getData(),false)
 form.input.setData(name)
 assert.equal(form.buttons[0].opt.visible.getData(),true)
 form.english.setData('A'.repeat(33))
 assert.equal(form.buttons[0].opt.visible.getData(),false)
 form.english.setData(compose(name).py)
 form.buttons[0].click()
 await task
 assert.match(b.result,expected)
}
for(const axis of [0,1,2,3]){
 for(const value of [1,2]){
  const task=show(p,b)
  form.end.setData(2)
  form.style.setData(axis)
  assert.equal(form.end.getData(),axis%2?0:2)
  form.end.setData(value)
  assert.equal(form.ends[value].label.getData(),(axis%2?['','南端','北端']:['','西端','东端'])[value])
  form.input.setData(axis%2?'建业街':'临东路')
  form.buttons.at(-1).click()
  form.buttons[0].click()
  await task
  if(b.result.includes('custom'))assert.equal(b.state['ldsy:end'],value)
 }
}
console.log('DDUI mock OK')
let interact
world.beforeEvents={playerInteractWithBlock:{subscribe(fn){interact=fn}}}
const full=readFileSync(new URL('./main.js',import.meta.url),'utf8').replace(/^import .*$/gm,'')
let calls=0
Function('world','system','roads',full)(world,{run(){calls++}},roads)
const stack=[]
function place(typeId){
 const i=stack.length
 stack.push({typeId,above:()=>stack[i+1],below:(n=1)=>stack[i-n],dimension,location:{}})
}
for(const type of ['ldsy:pole','ldsy:pole','ldsy:nanshuncheng']){
 place(type)
 for(const block of stack){
  const event={player:{...p,id:Math.random()},block,cancel:false}
  interact(event)
  assert.equal(event.cancel,stack.length===3)
 }
}
assert.equal(calls,3)
console.log('Placement OK')
