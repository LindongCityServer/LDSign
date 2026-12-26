async function drawBoard([id,values,args,w,h,aj,color,symbols,off=0]){
 const C=document.createElement('canvas'),x=C.getContext('2d',{willReadFrequently:true})
 C.width=w*3;C.height=h*3
 const bg='#'+color
 x.fillStyle=bg;x.fillRect(0,0,C.width,C.height)
 x.scale(3,3)
 const ink=(v='white')=>{x.strokeStyle=x.fillStyle=v==='black'?bg:v}
 function box(a,b,l,t,r=0,fill=false,line=1.6){
  x.beginPath();x.roundRect(a,b,l,t,r);x.lineWidth=line;if(fill)x.fill();else x.stroke()
 }
 function text(v,a,b,sz,max,latin=false){
  if(window.glyphLine(x,v,a,b,sz,max,"a"))return
  x.font=sz+'px jt'+(latin?'a,Arial':'a,Microsoft YaHei') 
  x.textAlign='center';x.textBaseline='alphabetic'
  const m=x.measureText(v)
  x.fillText(v,a,b+(m.actualBoundingBoxAscent-m.actualBoundingBoxDescent)/2,max)
 }
 function arrow(a,b,s,d){
  x.save();x.translate(a,b);x.rotate(({左:-90,右:90,左上:-45,右上:45}[d]||0)*Math.PI/180);x.scale(s,s)
  x.fill(new Path2D('M0 -50L34 -16V11L13 -10V50H-13V-10L-34 11V-16Z'));x.restore()
 }
 async function symbol(key,a,b,l,t){
  const im=new Image();im.src='data:image/png;base64,'+symbols[key];await im.decode()
  const tmp=document.createElement('canvas');tmp.width=im.width;tmp.height=im.height
  const ctx=tmp.getContext('2d');ctx.drawImage(im,0,0)
  const pix=ctx.getImageData(0,0,tmp.width,tmp.height)
  for(let j=0;j<pix.data.length;j+=4){
   const show=pix.data[j+2]>150;pix.data[j]=pix.data[j+1]=pix.data[j+2]=255;pix.data[j+3]=show?255:0
  }
  ctx.putImageData(pix,0,0);x.drawImage(tmp,a,b,l,t)
 }
 ink()
 const radius=Math.min(w,h)*.10
 window.mounts=[];window.frame=[0,0,1]
 if(args||aj){
  let svg=aj||window.draw(...args).svg
  const base=(+id>=29?'#359B47':'#2C64AD')
  if(id!=='36'&&id!=='5')svg=svg.replaceAll(base,bg)
  const el=new DOMParser().parseFromString(svg,'image/svg+xml').documentElement
  const [, ,vw,vh]=el.getAttribute('viewBox').split(/\s+/).map(Number)
  el.setAttribute('width',vw);el.setAttribute('height',vh)
  const im=new Image()
  im.src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(new XMLSerializer().serializeToString(el))
  await im.decode()
  x.clearRect(0,0,w,h)
  const span=Math.min(w/vw,h/vh,+id>=42&&+id<=51?.18:Infinity)
  const x0=(w-vw*span)/2,y0=(h-vh*span)/2
  window.frame=[x0,y0,span]
  x.drawImage(im,x0,y0,span*vw,span*vh)
  if(id==='AJ'){
   const k=Math.min(w/810,h/300)
   x.save();x.translate((w-k*810)/2,(h-k*300)/2);x.scale(k,k)
   ink('black');box(210,34,558,232,0,true)
   ink();text(values[0],490,108,111,480);text(values[1],490,224,52,440,true)
   ink('white');box(121,94,52,130,0,true)
   ink('black');text(values[2],147,120,51,49);text(({北:'N',西:'W',南:'S',东:'E'})[values[2]]||'W',147,190,48,38,true);x.restore()
  }
  if(w===192&&h===64){
   // Frame follows the physical plate. Keep the generator's interior at its own scale.
   const keep=document.createElement('canvas')
   keep.width=C.width;keep.height=C.height;keep.getContext('2d').drawImage(C,0,0)
   const margin=Math.ceil(x0+12)
   x.clearRect(0,0,w,h)
   ink('black');box(0,0,w,h,6,true)
   ink();box(3,3,w-6,h-6,4,false,2)
   x.drawImage(keep,margin*3,31,(w-2*margin)*3,130,margin,31/3,w-2*margin,130/3)
  }
 }else{
  box(3,3,w-6,(id==='LD'?192:h)-6,(id==='1'||id==='LD')?4:Math.max(1,radius-3))
  if(id==='1'||id==='LD'){
   for(const [a,b,l,t,rev,s,id2] of (off===-1?[]:junction(id,values,off))){
    if(id2)mark(x,id2,a,b,l,t,rev?bg:'white')
    else if(!rev||rev===1){ink(rev?'black':'white');text(s,a+l/2,b+t/2,t,l)}
   }
   if(id==='LD'){
    ink();box(0,192,w,64,0,true);ink('#000000');box(4,201,w-8,47,6,false,2.4)
    x.beginPath();x.lineWidth=3;x.arc(25,224,15,0,Math.PI*2);x.fillStyle=bg;x.fill();ink('#EE2D2D');x.stroke()
    x.stroke(new Path2D('M14 213L36 235M36 213L14 235'))
    ink('#000000');text(off&2048?'':values[11],120,224,31,132)
    ink('#FF8700');box(206,202,173,45,4,true);ink('#000000');text('严管街路',293,224,31,164)
   }
  }else if(id==='F'){
   text('P',32,30,40,42,true);text(values[0],32,69,14,51)
   box(4,89,56,34,1,true);ink('black');text(values[1]+' m',32,106,16,48,true)
  }else if(id==='旅1'){
   text(values[0],70,41,38,108);text(values[1],161,41,38,56,true);text('km',212,50,18,38,true)
   await symbol('山',46,66,164,108)
  }else if(id==='旅2'){
   await symbol('塔',12,12,124,104)
   text(values[0],184,34,29,108)
   arrow(185,88,.55,values[1])
  }else{
   text(values[0],117,37,35,192)
   const a=values[2].split(' ')
   for(let j=0;j<a.length;j++)await symbol(a[j],15+j*51,70,47,47)
   arrow(199,92,.55,values[1])
  }
 }
 if(!args&&!aj){
  const clip=new Path2D()
  clip.roundRect(0,0,w,id==='LD'?192:h,id==='LD'?7:Math.min(10,radius))
  if(id==='LD')clip.roundRect(3,200,378,49,7)
  x.globalCompositeOperation='destination-in';x.fill(clip)
 }
 return C.toDataURL().split(',')[1]
}
