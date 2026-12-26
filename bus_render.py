from PIL import Image,ImageDraw,ImageFont
from functools import lru_cache
from bus import ROOT
from pathlib import Path
import os,json,math,random,re
MESSAGES=[
 ('发展公交事业','方便市民出行'),('请尊老爱幼','按次序上车'),
 ('爱护公交站务设施','讲文明懂礼貌'),('改善市民乘车环境','促进公交事业发展'),
 ('车停稳再上车','先下车后上车'),('文明乘公交','温暖一座城'),
 ('雪天路面滑','上下车慢行'),('排队有秩序','乘车讲文明'),
 ('候车请站稳','莫把车道占'),('车厢多礼让','出行更顺畅'),
 ('爱护站牌设施','共建美好家园'),('下车带好物品','过街请走横道')]

def font_path():
    return Path(os.environ.get('LDSIGN_CN',ROOT.parent/'MCP/ldpass-release/apps/web/public/fonts/HARMONYOS_SANS_SC_BOLD.TTF'))
@lru_cache(None)
def font():
    return ImageFont.truetype(str(font_path()),80)
@lru_cache(2048)
def mask(s):
    f=font()
    x,y,r,b=f.getbbox(s)
    a=Image.new('1',(max(1,r-x),max(1,b-y)))
    ImageDraw.Draw(a).text((-x,-y),s,font=f,fill=1)
    return a

COLORS=[(0,0,0),(229,228,218),(183,45,48),(16,51,128),(15,125,87),(255,255,255),(13,40,82),(48,49,52)]
PAPER,RED,BLUE,GREEN,WHITE,NAVY,EDGE=range(1,8)

def canvas(w,h,color=PAPER):
    im=Image.new('P',(w,h),color)
    im.putpalette(bytes(v for rgb in COLORS for v in rgb))
    return im

@lru_cache(1536)
def glyph(s,w,h):
    a=mask(s)
    return a.convert('L').resize((w,h),Image.Resampling.LANCZOS).point([255 if i>=123 else 0 for i in range(256)],'1')

def put(im,s,x,y,w,h,c):
    if s and w>0 and h>0:im.paste(c,(x,y,x+w,y+h),glyph(s,w,h))

def spread(im,s,x,y,w,h,c):
    groups=re.findall(r'\d+|.',s)
    if not groups:return
    units=[len(t)*.6 if t.isdigit() else 1 for t in groups]
    size=min(h,(w-max(0,len(groups)-1))/sum(units))
    gap=(w-size*sum(units))/max(1,len(groups)-1)
    if len(groups)==1:x+=(w-size*units[0])/2
    for t,u in zip(groups,units):
        width=max(1,round(size*u))
        if t=='·':
            r=max(1,h//9)
            cx,cy=round(x+width/2),y+h//2
            ImageDraw.Draw(im).ellipse((cx-r,cy-r,cx+r,cy+r),c)
        else:put(im,t,round(x),y,width,h,c)
        x+=size*u+gap

def price(raw):
    digits='零壹贰叁肆伍陆柒捌玖'
    def amount(m):
        n=int(m[1])
        whole=''.join((digits[int(d)]+unit if d!='0' else '零') for d,unit in zip(str(n),'仟佰拾元'[-len(str(n)):]))
        whole=re.sub('零+','零',whole).rstrip('零')
        if not whole.endswith('元'):whole=(whole or '零')+'元'
        frac=''.join(digits[int(d)]+u for d,u in zip(m[2] or '','角分') if d!='0')
        return whole+frac
    return '票价'+re.sub(r'(?<![\d.])(\d{1,4})(?:\.(\d{1,2}))?(?:元|$)',amount,str(raw)) if raw!='' and raw is not None else ''

def number(line):
    label=line.removesuffix("路")
    scale=1 if label.isdigit() and len(label)<=4 else 2
    im=canvas(64*scale,48)
    d=ImageDraw.Draw(im)
    d.line([(5*scale,47),(5*scale,6),(64*scale-1,6)],EDGE,scale)
    d.rectangle((8*scale,9,63*scale-1,47),BLUE)
    put(im,label,10*scale,11,51*scale,35,WHITE)
    return im

def destination(nxt):
    im=canvas(256,76)
    ImageDraw.Draw(im).line([(0,9),(245,9),(245,75)],EDGE,2)
    if nxt:
        put(im,'下',4,15,19,18,RED)
        put(im,'站',4,34,19,18,RED)
        spread(im,nxt,33,16,203,35,RED)
    else:spread(im,'终点',76,16,98,35,RED)
    return im

def service(a,b,times,hours,fare):
    im=canvas(384,68)
    d=ImageDraw.Draw(im)
    for x in (11,373):d.line((x,0,x,67),EDGE,2)
    label=price(fare)
    rows=[label] if len(label)<=8 else [label[:(len(label)+1)//2],label[(len(label)+1)//2:]]
    for i,row in enumerate(rows):
        w=min(114,16*len(row))
        put(im,row,76-w//2,3+i*11,w,17 if len(rows)==1 else 10,NAVY)
    size=min(17,209//max(1,len(a)+len(b)))
    left=round(209*len(a)/(len(a)+len(b)))
    y=12-size//2
    spread(im,a,139,y,left,size,NAVY)
    spread(im,b,158+left,y,209-left,size,NAVY)
    x=141+left
    d.rectangle((x,11,x+9,13),RED)
    d.polygon([(x+9,7),(x+15,12),(x+9,17)],RED)
    d.rectangle((17,25,367,64),GREEN)
    put(im,'首末车时间：',21,32,118,26,WHITE)
    def fmt(s):return re.sub(r'\b0(\d):',r'\1:',s.replace('-','—'))
    if any(t and t!='—' for t in times) or not hours:
        for i,s in enumerate((a,b)):
            y=28+i*18
            spread(im,s,145,y,99,15,WHITE)
            t=times[i] if i<len(times) else ''
            if t and t!='—':put(im,fmt(t),252,y,109,15,WHITE)
            else:d.rectangle((295,y+7,318,y+8),WHITE)
    else:
        put(im,'全线',157,36,47,17,WHITE)
        put(im,fmt(hours),217,36,139,17,WHITE)
    return im

def station_box(i,total):
    rows=(total+1)//2
    col,row=divmod(i,rows)
    # Equal 9px gutters on both sides, common baselines for both columns.
    height=max(1,min(13,229//rows-2))
    gap=(231-height*rows)/(rows+1)
    y=8+round(gap+row*(height+gap))
    x=33+col*172
    return x,y,x+147,y+height

def stops(seq):
    im=canvas(384,256)
    d=ImageDraw.Draw(im)
    d.line([(11,0),(11,245),(373,245),(373,0)],EDGE,2)
    for x in (19,361):
        d.rectangle((x,8,x+4,238),RED)
        for y in range(29,222,10):d.ellipse((x+1,y,x+3,y+2),WHITE)
    for x in (189,194):d.rectangle((x,8,x+1,238),RED)
    for i,s in enumerate(seq):
        x,y,r,b=station_box(i,len(seq))
        spread(im,s,x,y,r-x,b-y,NAVY)
    return im

def marked(base,i,total):
    box=station_box(i,total)
    im=base.copy()
    lut=list(range(256))
    lut[NAVY]=RED
    im.paste(base.crop(box).point(lut),box)
    return im

def slogan(pair):
    im=canvas(384,400)
    d=ImageDraw.Draw(im)
    d.rectangle((11,9,374,389),outline=EDGE,width=2)
    for x in (20,189,194,363):d.rectangle((x,19,x+2,379),RED)
    for col,phrase in enumerate(pair):
        step=min(55,345//len(phrase))
        for row,c in enumerate(phrase):
            put(im,c,255-col*172,(400-step*len(phrase))//2+row*step,46,step-6,NAVY)
    return [im.crop(box).resize(size,0) for box,size in zip(
        [(0,0,134,76),(134,0,384,76),(0,76,384,144),(0,144,384,400)],
        [(64,48),(256,76),(384,68),(384,256)])]

class Renderer:
    def __init__(self,store):
        self.store=store
        self.keys={}
        self.base=lru_cache(64)(stops)

    def part(self,fn,*args):
        key=(fn,args)
        if key not in self.keys:self.keys[key]=self.store(fn(*args))
        return self.keys[key]

    def panels(self,name,cards):
        pairs=random.Random(name).sample(MESSAGES,6)
        result=[]
        for j in range(6):
            if j>=len(cards) or not cards[j]:
                key=('blank',pairs[j])
                if key not in self.keys:self.keys[key]=[self.store(im) for im in slogan(pairs[j])]
                result.extend(self.keys[key])
                continue
            line,seq,i,start,times,*details=cards[j]
            hours,fare=(details+['',''])[:2]
            result.extend([self.part(number,line),
                self.part(destination,seq[i+1] if i+1<len(seq) else ''),
                self.part(service,seq[0],seq[-1],tuple(times),hours,fare),
                self.part(self.listing,tuple(seq),i)])
        active=[c for c in cards if c]
        for flag in sorted({c[3] for c in active} or {False}):
            group=tuple(c[0].removesuffix('路') for c in active if c[3]==flag)
            result.append(self.part(header,name,group))
        return result

    def listing(self,seq,i):
        return marked(self.base(seq),i,len(seq))

    def close(self):
        self.keys.clear()
        self.base.cache_clear()
        glyph.cache_clear()
        mask.cache_clear()
        font.cache_clear()
        romanization.cache_clear()


@lru_cache(1)
def romanization():
    py=dict(json.loads((ROOT/'glyphs.json').read_bytes()))
    py.update(dict(zip('〇㘵坂桦渚瀚玺','LING BU BAN HUA ZHU HAN XI'.split())))
    return py

def header(name,group):
    X=Y=0
    py=romanization()
    im=Image.new('P',(660,660))
    d=ImageDraw.Draw(im)
    def box(x,y,w,h,c,edge=None,width=1):
        d.rectangle(((X+x)*2,(Y+y)*2,(X+x+w)*2-1,(Y+y+h)*2-1),c,edge,width*2)
    def text(s,x,y,w,h,c,angle=0):
        if not s:return
        a=mask(s).resize((max(1,2*w),max(1,2*h)),Image.Resampling.NEAREST)
        if angle:a=a.rotate(angle,expand=True)
        im.paste(c,(2*(X+x),2*(Y+y),2*(X+x)+a.width,2*(Y+y)+a.height),a)
    def horizontal(s,x,y,w,h,c):
        pitch=w/len(s)
        width=min(h+1,max(1,int(pitch*.92)))
        for j,ch in enumerate(s):
            cx=x+(w//2 if len(s)==1 else width//2+round(j*(w-width)/(len(s)-1)))
            if ch=='·':
                size=max(1,min(width,h)//4)
                box(cx-size//2,y+h//2,size,size,c)
            else:text(ch,cx-width//2,y,width,h,c)
    d.ellipse((2*X+2,2*Y,2*X+656,2*Y+370),10)
    box(1,89,328,241,10)
    for j,(x,y,a) in enumerate([(48,35,30),(111,20,11),(179,20,-11),(242,35,-30)]):
        text('公交车站'[j],x,y,35,29,6,a)
    text('BUS STOP',121,59,88,11,6)
    box(14,80,302,76,6,7,2)
    if name:
        w=278
        horizontal(name,(330-w)//2,90,w,37,7)
        roman=' '.join(py.get(c,c if c.isascii() else '') for c in name)
        w=min(270,len(roman)*8)
        text(roman,(330-w)//2,133,w,14,7)
    box(14,163,302,156,10,14,2)
    for j in range(6):
        line=group[j] if j<len(group) else ""
        col,row=divmod(j,3)
        x=19+col*163
        y=166+row*51
        bg,fg=[(7,6),(12,13),(4,6)][row]
        box(x,y,129,46,bg,9)
        text(line,x+7,y+4,115,38,fg)

    lut=[0,1,2,3,4,4,5,6,2,7,2,1,5,3,7,4]
    out=im.point(lut+[0]*240).resize((256,256),0)
    out.putpalette(bytes(v for rgb in COLORS for v in rgb))
    return out
