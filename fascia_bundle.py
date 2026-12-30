import json,re
def apply(files):
    import fascia_tool,fascia_surface,fascia_power
    bp,rp=[{k[3:]:v for k,v in files.items() if k.startswith(tag+'/')} for tag in ('BP','RP')]
    fascia_surface.apply(bp,rp)
    fascia_tool.apply(bp,rp)
    if b'ldsy:fascia_power' not in bp['scripts/fascia.js']:
        fascia_power.apply(bp,rp)
    else:
        for name,data in list(bp.items()):
            if not re.fullmatch('blocks/fascia[0-9]+.json',name):continue
            doc=json.loads(data)
            b=doc['minecraft:block']
            if 'ldsy:lit' not in b['description']['states']:
                fascia_power._lit(b)
                bp[name]=json.dumps(doc,ensure_ascii=False,separators=(',',':')).encode()
    for tag,g in [('BP',bp),('RP',rp)]:
        files.update({tag+'/'+k:v for k,v in g.items()})
