"""Incremental, append-only pending sign compiler. Run before pack.py."""
import json, re, os, sys
from pathlib import Path
from urllib.parse import unquote
ROOT=Path(__file__).resolve().parent
T=ROOT/'assets/RP/textures/blocks'
ORDER=ROOT/'order.json'
COLORS=['#004796','#1E892C','#5D390B','#5D390B']
AXES=['e','n','be','bn']
ABC=" ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-'&/"

from layout import renderer
def append(rows):
    data=json.loads(ORDER.read_bytes())
    known=set(map(tuple,data))
    pending=[]
    for row in rows:
        if len(row) not in (3,4):continue
        name,en,axis=row[:3]
        if len(row)==4 and row[3] not in (('s','n') if axis.endswith('n') else ('w','e')):continue
        if tuple(row) in known or axis not in AXES:continue
        if not all(s.strip() and len(s.encode('utf-16-le'))<=limit*2 and not re.search(r'[\x00-\x1f]',s) for s,limit in [(name,24),(en,32)]):continue
        known.add(tuple(row))
        pending.append(row)
    if pending:
        with renderer() as render:
            for row in pending:
                path=T/f'ldy_{len(data)}.png'
                tmp=path.with_suffix('.tmp')
                render(row,tmp)
                tmp.replace(path)
                data.append(row)
        tmp=ORDER.with_suffix('.tmp')
        tmp.write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
        tmp.replace(ORDER)
    return len(pending)

def requests(log):
    for line in log:
        match=re.search(r'\[Scripting\].*?LDSIGN_QUEUE (%5B\S+?%22%5D)',line)
        if match:
            try:
                row=json.loads(unquote(match[1]))
                if isinstance(row,list) and len(row) in (3,4) and all(isinstance(v,str) for v in row):yield row
            except ValueError:pass

if __name__=='__main__':
    with open(sys.argv[1],encoding='utf8',errors='replace') as f:print(append(requests(f)))
