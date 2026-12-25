import {readFileSync,writeFileSync} from 'node:fs'
import {compose} from './compose.js'
const rows=JSON.parse(readFileSync('order.json'))
const next=rows.map(([name,old,axis],i)=>{
 if(i>=160)return rows[i]
 const py=compose(name).py
 if(!py||py.length>32)throw Error(name)
 if(old!==py)console.log(i,name,old,py)
 return [name,py,axis]
})
writeFileSync('dist/next.json',JSON.stringify(next))
