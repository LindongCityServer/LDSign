from PIL import Image,ImageDraw,ImageFont
from functools import lru_cache
from bus import ROOT
from pathlib import Path
import os,json,math,random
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
def render(name,cards):
    src=Image.open(ROOT/'bus/buspai_01.png').convert('RGB')
    orange,metal,blue,green,bar=[src.getpixel(p) for p in [(50,50),(420,180),(1570,1660),(1600,1910),(1260,1710)]]
    palette=[(0,0,0),metal,orange,blue,green,bar,(255,255,255),(12,43,91),(174,36,40),(51,44,41),(189,70,52),(99,106,113),(225,228,225),(45,119,184),(130,44,35),(22,112,81)]
    im=Image.new('P',(2048,2048))
    im.putpalette(bytes(v for c in palette for v in c))
    d=ImageDraw.Draw(im)
    for i in range(16):d.rectangle((i*32,2000,i*32+31,2047),i)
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
    py=dict(json.loads((ROOT/'glyphs.json').read_bytes()))
    slogans=random.Random(name).sample(MESSAGES,6)
    active=[c for c in cards if c]
    only_start=bool(active) and all(c[3] for c in active)
    py.update(dict(zip('〇㘵坂桦渚瀚玺','LING BU BAN HUA ZHU HAN XI'.split())))
    for side in range(2):
        X,Y=330*side,660
        group=[line.removesuffix('路') for line,seq,i,start,t in active if start==(bool(side) ^ only_start)]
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
        for j in range(1,6):
            box(14,163+j*26,302,1,14)
            box(14+j*50,163,1,156,14)
        for j,line in enumerate(group):
            col,row=divmod(j,3)
            x=88 if len(group)<=3 else 19+col*163
            y=166+row*51
            bg,fg=(15,6) if side or only_start else [(7,6),(12,13),(4,6)][row]
            box(x,y,129,46,bg,9)
            text(line,x+7,y+4,115,38,fg)
    for j in range(6):
        X,Y=j%3*330,j//3*330
        box(0,0,330,330,6,9,3)
        if j>=len(cards) or not cards[j]:
            for x in (12,161,167,316):box(x,15,2,300,14)
            for col,phrase in enumerate(slogans[j]):
                step=min(46,292//len(phrase))
                for row,c in enumerate(phrase):
                    text(c,220-col*152,(330-step*len(phrase))//2+row*step,41,step-6,7)
            continue
        line,seq,i,start,times=cards[j]
        box(10,9,104,58,7)
        text(line.removesuffix('路'),15,13,94,50,6)
        if i+1<len(seq):
            text('下',120,10,18,16,8)
            text('站',120,28,18,16,8)
            horizontal(seq[i+1],148,12,165,30,8)
        else:text('终 点',154,11,145,30,8)
        text(seq[0]+' → '+seq[-1],122,51,196,14,7)
        box(10,73,310,33,15)
        text('首末车时间',14,81,92,17,6)
        for k,stop in enumerate([seq[0],seq[-1]]):
            horizontal(stop,116,76+k*15,90,12,6)
            if k<len(times):text(str(times[k]),216,76+k*15,97,12,6)
            else:box(249,81+k*15,29,2,6)
        for x in (10,160,168,318):box(x,115,2,205,8)
        n=math.ceil(len(seq)/2)
        for k,stop in enumerate(seq):
            col,row=divmod(k,n)
            pitch=min(24,202/n)
            height=max(1,int(pitch)-1)
            count=n if not col else len(seq)-n
            offset=round(row*(202-height)/(count-1)) if count>1 else (202-height)//2
            horizontal(stop,14+col*158,116+offset,144,height,8 if k==i else 7)
    # Transparent, steel, vermilion, blue, green, paper, navy, dark border.
    lut=[0,1,2,3,4,4,5,6,2,7,2,1,5,3,7,4]
    out=im.point(lut+[0]*240)
    out.putpalette(bytes(v for i in [0,1,10,3,15,6,7,9] for v in palette[i]))
    return out
