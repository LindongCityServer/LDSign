"""Rasterize the two faces of the YCT road-direction SVG in a local browser."""
import json,os,re,base64
from html import escape
from pathlib import Path
from contextlib import contextmanager
D=Path(__file__).parent/'yct'
fields={f['key']:f for f in json.loads((D/'template.json').read_bytes())['fields']}
source=(D/'road.svg').read_text('utf8').split('>',1)[1].split('</svg>')[0]
def advance(c):
    n=ord(c)
    if c.isspace():return .34
    if 11904<=n<=40959 or 63744<=n<=64255 or 65281<=n<=65376 or 65504<=n<=65510:return 1
    if c in ',.;:!?':return .38
    return .62 if c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789' else .56

def fit(text,key):
    f=fields[key]['textFit']
    w=sum(map(advance,text))*f['fontSize']
    limit=f['maxWidth']
    gap=min(f['maxLetterSpacing'],max(0,limit-w)/max(1,len(text)-1)) if len(text)>1 else 0
    return int(gap*1000+.5)/1000,int(min(1,limit/(w or 1))*1000+.5)/1000

def face(row,mode):
    name,en,a=row
    color=fields['signColor']['options'][2 if a.startswith('b') else int(a=='n')]['value']
    v=dict(roadName=name,roadNamePinyin=en,signColor=color)
    for k,val in [('directionMode',mode),('arrowMode','dual_arrow')]:
        for tag,value in fields[k]['selectVariableValues'][val].items():v['select.'+k+'.'+tag]=value
    for k in ['roadName','roadNamePinyin']:
        v['fit.'+k+'.letterSpacing'],v['fit.'+k+'.scaleX']=fit(v[k],k)
    return re.sub(r'{{(.*?)}}',lambda m:escape(str(v[m[1]])),source)

@contextmanager
def renderer():
    from playwright.sync_api import sync_playwright
    font=base64.b64encode(Path(os.environ['LDSIGN_CN']).read_bytes()).decode()
    with sync_playwright() as pw:
        b=pw.chromium.launch(channel='msedge',headless=True)
        page=b.new_page(viewport={'width':256,'height':136})
        page.set_content("<style>@font-face{font-family:'HarmonyOS Sans SC';font-weight:700;src:url(data:font/ttf;base64,"+font+")}body{margin:0}</style><svg width='256' height='136'></svg>")
        page.evaluate("async()=>{if(!(await document.fonts.load('700 30px \"HarmonyOS Sans SC\"')).length)throw Error('font')}")
        def render(row,path):
            front,back=('south_north','north_south') if row[2].endswith('n') else ('east_west','west_east')
            svg='<g transform="translate(0 -64)">'+face(row,front)+'</g>'+face(row,back)
            svg+=''.join(f'<rect x="{32*i}" y="128" width="32" height="8" fill="#{c}"/>' for i,c in enumerate('414851 858e97 c1c7cd eaeef0 ac7912 ffc625 616975 ffffff'.split()))
            page.evaluate('(s)=>document.querySelector("svg").innerHTML=s',svg)
            from palette import indexed
            path.write_bytes(indexed(page.screenshot()))
        yield render
        b.close()
