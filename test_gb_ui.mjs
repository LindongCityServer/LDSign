import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
const read=f=>readFileSync(new URL(f,import.meta.url),'utf8')
const menu=JSON.parse(read('gb/menu.json'))
const archive=new URL('dist/LDSign-Glyphs.mcaddon',import.meta.url)
import {fileURLToPath} from 'node:url'
const source=execFileSync(process.env.PYTHON||'python',['-c','import zipfile,sys;sys.stdout.buffer.write(zipfile.ZipFile(sys.argv[1]).read("BP/scripts/gb_art.js"))',fileURLToPath(archive)],{encoding:'utf8'})
const art=JSON.parse(source.slice(source.indexOf('=')+1))
const code=read('gb_layout.js').replaceAll('export ','')+'\n'+read('gb.js').replace(/^import .*$/gm,'')
const handlers={}
const world={afterEvents:{playerLeave:{subscribe(){}},entityLoad:{subscribe(){}},playerPlaceBlock:{subscribe(f){handlers.place=f}},playerBreakBlock:{subscribe(){}}},
 beforeEvents:{playerInteractWithBlock:{subscribe(f){handlers.interact=f}}}}
let form,saved
class O{
 constructor(v){this.v=v;this.listeners=[]}
 getData(){return this.v}
 setData(v){if(this.v===v)return;this.v=v;this.listeners.forEach(fn=>fn())}
 subscribe(fn){this.listeners.push(fn)}
}
class Form{
 constructor(){form=this;this.fields=[];this.buttons={};this.dynamic=[]}
 label(v){this.caption=v}
 image(v,id,opt){assert(id.endsWith('301'));this.src=v;this.click=opt.onClick}
 header(v){this.heading=v}
 multiButtonRow(arr){for(const x of arr)this.button(x.label,x.onClick)}
 divider(){}
 dropdown(k,v,items,opts){this.fields.push([k,v,opts])}
 textField(k,v,opts){this.fields.push([k,v,opts])}
 toggle(k,v,opts){this.fields.push([k,v,opts])}
 button(k,cb){if(typeof k==='string')this.buttons[k]=cb;else this.dynamic.push([k,cb])}
 show(){return new Promise(resolve=>this.close=resolve)}
}
const {edit,seed,previewData,discard,mountAt,remember,routeText,lettering,encodeLetter,junctionData,letter,lanes,junction}=Function('world','system','art','menu','CustomForm','ObservableString','ObservableBoolean','ObservableNumber','save','const rows=[],starts=[];\n'+code+'\napply=(b,row)=>{save(row);return true};return {edit,seed,previewData,discard,mountAt,remember,routeText,lettering,encodeLetter,junctionData,letter,lanes,junction}')(world,{run:f=>f()},art,menu,Form,O,O,O,row=>saved=row)
const dimension={id:'overworld'}
const b={dimension,x:0,y:1,z:0,typeId:'ldsy:gb0',isValid:true}
const player={dimension,isValid:true,location:{x:0,y:0,z:0},hasTag:()=>true,sendMessage(s){assert.match(s,/已使用固化/)}}
assert.equal(Object.keys(art[0]).length,Object.keys(menu).length)
for(const i of Object.values(art[0])){
 const row=seed(i,0);saved=null
 edit(player,b,row)
 form.buttons['安装与配色']();form.buttons['安装与配色']()
 form.buttons['应用到路牌']()
 if(menu[i][0]==='单行名称'){
  assert(!form.buttons['切换款式'])
  assert.equal(saved[0],row[2]?'37':'6')
  assert.deepEqual(saved[1],row[1])
 }else assert.deepEqual(saved,row,i+' '+form.caption.getData())
}
for(const [index,color,id] of [[2,5,'6'],[2,5,'6'],[1,1,'37'],[0,0,'6']]){
 edit(player,b,index===2&&saved?.[2]!==5?seed('6',0):saved)
 form.buttons['安装与配色']()
 const field=form.fields.find(([k])=>k==='底色')[1]
 if(saved?.[2]===5)assert.equal(field.getData(),2)
 field.setData(index)
 form.buttons['应用到路牌']()
 assert.equal(saved[2],color)
 assert.equal(saved[0],id)
}
for(const [from,to] of [['AJ','AJ2'],['AJ2','AJ']]){
 const source=[from,['铁工二街','TIEGONG 2 St.','南'],0,1,3,1<<22]
 edit(player,b,source)
 form.buttons['切换款式']()
 form.buttons[to==='AJ'?'3×1 路名牌（标准）':'3×2 路名牌（加高）']()
 await new Promise(resolve=>setImmediate(resolve))
 form.buttons['应用到路牌']()
 assert.deepEqual(saved,[to,...source.slice(1)])
}
edit(player,b,seed('AJ',0))
const entry=k=>form.fields.find(([label])=>label===k)[1]
entry('路名').setData('重庆路')
assert.equal(entry('英文').getData(),'CHONGQING RD.')
entry('英文').setData('Manual')
entry('路名').setData('长安街')
assert.equal(entry('英文').getData(),'Manual')
form.buttons['按中文重新生成拼音']()
assert.equal(entry('英文').getData(),'CHANGAN ST.')
form.buttons['复制已安装牌面']()
form.buttons['粘贴并应用（含安装设置）']()
assert.deepEqual(saved,seed('AJ',0))
let checks=0
for(const i of Object.keys(menu)){
 const row=seed(i,0)
 edit(player,b,row)
 if(+i>=42&&+i<=51){
  assert(!form.fields.some(([k])=>['出口号','编号','后缀'].includes(k)))
  assert(art[5].pool[art[5].map[art[1][i][1][[row[2],...art[1][i][0].map(j=>row[1][j])].join('/')][0]]].every(p=>p[1]<2))
 }
 const units=form.fields.filter(f=>f[0]==='距离单位')
 const fields=menu[i][3].flatMap(([k],j)=>k.includes('距离')?[j]:[])
 assert.equal(units.length,fields.length+(['LD','1'].includes(i)?4:0),i)
 for(const [idx,j] of fields.entries()){
  for(const [u,val] of ['0.8','800'].entries()){
   edit(player,b,row);saved=null
   const label=menu[i][3][j][0].replace('（米）','')
   form.fields.find(f=>f[0]===label)[1].setData(val)
   form.fields.filter(f=>f[0]==='距离单位')[idx][1].setData(u)
   form.buttons['应用到路牌']()
   assert(saved,i+' '+form.caption.getData())
   edit(player,b,saved)
   assert.equal(form.fields.filter(f=>f[0]==='距离单位')[idx][1].getData(),u,i)
   assert.equal(form.fields.find(f=>f[0]===label)[1].getData(),val,i)
   checks++
  }
 }
}
console.log('distance round trips',checks)
edit(player,b,seed('4',0))
const input=k=>form.fields.find(a=>a[0]===k)[1]
const select=n=>form.dynamic[n][1]()
select(0);input('↑ 直行车道').setData('建业街');select(1);input('→ 右转车道').setData('彩塔街')
assert.match(form.caption.getData(),/建业街.*彩塔街/)
form.buttons['应用到路牌']()
assert.equal(Object.keys(previewData(saved,6,3)).length,32)
edit(player,b,seed('1',1))
form.buttons['左转']();input('显示左行').setData(false)
form.buttons['远端']();input('直行远端').setData('津桥路')
select(13);input('远端距离').setData('0.8')
assert.match(form.caption.getData(),/0\.8 km/)
input('远端距离').setData('800 m')
assert.match(form.caption.getData(),/800 m/)
input('远端距离').setData('0.8 km')
form.buttons['交路']();input('相交道路二').setData('长安路')
form.buttons['应用到路牌']()
assert.equal(saved[5],2)
assert.equal(saved[1][4],'东')
assert.equal(saved[1][11],'津桥路')
assert.equal(saved[1][14],'长安路')
assert.equal(saved[1][13],'0.8 km')
assert(!junction(saved[0],saved[1],saved[5]).some(a=>a[6]===7))
edit(player,b,saved)
form.buttons['切换款式']();form.buttons[menu.LD[1]]()
await new Promise(resolve=>setImmediate(resolve))
form.buttons['应用到路牌']()
assert.equal(saved[1][12],'津桥路')
assert.equal(saved[5],2)
edit(player,b,seed('75',0))
form.buttons['切换款式']();form.buttons[menu['76'][1]]();await new Promise(resolve=>setImmediate(resolve));form.buttons['应用到路牌']()
assert.equal(saved[0],'76')
for(const [x,prefix] of [...'GSXY'].entries()){
 edit(player,b,seed('5',0))
 input('公路类别').setData(x)
 input('编号数字').setData('008')
 form.buttons['应用到路牌']()
 assert.equal(saved[1][1]||'G',prefix)
 assert.equal(saved[2],[3,4,5,5][x])
 assert.equal(lettering(saved).length,8)
}
const heavy=["LD",["高浪快速路","锡沪路","金鸡湖大道","中华路 江东快速路","西","SHIFU ROAD","JINGWEI STREET","CAITA STREET","李家坟客运站","兴东隧道","彩塔公园","建业街","沪闵高架路","HUMIN GAOJIALU","999 km","","","",""],0,3,2]
const payload=junctionData(heavy,38,2,0)
assert(payload)
assert.equal(Object.keys(payload).length,32)
assert(Object.values(payload).every(x=>Number.isInteger(x)&&x>=0&&x<16777216))
// A failed save cannot close the form, replace the original or drop a suffix.
const originalRow=structuredClone(heavy)
saved=undefined
edit(player,b,heavy)
const applyDraft=()=>form.buttons['应用到路牌']()
const up=input('直行')
up.setData('路'.repeat(17))
applyDraft()
assert.match(form.caption.getData(),/直行超出 2 字/)
assert.equal(up.getData(),'路'.repeat(17))
assert.equal(saved,undefined)
up.setData(heavy[1][0])
input('直行英文').setData('H'.repeat(30))
input('左行英文').setData('A'.repeat(30))
input('右行英文').setData('B'.repeat(30))
applyDraft()
assert.equal(saved,undefined)
assert.match(form.caption.getData(),/单实体超出.*组/)
assert.deepEqual(heavy,originalRow)
for(const [j,label] of ['直行英文','左行英文','右行英文'].entries())input(label).setData(heavy[1][5+j])
applyDraft()
assert.deepEqual(saved,heavy)
let removed=false
const invalid={isValid:false,get typeId(){throw Error('stale')},getDynamicProperty(){throw Error('stale')}}
const nonPreview={...player,typeId:'minecraft:player',remove(){removed=true}}
discard(invalid,b);discard(nonPreview,b);assert.equal(removed,false)
dimension.getBlock=()=>b
dimension.getEntities=()=>[invalid,nonPreview,{isValid:true,typeId:'ldsy:gb_preview',dimension,location:{x:.5,y:1.5,z:.5},getDynamicProperty:()=>JSON.stringify(seed('5',0))}]
world.getEntity=()=>nonPreview
b.permutation={type:{id:'ldsy:gb0'},getState:()=>0}
b.location={x:0,y:1,z:0};b.center=()=>({x:.5,y:1.5,z:.5})
const evt={player:nonPreview,block:b,isFirstEvent:true}
handlers.interact(evt)
assert(evt.cancel)
const first=form
handlers.interact(evt)
assert.equal(first,form)
first.close()
await new Promise(resolve=>setImmediate(resolve))
handlers.interact(evt)
assert.notEqual(first,form)
form.close()
dimension.getBlock=()=>({typeId:'minecraft:air'})
for(const [d,y] of [0,-90,180,90].entries())assert.deepEqual(mountAt(b,{getRotation:()=>({y})},'a'),[d,16])
for(const digits of ['105','108','111','888']){
 const cells=routeText(digits)
 assert.equal(cells.map(x=>x[5]).join(''),'G'+digits)
 assert(cells[0][0]>17&&cells[3][0]+cells[3][2]<111)
 assert(cells.every((x,j)=>x[6]<4096&&(!j||cells[j-1][0]+cells[j-1][2]<x[0])))
}
for(const i of Object.keys(menu)){
 const row=seed(i,0)
 const keys=menu[i][3]
 for(let k=0;k<keys.length;k++){
  if(keys[k][2]||art[1][i][0].includes(k)||i==='5')continue
  const r=structuredClone(row)
  r[1][k]=/^[0-9]/.test(r[1][k])?'111':/[A-Z]/.test(r[1][k])?'G118':'临东'
  if(i==='1'||i==='LD'){assert(junctionData(r,i==='1'?30:38,1,0));continue}
  const [w,h]=menu[i][2].split('×').map(Number)
  const ps=previewData(r,w,h)
  assert(Object.values(ps).every(x=>Number.isInteger(x)&&x>=0&&x<16777216),i)
 }
}
if(process.env.GB_PROBE){
 const numbers=Array.from({length:1000},(_,j)=>String(j).padStart(3,'0'))
 const {writeFileSync}=await import('node:fs')
 writeFileSync(process.env.GB_PROBE+'.tiles',JSON.stringify(numbers.map(n=>lettering(['5',[n],3,0,2]).map(encodeLetter))))
 writeFileSync(process.env.GB_PROBE,JSON.stringify(numbers.map(n=>routeText(n).map(c=>[...c,encodeLetter(c)]))))
}
console.log('DDUI all items, live captions, replace, edit, save OK')
// Verify the numeric data consumed by the preview against the decoded atlas and bands.
const decode=(row)=>{
 const scene=JSON.parse(execFileSync(process.env.PYTHON||'python',['-c','import zipfile,sys;sys.stdout.buffer.write(zipfile.ZipFile(sys.argv[1]).read("RP/entity/gb.entity.json"))',fileURLToPath(archive)],{encoding:'utf8'}))
 const desc=scene['minecraft:client_entity'].description
 const v={},math={...Math,min:Math.min,max:Math.max,floor:Math.floor,mod:(x,y)=>x%y}
 const data=junctionData(row,row[0]==='LD'?38:30,row[4],0)
 assert(data)
 const q={property:n=>data[n.slice(5)]??0}
 for(let s of desc.scripts.pre_animation){
  s=s.replace('v.big ? {','if(v.big){').replace('v.multi ? {','if(v.multi){').replace(/(^|\{)([^{};]+?) \? \{/g,'$1if($2){')
  Function('v','math','q',s)(v,math,q)
 }
 assert(v.big)
 const words=lanes(row[0],row[1],row[5])
 let k=0,m=0
 for(let n=0;n<18;n++){
  if(n>=6&&n<=12&&v['a'+n]===(n<10?15:31))continue
  if(n>=14&&words[n])assert.equal(v['unit'+n],words[n].endsWith(' km')?3:2)
  for(const ch of (n>=14?words[n].split(' ')[0]:words[n])){
   if(n>=10)assert.equal(' ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.'[v['lat'+m++]],ch)
   else assert.equal(v['han'+k++],ch===' '?0:encodeLetter([0,0,12,12,0,ch,letter(ch).id])[2])
  }
 }
 assert.equal(v.end9,k);assert.equal(v.end17,m)
 for(let n=0;n<18;n++)if(words[n]){
  const x=v['x'+n],y=v['y'+n],w=v['width'+n],h=v['height'+n]
  assert(w>0&&h>0&&x-w/2>=3&&x+w/2<=381&&y-h/2>=4&&y+h/2<252,JSON.stringify({n,x,y,w,h}))
 }
}
const crowded=seed('39',1)
for(const i of [0,2,4])crowded[1][i]='城'.repeat(16)
assert.throws(()=>previewData(crowded,4,3),/超出 2 字符/)
crowded[1][4]='城'.repeat(14)
assert.equal(Object.keys(previewData(crowded,4,3)).length,32)
decode(heavy)
decode(['1',['善邻路','东边城街','小河沿路','大东路','北','Shanlin Rd.','Dongbiancheng St.','Xiaoheyan Rd.','','','','津桥路','Jinqiao Rd.','0.8 km','长安路','','',''],0,2,2])
console.log('Packed Chinese, Latin, digits, on-device formulas and 32-property budget OK')

const settle=()=>new Promise(r=>setImmediate(r))
const field=k=>form.fields.find(a=>a[0]===k)[1]
for(const i of Object.values(art[0])){
 const base=seed(i,0)
 edit(player,b,base)
 form.buttons['自定义整牌']()
 await settle()
 field('显示方式').setData(2);field('符号类型').setData(1)
 field('三位数字').setData('105');field('牌面文字').setData('临东')
 field('英文行（可空）').setData('Lindong Rd.')
 field('显示左方位').setData(true);field('左方位').setData(0)
 field('显示右方位').setData(false);field('箭头方向').setData(9)
 field('显示距离').setData(true);field('距离').setData('0.8');field('距离单位').setData(0)
 saved=null;form.buttons['应用到路牌']();assert(saved?.[6],i+form.caption.getData())
 const row=saved;assert.deepEqual(row[6].slice(0,7),[2,1,'G105','临东','东','',9]);assert.equal(row[6][8],'0.8 km')
 assert.equal(row[6][11],'Lindong Rd.')
 edit(player,b,row);assert.equal(field('左方位').getData(),0)
 field('英文行（可空）').setData('A'.repeat(33));saved=null;form.buttons['应用到路牌']()
 assert.equal(saved,null);assert.match(form.caption.getData(),/超出 1 个/)
 field('英文行（可空）').setData('Lindong Rd.')
 form.buttons['返回原版式']();await settle();form.buttons['应用到路牌']();assert(saved&&!saved[6],i+form.caption.getData())
}
for(const i of ['LD','1']){
 edit(player,b,seed(i,0))
 for(const k of ['直行','左转','右转'])field(k+'此路不通').setData(true)
 form.buttons['应用到路牌']();assert.equal(saved[5]>>>25,7)
 edit(player,b,saved);assert.equal(field('左转此路不通').getData(),true);form.close()
}
console.log('Custom form and dead ends OK')

const ft=art[4][2]
for(const [idx,ch] of Array.from('S17').entries()){
 const gid=ft[94+ch.charCodeAt(0)-33]
 assert.equal(gid[5],[.43,.29,.465][idx])
 const row=seed('29',0)
 row[6]=[1,0,'S17','','','',0,'','',1]
 const data=previewData(row,4,3)
 const slot=Math.floor(data[idx<2?'xy4':'wh4']/4096**(idx%2))%4096
 const a=gid[0]%64,b=gid[0]>>6
 assert.equal(slot,((b>>3)*8+(a>>3))*64+(b%8)*8+a%8)
}
console.log('S17 B glyph IDs and font advances OK')

for(const i of ['LD','1']){
 const a=seed(i,0)
 const words=Function(read('gb_layout.js').replaceAll('export ','')+'; return lanes')()
 a[1].push('上游大街','Upstream St.','1 km','','500 m','','')
 const before=words(i,a[1],0)
 edit(player,b,a)
 field('直行此路不通').setData(true);form.buttons['应用到路牌']()
 const blocked=words(i,saved[1],saved[5])
 for(const n of [0,1,6,10,13,14,15])assert.equal(blocked[n],'')
 assert.equal(blocked[2],before[2])
 edit(player,b,saved);field('直行此路不通').setData(false);form.buttons['应用到路牌']()
 assert.deepEqual(words(i,saved[1],saved[5]),before)
}
console.log('Forward dead end hides and restores bilingual rows OK')
