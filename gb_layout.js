// Shared by DDUI, the entity layer and the offline canvas.
export const crossing=i=>i==='1'||i==='LD'
export function compass(i,j,d){
 if(i==='7'&&j===1)return ['北','西','南','东'][(d+3)%4]
 if(i==='7'&&j===2)return ['北','西','南','东'][(d+1)%4]
 return ['北','西','南','东'][(d+2)%4]
}
export function autoField(i,j){
 return (crossing(i)&&j===4)||(i==='7'&&(j===1||j===2))||((i==='AJ'||i==='AJ2')&&j===2)
}
export const more=[['直行远端',''],['远端英文',''],['远端距离',''],['相交道路二',''],['直行距离',''],['左行距离',''],['右行距离','']]
export function defsFor(i,defs){return crossing(i)?defs.concat(more):defs}
export function distance(s,unit='km'){
 const m=/^(\d{1,6}(?:\.\d{1,2})?)\s*(km|m)?$/i.exec(s.trim())
 return m?m[1]+' '+(m[2]||unit).toLowerCase():''
}
export function lanes(i,v,off=0){
 const k=i==='LD'?12:11
 const val=n=>(off&(1<<n))?'':(v[n]||'').trim()
 const u=off&(1<<25)?'':val(0),l=val(1),r=val(2),far=u&&val(k)
 const cross=[val(3),val(k+3)].filter(Boolean)
 if(cross.length===1&&/^\S+\s+\S+$/.test(cross[0]))cross.splice(0,1,...cross[0].split(/\s+/))
 const note=j=>val(j)?'('+val(j)+')':''
 return [u,far,l,r,cross[0]||'',cross[1]||'',u&&note(8),l&&note(9),r&&note(10),i==='LD'?val(11):'',
         u&&val(5),l&&val(6),r&&val(7),far&&val(k+1),u&&distance(val(k+4)),far&&distance(val(k+2)),l&&distance(val(k+5)),r&&distance(val(k+6)),val(4)]
}
// These arithmetic lines are also compiled to client MoLang by gb_words.py.
// All boxes are centre coordinates in a 384 x 192 main sheet.
export function junction(i,v,off=0){
 const words=lanes(i,v,off),p=[]
 const [a0,a1,a2,a3,a4,a5,a6,a7,a8,a9,a10,a11,a12,a13,a14,a15,a16,a17,a18]=words.map(s=>s.length)
 const band=(n,x,y,w,h)=>{if(words[n])p.push([x-w/2,y-h/2,w,h,n===9?2:0,words[n],0])}
 const icon=(id,x,y,w,h)=>{if(id)p.push([x-w/2,y-h/2,w,h,0,'',id])}
 const min=Math.min,max=Math.max
 const cap=(id,x,y,w,h)=>{if(id)p.push([x-w/2,y-h/2,w,h,0,'',10])}
 const du=off&1?0:off>>25&1,dl=off>>26&1,dr=off>>27&1
 // begin shared boxes
 const ax=a2?(a3?192:241):(a3?143:192)
 const ahead=du?1:a0
 const jy=ahead?150:123
 const hw=a4?min(93,max(a5?80:51,11+8.5*(a4+a5)+(a5?6:0))):24
 const ch=a1?23:33
 const ny=a1?(a10?55:62):(a10?32:42)
 const nh=a6?110:(a14?86:0)
 const nw=min(311-nh,max(80,a0*ch*1.08))
 const nx=min(376-nh-nw/2-4,max(ax,53+nw/2))
 const fw=min(a15?224:300,max(86,a1*26))
 const fx=min((a15?288:374)-fw/2,max(ax,53+fw/2))
 const sy=ahead?(a1?101:94):65
 const sh=a1?22:28
 const le=ax-hw
 const re=ax+hw
 const ll=min(40,le-15-(dl?14:0))
 const rl=min(40,369-re-(dr?14:0))
 const lg=le-ll-13-(dl?15:0)
 const rg=371-re-rl-(dr?15:0)
 const st=a0?(a1?89:76):86
 const tip=du?52:st
 const bw=hw*2-28
 const div=a5?bw*a4/max(1,a4+a5):bw
 band(0,nx,ny,nw,ch)
 band(1,fx,a13?17:21,fw,21)
 band(2,78,sy+(a11?0:7),130,sh)
 band(3,306,sy+(a12?0:7),130,sh)
 band(4,le+14+div/2,jy,div-4,18)
 band(5,le+14+div+(bw-div)/2,jy,bw-div-4,18)
 band(6,nx+nw/2+4+nh/2,ny+(a14?7:0),nh,a14?11:15)
 band(7,lg>=62?9+lg/2:78,lg>=62?jy:175,lg>=62?lg-6:(a16?80:130),14)
 band(8,rg>=62?375-rg/2:306,rg>=62?jy:175,rg>=62?rg-6:(a17?80:130),14)
 band(9,120,224,132,30)
 band(10,nx,a1?76:60,nw+10,a1?10:13)
 band(11,78,sy+(a1?19:24),130,11)
 band(12,306,sy+(a1?19:24),130,11)
 band(13,fx,35,fw+10,9)
 band(14,nx+nw/2+4+nh/2,ny-(a6?7:0),nh,a6?11:16)
 band(15,fx+fw/2+43,18,78,15)
 band(16,lg>=62?78:(a7?142:78),175,lg>=62?118:(a7?43:120),13)
 band(17,rg>=62?306:(a8?242:306),175,rg>=62?118:(a8?43:120),13)
 icon(ahead?1:0,ax,(tip+jy-16)/2,du?27:20,jy-16-tip)
 icon(2,ax,jy+19,6,7)
 icon(a4?(a2?3:4):0,le+6.5,jy,13,32)
 icon(a4?(a3?5:6):0,re-6.5,jy,13,32)
 icon(a4?2:0,ax,jy-14.75,hw*2-24,2.5)
 icon(a4?2:0,ax,jy+14.75,hw*2-24,2.5)
 icon(a4?0:2,ax+((a3?hw:3)-(a2?hw:3))/2,jy,(a2?hw:3)+(a3?hw:3),6)
 icon(a2?7:0,le-ll/2,jy,ll+1,20)
 icon(a3?8:0,re+rl/2,jy,rl+1,20)
 cap(du,ax,40,32,10)
 cap(a2?dl:0,le-ll-11,jy,8,21)
 cap(a3?dr:0,re+rl+11,jy,8,21)
 // end shared boxes
 if(a18){
  p.push([4,4,42,39,0,'',2],[9,7.5,18,17,1,words[18],0],[11,27,14,12,1,({北:'N',南:'S',东:'E',西:'W'})[words[18]],0],[30,14,12,19,1,'',9])
 }
 return p
}
// Reflow only within a semantic group. Arrows, shields and borders do not move.
export function shifts(i,fields,off){
 const result={}
 if(!off)return result
 const groups=(i==='AJ'||i==='AJ2')?[[0,1]]:['8','38','39','40'].includes(i)?[[0,2,4],[1,3,5],[6,7,8]]:
 ['32','4','29','30','31'].includes(i)?[fields.filter(f=>f[6]===0).map(f=>f[0])]:[]
 for(const group of groups){
  const a=group.map(n=>fields.find(v=>v[0]===n)).filter(Boolean)
  if(a.length<2)continue
  const b=a.filter(f=>!(off&(1<<f[0])))
  if(!b.length||b.length===a.length)continue
  const center=(f,k)=>f[k]+f[k+2]/2
  const axis=Math.abs(center(a[0],1)-center(a.at(-1),1))>Math.abs(center(a[0],2)-center(a.at(-1),2))?1:2
  if(a.some(f=>Math.abs(center(f,3-axis)-center(a[0],3-axis))>16))continue
  a.sort((x,y)=>center(x,axis)-center(y,axis));b.sort((x,y)=>center(x,axis)-center(y,axis))
  const mid=(center(a[0],axis)+center(a.at(-1),axis))/2
  const step=(center(a.at(-1),axis)-center(a[0],axis))/(a.length-1)
  b.forEach((f,j)=>{const d=Math.round(mid+step*(j-(b.length-1)/2)-center(f,axis));result[f[0]]=axis===1?[d,0]:[0,d]})
 }
 return result
}
export function mark(ctx,id,x,y,w,h,color){
 ctx.save();ctx.translate(x,y);ctx.scale(w/32,h/32);ctx.fillStyle=color
 const path=['','M0 9L16 0L32 9V16L21 10V32H11V10L0 16Z','M0 0H32V32H0Z','M32 0L0 16L32 32V29L7 16L32 3Z','M0 0H32V3H6V29H32V32H0Z','M0 0L32 16L0 32V29L25 16L0 3Z','M32 0H0V3H26V29H0V32H32Z','M0 16L10 0H18L11 11H32V21H11L18 32H10Z','M32 16L22 0H14L21 11H0V21H21L14 32H22Z','M16 0L32 32L16 23L0 32Z'][id]
 ctx.fill(new Path2D(path));ctx.restore()
}
