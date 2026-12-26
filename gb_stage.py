"""Create an isolated deployment candidate, without writing to the source index."""
import json,sys,shutil,argparse
from pathlib import Path
import gb_pack as g
from gb_render import MENU,validate
from gb_studio import paint
from bus import encode
import pack

def rename(row,old,new):
    # Do not edit route numbers, visibility, colour, layout or enumerated options.
    result=json.loads(encode(row))
    if row[0]=='5':return result
    fields=MENU[row[0]][3]
    for j,value in enumerate(row[1]):
        if j<len(fields) and (len(fields[j])>2 or any(x in fields[j][0] for x in ('编号','距离','单位','速度','车道数'))):continue
        if value==old:result[1][j]=new
    if len(row)==7:
        for j in (3,7,11):
            if j<len(row[6]) and row[6][j]==old:result[6][j]=new
    if len(row)==8 and row[7].get('back'):
        for j in (0,1):
            if row[7]['back'][j]==old:result[7]['back'][j]=new
    return validate(result)

def stage(out,designs,replace):
    source=g.CACHE.resolve()
    if out.exists() or out.resolve().is_relative_to(source):raise ValueError('Choose a new output directory outside dist/gb')
    history=g.load()
    active,rev=g.current(history)
    changes={}
    if replace:
        if not all(replace):raise ValueError('empty search or replacement')
        for j in active:
            r=history[j][0];v=rename(r,*replace)
            if v!=r:changes[j]=v
        if not changes:raise ValueError('No active exact matches')
    add=[validate(v) for v in designs]
    if any(len(v)!=8 for v in add):raise ValueError('Only studio rows can be pinned')
    rows=[changes.get(j,item[0]) for j,item in enumerate(history)]+add
    if len(set(map(encode,rows)))!=len(rows):raise ValueError('Collision with existing address')
    if not changes and not add:raise ValueError('No changes')
    out.mkdir(parents=True)
    g.CACHE=out/'gb';g.INDEX=g.CACHE/'index.json'
    shutil.copytree(source,g.CACHE)
    proposed=[[r,None if j in changes else history[j][1]] for j,r in enumerate(rows[:len(history)])]
    for j in changes:proposed[j][1]='missing'
    g.INDEX.write_bytes(encode(proposed))
    g.compile_rows(add,set(active))
    now=g.load()
    assert len(now)==len(rows) and all(r==now[j][0] for j,r in enumerate(rows))
    assert list(g.offsets(now[:len(history)]))==list(g.offsets(history))
    state=dict(active=active+list(range(len(history),len(now))),count=len(now),revision=rev+max(1,len(add)))
    (g.CACHE/'active.json').write_bytes(encode(state))
    for j,r in enumerate(add):
        (out/f'front-{j}.png').write_bytes(paint(r))
        if r[7].get('back'):(out/f'back-{j}.png').write_bytes(paint(r,True))
    pack.build(out)
    (out/'changes.json').write_bytes(encode(dict(changed=sorted(changes),added=len(add),revision=state['revision'])))
    print('staged',out,'changed',len(changes),'added',len(add))

if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('out',type=Path)
    a.add_argument('--designs',type=Path)
    a.add_argument('--replace',nargs=2)
    args=a.parse_args()
    stage(args.out,json.loads(args.designs.read_bytes()) if args.designs else [],args.replace)
