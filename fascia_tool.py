"""Offline LDSign postprocessor. Call after fascia.inject, before redstone changes."""
from io import BytesIO
import json
from PIL import Image

ITEM='ldsy:bus_fascia'
STOP='ldsy:bus0_0'
GROUP='ldsy:bus_signs'
ICON='ldsy_bus_fascia'
NAME='item.'+ITEM+'.name'
CAT='item_catalog/crafting_item_catalog.json'
SHEET='textures/item_texture.json'
PNG='textures/items/bus_fascia.png'
SCRIPT='scripts/fascia.js'
LANG={'zh_CN':('临东公交','公交镂空门头'),'en_US':('Lindong Bus','Bus Fascia (Openwork)')}

def encode(value):
    return json.dumps(value,ensure_ascii=False,separators=(',',':')).encode()

def icon(rp):
    # Reuse the installed logo, lettering and support strips, not a generic paper item.
    def load(stem):
        return Image.open(BytesIO(rp['textures/blocks/'+stem+'.png'])).convert('RGBA')
    sign=load('ldfh')
    bars=load('ldfg')
    if sign.size!=(728,156) or bars.size!=(64,256):
        raise ValueError('Recheck LDSign fascia texture layout')
    im=Image.new('RGBA',(64,64))
    nearest=Image.Resampling.NEAREST
    for x in (1,21,41,61):
        im.alpha_composite(bars.crop((4,0,14,256)).resize((2,32),nearest),(x,16))
    strip=bars.crop((0,0,4,256)).resize((62,32),nearest)
    im.alpha_composite(strip,(1,16))
    # The narrow inventory square needs a bigger logo than the in-world 7:2 sign.
    im.alpha_composite(sign.crop((0,0,194,156)).resize((17,18),nearest),(2,23))
    im.alpha_composite(sign.crop((231,0,728,156)).resize((42,18),nearest),(20,23))
    out=BytesIO()
    im.quantize(colors=32,method=Image.Quantize.FASTOCTREE,dither=Image.Dither.NONE).save(out,'PNG',optimize=True)
    return out.getvalue()

HOOK=r"""const fasciaTool='ldsy:bus_fascia'
const fasciaDenied='放置或编辑公交门头需要 ldsign.edit 权限，请联系管理员。'
function fasciaIssue(p,b,type){
 if(!p.hasTag('ldsign.edit'))return fasciaDenied
 if(!b.isValid||p.dimension.id!==b.dimension.id||b.isAir||b.typeId!==type)
  return '墙面已变化，请重新点选。'
 if(Math.hypot(p.location.x-b.x,p.location.y-b.y,p.location.z-b.z)>10)
  return '请靠近门头后重试。'
}
world.beforeEvents.playerInteractWithBlock.subscribe(e=>{
 const p=e.player,b=e.block,held=e.itemStack?.typeId,existing=isTile(b)
 const tool=held===fasciaTool,paper=held==='minecraft:paper'&&p.isSneaking
 if(!existing&&!tool&&!paper)return
 // Other LDSign blocks own their own editors even if event callbacks run in reverse.
 if(e.cancel||!existing&&b.typeId.startsWith('ldsy:'))return
 const d=['North','West','South','East'].indexOf(e.blockFace)
 e.cancel=true
 if(e.isFirstEvent===false||active.has(p.id))return
 const pid=p.id,type=b.typeId,permitted=p.hasTag('ldsign.edit')
 active.add(pid)
 system.run(async()=>{
  try{
   if(!p.isValid)return
   const issue=permitted?fasciaIssue(p,b,type):fasciaDenied
   if(issue){p.sendMessage(issue);return}
   if(!existing&&d<0){p.sendMessage('请点墙的侧面作为左下角，向右、向上留出至少 7 × 2 格。');return}
   await edit(p,b,d,existing)
  }catch(err){if(p.isValid)p.sendMessage(String(err))}
  finally{active.delete(pid)}
 })
})
"""

def script(raw):
    s=raw.decode('utf-8-sig').replace('\r\n','\n')
    if "const fasciaTool='ldsy:bus_fascia'" in s:return raw
    marker='world.beforeEvents.playerInteractWithBlock.subscribe(e=>{'
    if s.count(marker)!=1 or not s.rstrip().endswith('})'):
        raise ValueError('Unexpected fascia interaction layout')
    before,tail=s.split(marker)
    if 'minecraft:paper' not in tail or tail.count('.subscribe('):
        raise ValueError('Unexpected extra fascia handler')
    start='async function edit(p,b,d,existing){'
    if before.count(start)!=1:raise ValueError('Expected fascia editor')
    before=before.replace(start,start+'\n const wallType=b.typeId')
    guard="""  if(!p.hasTag('ldsign.edit')||p.dimension.id!==b.dimension.id||!b.isValid||b.isAir||
     Math.hypot(p.location.x-b.x,p.location.y-b.y,p.location.z-b.z)>10)return"""
    if before.count(guard)!=1:raise ValueError('Expected fascia commit guard')
    before=before.replace(guard,"""  if(!p.isValid)return
  const problem=fasciaIssue(p,b,wallType)
  if(problem){info.setData(problem);p.sendMessage(problem);return}""")
    return (before+HOOK).encode()

def apply(bp,rp):
    """Update dict[str,bytes] in place. Both use paths relative to each pack."""
    cat=json.loads(bp[CAT])
    section,=[c for c in cat['minecraft:crafting_items_catalog']['categories'] if c['category_name']=='construction']
    groups=section['groups']
    road,=[g for g in groups if g.get('group_identifier',{}).get('name')=='ldsy:signs']
    bus=next((g for g in groups if g.get('group_identifier',{}).get('name')==GROUP),None)
    if not bus:
        if STOP not in road['items']:raise ValueError('Expected existing bus stop in LDSign group')
        bus={'group_identifier':{'icon':ITEM,'name':GROUP},'items':[]}
        groups.insert(groups.index(road)+1,bus)
    if STOP in road['items']:road['items'].remove(STOP)
    bus['group_identifier']['icon']=ITEM
    bus['items']=[ITEM,STOP]+[k for k in bus['items'] if k not in (ITEM,STOP)]
    for k in [ITEM,STOP]:
        if sum(g.get('items',[]).count(k) for g in groups)!=1:
            raise ValueError('Duplicate bus catalog member '+k)
    stop=json.loads(bp['blocks/bus0_0.json'])
    menu=dict(category='construction',group=GROUP)
    stop['minecraft:block']['description']['menu_category']=menu
    item={'format_version':'1.26.60','minecraft:item':{
          'description':{'identifier':ITEM,'menu_category':menu},
          'components':{'minecraft:icon':ICON,'minecraft:display_name':{'value':NAME},'minecraft:max_stack_size':1}}}
    atlas=json.loads(rp[SHEET])
    atlas['texture_data'][ICON]={'textures':PNG[:-4]}
    out={SHEET:encode(atlas),PNG:icon(rp)}
    for lang,(title,label) in LANG.items():
        path='texts/'+lang+'.lang'
        lines=[line for line in rp[path].decode('utf-8-sig').splitlines() if line.partition('=')[0] not in (GROUP,NAME)]
        out[path]=('\n'.join(lines+[GROUP+'='+title,NAME+'='+label])+'\n').encode()
    bp.update({CAT:encode(cat),'blocks/bus0_0.json':encode(stop),'items/bus_fascia.json':encode(item),SCRIPT:script(bp[SCRIPT])})
    rp.update(out)
