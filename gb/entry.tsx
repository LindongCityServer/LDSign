import {createRoot} from 'react-dom/client'
import {flushSync} from 'react-dom'
import {SignSvg} from '@/signs/render'
import {specDefinition,prefillRoutes} from '@/signs/gb/registry'
import {createSign} from '@/lib/sign-model'
import {FontProvider} from '@/fonts/FontContext'
import {PaletteProvider} from '@/lib/palette-context'
const root=createRoot(document.getElementById('out'))
let fonts
window.draw=(template,raw={},codes=['G15','S17','G105'])=>{
 if(!fonts) fonts=Object.fromEntries(Object.entries(window.fonts64).map(([k,b])=>[k,Uint8Array.from(atob(b),c=>c.charCodeAt(0))]))
 const routes=codes.map((code,i)=>({...createSign({template:i===2?'ordinary-road':'expressway',code,digits:code.slice(1),kind:i===2?'ordinary-national':code[0]==='S'?'provincial':'national',provinceLabel:'辽',name:'沈海高速'}),id:'route-'+i}))
 const def=specDefinition(template)
 const overrides=def?{specConfig:prefillRoutes(template,{...structuredClone(def.defaults),...raw},routes)}:raw
 const sign=createSign({...overrides,template})
 flushSync(()=>root.render(<FontProvider buffers={fonts}><PaletteProvider><SignSvg sign={sign} roadSignList={routes}/></PaletteProvider></FontProvider>))
 return {svg:document.querySelector('#out svg').outerHTML, config:def?sign.specConfig:sign,fields:def?.fields.map(f=>[f.key,f.label])}
}
import fontkit from '@pdf-lib/fontkit'
const f={}
window.glyphLine=(ctx,str,x,y,h,max,k)=>{
 const font=f[k]??=fontkit.create(Uint8Array.from(atob(fonts64[k]),c=>c.charCodeAt(0)))
 let xx=0,paths=[],low=Infinity,high=-Infinity
 for(let c of str){
  let g=font.glyphForCodePoint(c.codePointAt(0))
  if(!g.id)return false
  paths.push([xx,new Path2D(g.path.toSVG())]);xx+=g.advanceWidth
  if(c!==' '){low=Math.min(low,g.bbox.minY);high=Math.max(high,g.bbox.maxY)}
 }
 if(!xx||!(high>low))return true
 let scale=h/(high-low),sx=Math.min(max/xx,scale)
 ctx.save();ctx.translate(x-xx*sx/2,y+(high+low)*scale/2);ctx.scale(sx,-scale)
 for(let [p,g] of paths){ctx.save();ctx.translate(p,0);ctx.fill(g);ctx.restore()}
 ctx.restore();return true
}

// Build the client atlas directly from the same outlines that generate the SVG.
window.gbLetters=(words)=>{
 const canvas=document.createElement('canvas')
 canvas.width=canvas.height=2048
 const ctx=canvas.getContext('2d'),keys=[],metrics=[],ratios=[]
 let id=0
 for(const k of 'abc'){
  const font=f[k]??=fontkit.create(Uint8Array.from(atob(fonts64[k]),c=>c.charCodeAt(0)))
  let s=''
  for(const ch of (k==='a'?words:words.slice(0,95))){
   const g=font.glyphForCodePoint(ch.codePointAt(0))
   if(!g.id||!g.path.commands.length)continue
   const {minX,minY,maxX,maxY}=g.bbox,w=maxX-minX,h=maxY-minY
   if(!(w>0&&h>0))continue
   if(++id>=4096)throw Error('atlas overflow '+id)
   const extent=Math.max(w,h)
   ctx.save()
   ctx.translate((id%64)*32+16,Math.floor(id/64)*32+16)
   ctx.scale(30/extent,-30/extent)
   ctx.translate(-(maxX+minX)/2,-(maxY+minY)/2)
   ctx.fillStyle='white';ctx.fill(new Path2D(g.path.toSVG()),'evenodd')
   ctx.restore()
   s+=ch
   ratios.push(Math.round(4096*w/h))
   if(ch.codePointAt(0)<128)metrics.push([id,...[minX,minY,maxX,maxY,g.advanceWidth].map(v=>v/font.unitsPerEm)])
  }
  keys.push(s)
 }
 return [canvas.toDataURL().split(',')[1],keys,ratios,metrics]
}



window.moreGB=known=>{const font=f.a;const words=font.characterSet.filter(c=>c>=0x3400&&c<=0x9fff&&!known.includes(String.fromCodePoint(c))).map(c=>String.fromCodePoint(c)).join('');return gbLetters(words)}