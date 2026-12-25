import {glyphs} from './glyphs.js'
const ids=new Map()
glyphs.forEach(([c],i)=>{if(!ids.has(c))ids.set(c,i+1)})
const readings={'重庆':'CHONG','长安':'CHANG','长江':'CHANG','长沙':'CHANG','音乐':'YUE','银行':'HANG','厦门':'XIA','沈阳':'SHEN','单县':'SHAN'}
export function compose(name){
 if(!/^(?=.*[一-鿿])[一-鿿0-9]{2,6}$/.test(name))return {error:'自定义需输入 2 至 6 字，可含数字'}
 const slots=Array.from(name,c=>ids.get(c))
 if(slots.includes(undefined))return {error:'字库缺少 '+Array.from(name).filter(c=>!ids.has(c)).join('')}
 for(const [phrase,py] of Object.entries(readings)){
  const i=name.indexOf(phrase)
  if(i<0)continue
  const pos=i+Number(phrase==='音乐'||phrase==='银行')
  const id=glyphs.findIndex(([c,p])=>c===name[pos]&&p===py)
  if(id>=0)slots[pos]=id+1
 }
 return {slots,py:slots.map(id=>glyphs[id-1][1]).join(' ')}
}

