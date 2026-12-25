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
 dropdown(_,v,items){this.style=v;assert.deepEqual(items.map(x=>x.value),[0,1])}
 textField(_,v){this.input=v}
 label(v){this.status=v}
 button(label,click,opt){this.buttons.push({label,click,opt})}
 multiButtonRow(items){this.nav=items}
 show(){return new Promise(resolve=>this.close=resolve)}
}
const world={afterEvents:{playerBreakBlock:{subscribe(){}},entityLoad:{subscribe(){}}}}
const source=readFileSync(new URL('./main.js',import.meta.url),'utf8').split('world.beforeEvents')[0].replace(/^import .*$/gm,'')
const show=Function('roads','compose','world','CustomForm','ObservableNumber','ObservableString','ObservableBoolean','BlockPermutation',source+'\nreturn show')(roads,compose,world,Form,Value,Value,Value,{resolve:id=>id})
const dimension={spawnEntity:()=>({setRotation(){},setProperty(){},setDynamicProperty(){}})}
const p={dimension,isValid:true,hasTag:()=>true,location:{x:0,y:0,z:0}}
const b={dimension,x:0,y:0,z:0,typeId:'ldsy:nanshuncheng',isValid:true,below:()=>({typeId:'ldsy:pole'}),center:()=>p.location,
 permutation:{type:{},getAllStates(){},matches:()=>true},setPermutation(id){this.result=id}}
for(const [name,axis,expected] of [['临东路',0,/^ldsy:road/],['临东大马路',1,/^ldsy:custom_n$/],['临东大马路',0,/^ldsy:custom_e$/]]){
 const task=show(p,b)
 form.style.setData(axis)
 form.input.setData(name)
 form.buttons.at(-1).click()
 assert.equal(form.input.getData(),name)
 form.input.setData('龘路')
 assert.equal(form.buttons[0].opt.visible.getData(),false)
 form.input.setData(name)
 assert.equal(form.buttons[0].opt.visible.getData(),true)
 form.buttons[0].click()
 await task
 assert.match(b.result,expected)
}
console.log('DDUI mock OK')
