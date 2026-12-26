// Build from SignGenerator 31cc5e8fe735f231e14ee2a8a1aee7cdabe629d9 (AGPL-3.0).
const path=require('path'),fs=require('fs')
const root=path.resolve(process.env.SIGNGEN_SRC||'../SignGenerator-main/src')
require('esbuild').build({entryPoints:['entry.tsx'],outfile:'render.js',jsx:'automatic',bundle:true,minify:true,
 define:{'process.env.NODE_ENV':'"production"','process.env.NEXT_PUBLIC_BASE_PATH':'""'},
 nodePaths:[path.resolve('node_modules')],alias:{'@':root},
 plugins:[{name:'gb-fonts',setup(build){
  build.onLoad({filter:/\.tsx$/},({path:file})=>{
   const p=path.relative(root,file).replaceAll('\\','/')
   if(!p.startsWith('signs/'))return
   let s=fs.readFileSync(file,'utf8')
   if(p==='signs/shared/svg-text.tsx')s=s.replace('path: glyph.path.toSVG(),','path: glyph.path.toSVG(), sourceChar:char, sourceFace:font.postscriptName,').replace('d={path}', 'd={path} data-char={layout.glyphs[index].sourceChar} data-face={layout.glyphs[index].sourceFace}')
   // GB 5768.2-2022, B.1.2–4. Keep shield and badge metrics independent of ordinary Latin.
   if(p==='signs/gb/kit.tsx')s=s.replace("latin: useFont('b')","latin: useFont('a'), badge: useFont('b')")
   if(/\/(exits\/_shared|general\/exit-number|guidance\/exit|interchange\/_gb-shared)\.tsx$/.test(p))s=s.replaceAll('fonts.latin','fonts.badge')
   s=s.replaceAll('fontLatin={fonts.latin}','fontLatin={fonts.badge}')
   if(/(destination-distance|urban-road-name)\.tsx$/.test(p))s=s.replaceAll("useFont('b')","useFont('a')")
   if(p.endsWith('/intersection-guidance.tsx'))s=s.replaceAll("useFont('b')","useFont('c')")
   return {contents:s,loader:'tsx'}
  })
 }}]}).catch(()=>process.exitCode=1)

