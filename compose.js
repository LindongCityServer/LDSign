import {glyphs} from './glyphs.js'
const ids=new Map()
glyphs.forEach(([c],i)=>{if(!ids.has(c))ids.set(c,i+1)})
const readings={'重庆':'CHONG','长安':'CHANG','长江':'CHANG','长沙':'CHANG','音乐':'YUE','银行':'HANG','厦门':'XIA','沈阳':'SHEN','单县':'SHAN'}
const endings='环城高速公路 高速公路 大马路 快速路 高架路 立交桥 步行街 高速 环路 大道 大街 大路 马路 胡同 隧道 大桥 街 路 巷 弄 道 桥 线'.split(' ').sort((a,b)=>b.length-a.length)
export function compose(name){
 if(!name.trim())return {error:'填写道路主名称。'}
 if(/[\x00-\x1f]/.test(name))return {error:'路名请写在一行内。'}
 if(name.length>24)return {error:'主名称最多 24 个字符，请缩短后再保存。'}
 const chars=Array.from(name)
 const slots=chars.map(c=>ids.get(c)??(/^[ -~]$/.test(c)?glyphs.length+1+c.charCodeAt(0)-32:0))
 const sounds=chars.map((c,i)=>c==='〇'?'LING':glyphs[slots[i]-1]?.[1]??c.toUpperCase())
 for(const [phrase,py] of Object.entries(readings)){
  for(let i=0;i<chars.length-1;i++)if(chars[i]+chars[i+1]===phrase)sounds[i+Number(phrase==='音乐'||phrase==='银行')]=py
 }
 const suffix=endings.find(x=>name.length>x.length&&name.endsWith(x))||''
 const at=chars.length-suffix.length
 const py=[sounds.slice(0,at).join(''),sounds.slice(at).join('')].join(' ').replace(/([0-9]+)/g,' $1 ').replace(/\s+/g,' ').trim()
 return {slots,py:/[一-鿿]/.test(py)?'':py}
}

