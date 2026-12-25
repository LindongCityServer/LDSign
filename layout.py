"""Rasterize the two faces of the YCT road-direction SVG in a local browser."""
import json,os,re,base64
from html import escape
from pathlib import Path
from contextlib import contextmanager
D=Path(__file__).parent/'yct'
fields={f['key']:f for f in json.loads((D/'template.json').read_bytes())['fields']}
source=(D/'road.svg').read_text('utf8').split('>',1)[1].split('</svg>')[0]
# Extend only the colored band. Keep the original text anchors and baseline.
source=source.replace('x="4" y="68" width="248" height="40"', 'x="0" y="64" width="256" height="44"')
# Center both direction markers in the borderless 44px band.
source=source.replace('<path d=', '<path transform="translate(0 -2)" d=').replace('y="92"', 'y="90"')
# Share the subtitle style, including its baseline, on both compass labels.
subtitle=re.search(r'<text [^>]+>{{roadNamePinyin}}',source)[0]
def compass_style(match):
    tag=match[0]
    for key in ('y','font-family','font-size','font-weight'):
        attr=key+'="[^"]+"'
        tag=re.sub(attr,re.search(attr,subtitle)[0],tag)
    return tag
source=re.sub(r'<text [^>]+>(?={{select.directionMode.(?:left|right)Code}})',compass_style,source)

def dim(value):
    return '#'+''.join(f'{round(int(value[i:i+2],16)*.92):02x}' for i in (1,3,5))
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
    name,en,a=row[:3]
    end=row[3] if len(row)>3 else ''
    arrow='dual_arrow'
    if end:
        left,right=mode.split('_')
        if end not in (left[0],right[0]):raise ValueError(row)
        arrow='left_circle_right_arrow' if end==left[0] else 'left_arrow_right_circle'
    color=fields['signColor']['options'][2 if a.startswith('b') else int(a=='n')]['value']
    v=dict(roadName=name,roadNamePinyin=en,signColor=dim(color))
    for k,val in [('directionMode',mode),('arrowMode',arrow)]:
        for tag,value in fields[k]['selectVariableValues'][val].items():v['select.'+k+'.'+tag]=value
    for k in ['roadName','roadNamePinyin']:
        v['fit.'+k+'.letterSpacing'],v['fit.'+k+'.scaleX']=fit(v[k],k)
    # Cancel only the extra tracking between consecutive digits.
    template=source
    gap=v['fit.roadName.letterSpacing']
    if gap and re.search('[0-9]{2}',name):
        dx=' '.join(str(-gap) if i and name[i-1] in '0123456789' and c in '0123456789' else '0' for i,c in enumerate(name))
        template=template.replace('>{{roadName}}</text>',f' dx="{dx}">{{{{roadName}}}}</text>')
    return re.sub(r'{{(.*?)}}',lambda m:escape(str(v[m[1]])),template.replace("#ffffff",dim("#ffffff")))

@contextmanager
def renderer(scale=4):
    from playwright.sync_api import sync_playwright
    font=base64.b64encode(Path(os.environ['LDSIGN_CN']).read_bytes()).decode()
    with sync_playwright() as pw:
        b=pw.chromium.launch(channel='msedge',headless=True)
        page=b.new_page(viewport={'width':256,'height':136},device_scale_factor=scale)
        page.set_content("<style>@font-face{font-family:'HarmonyOS Sans SC';font-weight:700;src:url(data:font/ttf;base64,"+font+")}body{margin:0}</style><svg width='256' height='136'></svg>")
        page.evaluate("async()=>{if(!(await document.fonts.load('700 30px \"HarmonyOS Sans SC\"')).length)throw Error('font')}")
        def render(row,path):
            front,back=('south_north','north_south') if row[2].endswith('n') else ('east_west','west_east')
            svg='<g transform="translate(0 -64)">'+face(row,front)+'</g>'+face(row,back)
            svg+=''.join(f'<rect x="{32*i}" y="128" width="32" height="8" fill="#{c}"/>' for i,c in enumerate('606060 909498 b1b7bd d7dbdd 9e6f11 ebB522 59616c ebebeb'.split()))
            page.evaluate('(s)=>document.querySelector("svg").innerHTML=s',svg)
            from palette import sign_png
            from io import BytesIO
            from PIL import Image
            # Measure actual ink without direction markers or trailing tracking.
            # Move the SVG before rasterizing, keeping subpixel placement.
            page.add_style_tag(content="body{background:black}svg > :not(text[transform]){visibility:hidden}text[transform]{fill:white}").evaluate("(e)=>e.id='ink-mask'")
            mask=Image.open(BytesIO(page.screenshot())).convert('L').point(lambda v:255 if v>=128 else 0)
            offsets=[]
            for top,bottom in [(64,108),(108,128)]:
                bounds=mask.crop((0,top*scale,256*scale,bottom*scale)).getbbox()
                offsets.append(128-(bounds[0]+bounds[2])/(2*scale) if bounds else 0)
            page.evaluate("""offsets=>{
                document.getElementById('ink-mask').remove();
                document.querySelectorAll('text[transform]').forEach((t,i)=>{
                    t.setAttribute('transform','translate('+offsets[i%2]+' 0) '+t.getAttribute('transform'));
                });
            }""",offsets)
            raw=page.screenshot()
            if scale!=1:
                src=Image.open(BytesIO(raw)).convert('RGB')
                assert src.size==(256*scale,136*scale)
                out=Image.new('RGB',(256,136))
                for y,h in [(0,64),(64,64),(128,8)]:
                    region=src.crop((0,y*scale,256*scale,(y+h)*scale))
                    out.paste(region.resize((256,h),Image.Resampling.LANCZOS if h==64 else Image.Resampling.NEAREST),(0,y))
                buf=BytesIO()
                out.save(buf,'PNG')
                raw=buf.getvalue()
            path.write_bytes(sign_png(raw))
        yield render
        b.close()
