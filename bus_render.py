from PIL import Image,ImageDraw,ImageFont
from functools import lru_cache
from bus import ROOT
from pathlib import Path
import os,json,math,re
MESSAGES=[
 ('发展公交事业','方便市民出行'),('请尊老爱幼','按次序上车'),
 ('爱护公交站务设施','讲文明 懂礼貌'),('改善市民乘车环境','促进公交事业发展'),
 ('爱护站牌设施','共建美好家园'),('热爱祖国 服务乘客','贡献社会 发展公交')]
# Three slots per side. Match blank layers across poles for shared block IDs.
BLANK_PAIRS=tuple(MESSAGES)

def font_path():
    return Path(os.environ.get('LDSIGN_CN',ROOT.parent/'MCP/ldpass-release/apps/web/public/fonts/HARMONYOS_SANS_SC_BOLD.TTF'))
@lru_cache(None)
def font():
    return ImageFont.truetype(str(font_path()),80)
@lru_cache(2048)
def mask(s):
    if s=='一':
        a=Image.new('1',(80,80))
        ImageDraw.Draw(a).rectangle((3,35,76,44),1)
        return a
    f=font()
    x,y,r,b=f.getbbox(s)
    a=Image.new('1',(max(1,r-x),max(1,b-y)))
    ImageDraw.Draw(a).text((-x,-y),s,font=f,fill=1)
    return a

LINE_BLUE=(16,51,128)
COLORS=[(0,0,0),(229,228,218),(183,45,48),LINE_BLUE,(15,125,87),(255,255,255),LINE_BLUE,(48,49,52)]
PAPER,RED,BLUE,GREEN,WHITE,NAVY,EDGE=range(1,8)

def canvas(w,h,color=PAPER):
    im=Image.new('P',(w,h),color)
    im.putpalette(bytes(v for rgb in COLORS for v in rgb))
    return im

@lru_cache(1536)
def glyph(s,w,h):
    if s=='一':
        # Draw at final size so thresholding cannot remove the only stroke.
        a=Image.new('1',(w,h))
        thick=max(1,round(h/8))
        top=(h-thick)//2
        inset=w//18
        ImageDraw.Draw(a).rectangle((inset,top,w-1-inset,top+thick-1),1)
        return a
    a=mask(s)
    return a.convert('L').resize((w,h),Image.Resampling.LANCZOS).point([255 if i>=123 else 0 for i in range(256)],'1')

def put(im,s,x,y,w,h,c):
    if s and w>0 and h>0:im.paste(c,(x,y,x+w,y+h),glyph(s,w,h))

def spread(im,s,x,y,w,h,c,*,card=False,aa=False,station=False):
    groups=re.findall(r'\d+|.',s)
    if not groups:return
    units=[len(t)*.6 if t.isdigit() else 1 for t in groups]
    # Compensate for the narrow mesh only when the stop name has room.
    size=min(1.28*h if station else h,(w-max(0,len(groups)-1))/sum(units))
    gap=(w-size*sum(units))/max(1,len(groups)-1)
    if len(groups)==1:x+=(w-size*units[0])/2
    for t,u in zip(groups,units):
        width=max(1,round(size*u))
        if t=='·':
            r=max(1,h//9)
            cx,cy=round(x+width/2),y+h//2
            ImageDraw.Draw(im).ellipse((cx-r,cy-r,cx+r,cy+r),c)
        elif card:
            pad=1 if h in (17,35) and width>3 else 0
            card_text(im,t,round(x)+pad,y,width-2*pad,h,c,aa)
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

def card_fonts():
    medium=Path(os.environ.get('LDSIGN_MEDIUM',font_path().with_name('HARMONYOS_SANS_SC_MEDIUM.TTF')))
    digits=Path(os.environ.get('LDSIGN_DIGITS',Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts/arialbd.ttf'))
    regular=medium.with_name("HARMONYOS_SANS_SC_REGULAR.TTF")
    if not regular.is_file():regular=medium if medium.is_file() else font_path()
    return (medium if medium.is_file() else font_path(),digits if digits.is_file() else font_path(),regular)

@lru_cache(2)
def card_font(numeric):
    return ImageFont.truetype(str(card_fonts()[numeric]),96)

@lru_cache(2048)
def card_mask(s,w,h,numeric):
    f=card_font(numeric)
    x,y,r,b=f.getbbox(s)
    a=Image.new('L',(max(1,r-x),max(1,b-y)))
    ImageDraw.Draw(a).text((-x,-y),s,font=f,fill=255)
    if not a.getbbox():return None
    return a.crop(a.getbbox()).resize((w,h),Image.Resampling.LANCZOS)

def card_canvas(w,h):
    im=canvas(w,h)
    im.putpalette(bytes(v for rgb in [(0,0,0),(245,244,236),(172,21,28),LINE_BLUE,
        (0,107,71),(255,255,255),LINE_BLUE,(48,49,52)] for v in rgb))
    return im

@lru_cache(2048)
def solid_mask(s,w,h,numeric):
    a=card_mask(s,w,h,numeric)
    cutoff=113 if h<=13 else 118
    out=a.point(lambda i:255 if i>=cutoff else 0)
    if h>18 or numeric:return out
    # Restore a thin vertical ridge only where the binary stroke breaks.
    src=a.load()
    dst=out.load()
    for x in range(w):
        for y in range(1,h-1):
            if not 72<=src[x,y]<cutoff:continue
            if min(src[x,y-1],src[x,y+1])<72:continue
            if x and src[x-1,y]>=src[x,y]:continue
            if x+1<w and src[x+1,y]>src[x,y]:continue
            if max(src[x,y-1],src[x,y+1])>=cutoff or (y>1 and y+2<h and min(src[x,y-2],src[x,y+2])>=72):
                dst[x,y]=255
    return out

def card_text(im,s,x,y,w,h,c,aa=False,numeric=False):
    if not s or min(w,h)<=0:return
    if s=='一':
        thick=max(1,round(h/9))
        y+=(h-thick)//2
        h=thick
    a=card_mask(s,w,h,numeric)
    if a is None:return
    if not aa:
        im.paste(c,(x,y,x+w,y+h),solid_mask(s,w,h,numeric))
        return
    # Two opaque intermediate colours, shared by all glyphs on this tile.
    bg=im.getpixel((x,y))
    pal=im.getpalette()
    colors=[pal[j:j+3] for j in range(0,len(pal),3)]
    ids=[bg]
    for k in (1,2):
        rgb=[round((a*(3-k)+b*k)/3) for a,b in zip(colors[bg],colors[c])]
        if rgb not in colors:
            colors.append(rgb)
            pal.extend(rgb)
        ids.append(colors.index(rgb))
    im.putpalette(pal)
    ids.append(c)
    lut=bytes(ids[round((i/255)**.95*3)] for i in range(256))
    im.paste(Image.frombytes('P',(w,h),a.tobytes().translate(lut)),(x,y))

def mixed_route(im,label,x,y,w,h,color,aa=False):
    # Preserve full height and reserve room for the narrower bold digits.
    m=re.fullmatch(r'([0-9]+)(.+)',label)
    if not m or label.isdigit():return False
    prefix,suffix=m.groups()
    pitch=w/(len(prefix)+1.28*len(suffix))
    for j,ch in enumerate(prefix):
        left=round(j*pitch)
        width=round((j+1)*pitch)-left
        pad=min(2 if ch=='1' else 1,max(0,(width-2)//2))
        card_text(im,ch,x+left+pad,y,width-2*pad,h,color,aa=aa,numeric=True)
    offset=round(len(prefix)*pitch)
    card_text(im,suffix,x+offset,y,w-offset,h,color,aa=aa)
    return True

def digits(im,s,x,y,w,h,route=False):
    if route and mixed_route(im,s,x,y,w,h,WHITE,True):return
    if s=='—':
        ImageDraw.Draw(im).rectangle((x+w//2-10,y+h//2,x+w//2+10,y+h//2+1),WHITE)
        return
    if not re.fullmatch(r'[0-9:—]+',s):
        return card_text(im,s,x,y,w,h,WHITE,aa=route)
    parts=[1 if ch.isdigit() else .47 if ch==':' else 1.18 for ch in s]
    scale=w/sum(parts)
    left=0
    d=ImageDraw.Draw(im)
    for ch,p in zip(s,parts):
        a=round(left*scale)
        left+=p
        b=round(left*scale)
        if ch=='—':d.rectangle((x+a+1,y+h//2-1,x+b-2,y+h//2),WHITE)
        elif ch==':':
            for t in (4,10):d.rectangle((x+a+1,y+t,x+a+2,y+t+1),WHITE)
        else:
            pad=(3 if ch=='1' else 2) if route else 1
            # Round glyph width once. Only the spacing absorbs fractional cells.
            width=round(scale) if route and s.isdigit() else b-a
            card_text(im,ch,x+a+pad,y,width-2*pad,h,WHITE,aa=route,numeric=True)

def route_label(line):
    # Remove the route unit, not characters in a named road or service suffix.
    return re.sub(r'(?<=\d)路','',line.removesuffix('路'))

def number(line):
    label=route_label(line)
    scale=1 if label.isdigit() and len(label)<=4 else 2
    # Each module maps to integer pixels on the 384 x 400 card.
    im=card_canvas(67*scale,38*scale)
    d=ImageDraw.Draw(im)
    d.rectangle((5*scale,5*scale,im.width-1,6*scale-1),EDGE)
    d.rectangle((5*scale,5*scale,6*scale-1,im.height-1),EDGE)
    d.rectangle((9*scale,7*scale,66*scale-1,im.height-1),BLUE)
    digits(im,label,11*scale,9*scale,53*scale,27*scale,True)
    return im

def destination(nxt,a,b):
    im=card_canvas(250,76)
    d=ImageDraw.Draw(im)
    d.rectangle((0,10,239,11),EDGE)
    d.rectangle((238,10,239,75),EDGE)
    if nxt:
        card_text(im,'下',4,15,19,18,RED)
        card_text(im,'站',4,34,19,18,RED)
        spread(im,nxt,33,16,199,35,RED,card=True,aa=True,station=True)
    else:
        for x,ch in zip((70,133),'终点'):card_text(im,ch,x,16,35,35,RED,aa=True)
    size=min(17,209//max(1,len(a)+len(b)))
    left=round(209*len(a)/(len(a)+len(b)))
    y=65-size//2
    spread(im,a,5,y,left,size,NAVY,card=True)
    spread(im,b,24+left,y,209-left,size,NAVY,card=True)
    x=7+left
    d.rectangle((x,64,x+9,66),RED)
    d.polygon([(x+9,60),(x+15,65),(x+9,70)],RED)
    return im

def fare_width(routes):
    longest=max((len(price(row[4])) for row in routes.values() if len(row)>4),default=0)
    return min(114,16*longest) or 114

def departures(a,b,times,hours):
    def split(value):
        clocks=re.findall(r'\d{1,2}:\d{2}',value or '')
        if len(clocks)>=2:return clocks[0],clocks[-1]
        if not clocks:return '—','—'
        return ('—',clocks[0]) if '末' in value or value.startswith(('-', '—')) else (clocks[0],'—')
    if not any(t and t!='—' for t in times):
        times=[hours,hours]
    return [(name,*split(times[i] if i<len(times) else '')) for i,name in enumerate((a,b))]

@lru_cache(1)
def caption_font():
    return ImageFont.truetype(str(card_fonts()[2]),10)

def caption(im,text,center,y,width,*,right=None,left=None,ink=NAVY):
    if not text:return
    # Rasterize at native size. Keep six opaque coverage levels on paper.
    font=caption_font()
    mask=Image.new('L',(max(width,10*len(text)),11))
    draw=ImageDraw.Draw(mask)
    step=(mask.width-10)/max(1,len(text)-1)
    for i,ch in enumerate(text):
        x=round(i*step) if len(text)>1 else width//2-5
        if ch=='：':
            for dy in (3,7):draw.point((x+5,dy),255)
            continue
        l,t,r,b=font.getbbox(ch)
        draw.text((x+(10-r-l)//2,(11-b-t)//2),ch,font=font,fill=255)
    if mask.width>width:
        mask=mask.resize((width,11),Image.Resampling.LANCZOS)
    pal=im.getpalette()
    ids=[PAPER]
    for k in range(1,5):
        rgb=[round((pal[PAPER*3+j]*(5-k)+pal[ink*3+j]*k)/5) for j in range(3)]
        idx=next((i for i in range(0,len(pal),3) if pal[i:i+3]==rgb),len(pal))
        if idx==len(pal):pal.extend(rgb)
        ids.append(idx//3)
    im.putpalette(pal)
    ids.append(ink)
    pixels=mask.tobytes().translate(bytes(ids[round(v/51)] for v in range(256)))
    tile=Image.frombytes('P',mask.size,pixels)
    if right is None and left is None:
        im.paste(tile,(center-width//2,y))
    else:
        bounds=mask.point(lambda v:255 if v>=26 else 0).getbbox()
        if bounds:
            start=left if left is not None else right-bounds[2]+bounds[0]
            im.paste(tile.crop(bounds),(start,y+bounds[1]))

TIME_LABEL='首末车时间：'

def service(a,b,times,hours,fare,width=114):
    im=card_canvas(384,68)
    d=ImageDraw.Draw(im)
    for x in (10,372):d.rectangle((x,0,x+1,67),EDGE)
    label=price(fare)
    rows=[label] if len(label)<=8 else [label[:(len(label)+1)//2],label[(len(label)+1)//2:]]
    top=19 if len(rows)==1 else 23
    for i,row in enumerate(rows):
        span=min(width,14*len(row))
        caption(im,row,75,4 if len(rows)==1 else i*11,span)
    caption(im,'服务热线：12345',None,(top-11)//2,136,right=368)
    d.rectangle((17,top,367,top+39),GREEN)
    card_text(im,TIME_LABEL,28,top+7,114,26,WHITE)
    for i,(name,first,last) in enumerate(departures(a,b,times,hours)):
        y=top+3+i*18
        spread(im,name,154,y,94,15,WHITE,card=True)
        digits(im,time_range(first,last),254,y,107,15)
    return im

def time_range(first,last):
    if first==last=='—':return '—'
    return '—'.join(re.sub(r'^0(?=\d:)', '', t) if t!='—' else '--:--' for t in (first,last))

def station_rows(total):
    # Nine fixed baselines on short routes. Denser routes still fit two columns.
    return max(9,(total+1)//2)

def station_box(i,total):
    rows=station_rows(total)
    col,row=divmod(i,rows)
    height=max(1,min(14,235//rows-1))
    y=3+round(row*(234-height)/(rows-1))
    x=34+col*176
    return x,y,x+150,y+height

DOT_ROWS=tuple(y for y in range(39,219,10) if y not in (119,129,139))

def stops(seq):
    im=card_canvas(394,262)
    d=ImageDraw.Draw(im)
    for x in (10,382):d.rectangle((x,0,x+1,251),EDGE)
    d.rectangle((10,250,383,251),EDGE)
    for x in (20,369):
        d.rectangle((x,2,x+4,238),RED)
        for y in DOT_ROWS:
            d.ellipse((x+1,y-6,x+3,y-4),PAPER)
    for x in (193,199):d.rectangle((x,2,x+1,238),RED)
    for i,s in enumerate(seq):
        x,y,r,b=station_box(i,len(seq))
        spread(im,s,x,y,r-x,b-y,NAVY,card=True,station=True)
    return im

def marked(base,i,total):
    box=station_box(i,total)
    im=base.copy()
    lut=list(range(256))
    lut[NAVY]=RED
    im.paste(base.crop(box).point(lut),box)
    return im

def column_y(row,count,col,height,city=False):
    # Equal column spans, with a fixed vertical offset from right to left.
    start,span,offset=(32,656,48) if city else (24,308,44)
    return start+col*offset+round(row*(span-height)/(count-1))

def slogan(pair):
    im=card_canvas(384,400)
    d=ImageDraw.Draw(im)
    d.rectangle((10,10,373,389),outline=EDGE,width=2)
    for x in (20,189,194,363):d.rectangle((x,19,x+2,379),RED)
    for x in (20,363):
        for y in range(37,369,10):d.rectangle((x+1,y,x+1,y+1),WHITE)
    for col,phrase in enumerate(pair):
        height=min(46,310//max(map(len,pair))-5)
        for row,c in enumerate(phrase):
            if c==' ':continue
            y=column_y(row,len(phrase),col,height)
            put(im,c,255-col*172,y,46,height,NAVY)
    # The left rule crosses three tiles. Keep its pixel pitch continuous.
    return [im.crop(box) for box in (
        (0,0,134,76),(134,0,384,76),(0,76,384,144),(0,144,384,400))]

def coach_rule(d,x,top,bottom):
    d.rectangle((x,top,x+3,bottom),RED)
    # Same 15 dots and centre gap as the ordinary card, scaled to this rail.
    for y in DOT_ROWS:
        pos=top+round((y-8)*(bottom-top)/236)
        d.rectangle((x+1,pos,x+2,pos+1),WHITE)

def coach_panel(card):
    im=card_canvas(256,768)
    d=ImageDraw.Draw(im)
    d.rectangle((8,8,247,759),outline=EDGE,width=2)
    if not card:
        for x in (17,235):
            coach_rule(d,x,36,731)
        for x in (124,130):d.rectangle((x,36,x+1,731),RED)
        for x,s in [(158,'促进公交事业发展 改善市民乘车环境'),(70,'讲文明 懂礼貌 爱护公交站务设施')]:
            for j,ch in enumerate(s):
                if ch!=' ':put(im,ch,x,column_y(j,len(s),int(x==70),32,True),30,32,BLUE)
    else:
        line,seq,i,_,times,*more=card
        hours,fare=(more+['',''])[:2]
        a,b=seq[0],seq[-1]
        spread(im,a,16,47,98,25,BLUE,card=True)
        spread(im,b,142,47,98,25,BLUE,card=True)
        d.polygon([(117,58),(131,58),(131,54),(140,60),(131,66),(131,62),(117,62)],RED)
        d.rectangle((12,94,243,166),GREEN)
        card_text(im,TIME_LABEL,20,121,78,19,WHITE)
        for j,(stop,first,last) in enumerate(departures(a,b,times,hours)):
            y=109+28*j
            spread(im,stop,105,y,57,14,WHITE,card=True)
            card_text(im,time_range(first,last),166,y,73,14,WHITE)
        if fare:
            label=price(fare)
            caption(im,label,None,175,min(76,14*len(label)),left=29,ink=BLUE)
        caption(im,'服务热线：12345',None,175,118,right=227,ink=BLUE)
        for x in (17,235):
            coach_rule(d,x,194,714)
        h=max(1,min(30,518//len(seq)-1))
        step=(518-h)/max(1,len(seq)-1)
        for k,stop in enumerate(seq):
            spread(im,stop,32,195+round(k*step),192,h,RED if k==i else BLUE,card=True,station=True)
    return [im.crop((0,y,256,y+256)) for y in (0,256,512)]

COACH_RISE=72
COACH_ASPECT=16/11.4833

def coach_title():
    # Follow the ellipse inward along its normal in model space. The 256px
    # square is displayed on a narrower 11.4833 x 16 face.
    aspect=COACH_ASPECT
    rx,ry=128/aspect,COACH_RISE
    for i,ch in enumerate('城际巴士站'):
        theta=math.radians((i-2)*28)
        dx,dy=rx*math.cos(theta),ry*math.sin(theta)
        length=math.hypot(dx,dy)
        x=127.5+aspect*(rx*math.sin(theta)-24*dy/length)
        y=ry-ry*math.cos(theta)+24*dx/length
        yield ch,x,y,-math.degrees(math.atan2(dy,dx))

def coach_head(name,card):
    im=canvas(256,256,0)
    d=ImageDraw.Draw(im)
    d.ellipse((0,0,255,2*COACH_RISE-1),GREEN)
    d.rectangle((0,COACH_RISE,255,255),GREEN)
    for ch,x,y,angle in coach_title():
        a=glyph(ch,80,88).rotate(angle,expand=True)
        a=a.convert('L').resize((round(a.width*COACH_ASPECT/4),round(a.height/4)),Image.Resampling.LANCZOS)
        a=a.point(lambda v:255 if v>=112 else 0,'1')
        im.paste(WHITE,(round(x-a.width/2),round(y-a.height/2)),a)
    put(im,'BUS',108,43,40,14,WHITE)
    d.rounded_rectangle((103,59,153,76),4,WHITE)
    for x in range(107,148,11):d.rectangle((x,62,x+7,68),GREEN)
    for x in (111,143):d.ellipse((x,73,x+6,79),EDGE)
    d.rectangle((96,86,160,87),WHITE)
    d.rectangle((10,95,245,161),WHITE,BLUE,2)
    label_mask=Image.new('1',(660,660))
    draw_station_name(label_mask,name,255)
    label_mask=label_mask.resize((256,256),Image.Resampling.NEAREST).crop((16,66,240,118))
    im.paste(BLUE,(16,103),label_mask)
    if card:
        line,seq=card[:2]
        w=min(206,len(line)*14)
        label=route_label(line)
        if not mixed_route(im,label,128-w//2,173,w,21,WHITE):
            put(im,label,128-w//2,173,w,21,WHITE)
        spread(im,seq[0],10,207,100,30,WHITE,card=True)
        spread(im,seq[-1],146,207,100,30,WHITE,card=True)
        put(im,'→',115,215,26,13,WHITE)
    return im

class Renderer:
    def __init__(self,store,width=114):
        self.fare_width=width
        self.store=store
        self.keys={}
        self.base=lru_cache(64)(stops)

    def part(self,fn,*args):
        key=(fn,args)
        if key not in self.keys:self.keys[key]=self.store(fn(*args))
        return self.keys[key]

    def panels(self,name,cards,city=False):
        if city:
            pair=(cards+[None,None])[:2]
            keys=[]
            for card in pair:
                key=('coach',repr(card))
                if key not in self.keys:self.keys[key]=[self.store(im) for im in coach_panel(card)]
                keys.extend(self.keys[key])
            for card in pair:
                chosen=card or pair[0]
                key=('coach_head',name,chosen[0],chosen[1][0],chosen[1][-1]) if chosen else ('coach_head',name)
                if key not in self.keys:self.keys[key]=self.store(coach_head(name,chosen))
                keys.append(self.keys[key])
            return keys
        pairs=BLANK_PAIRS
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
                self.part(destination,seq[i+1] if i+1<len(seq) else '',seq[0],seq[-1]),
                self.part(service,seq[0],seq[-1],tuple(times),hours,fare,self.fare_width),
                self.part(self.listing,tuple(seq),i)])
        active=[c for c in cards if c]
        groups=[[],[]]
        for c in active:
            group=groups[int(c[2] in (0,len(c[1])-1))]
            line=route_label(c[0])
            if line not in group:group.append(line)
        for idx,group in enumerate(groups):
            if group or (not idx and not active):
                result.append(self.part(header,name,tuple(group),bool(idx)))
        return result

    def listing(self,seq,i):
        return marked(self.base(seq),i,len(seq))

    def close(self):
        self.keys.clear()
        self.base.cache_clear()
        solid_mask.cache_clear()
        card_mask.cache_clear()
        caption_font.cache_clear()
        card_font.cache_clear()
        glyph.cache_clear()
        mask.cache_clear()
        font.cache_clear()
        romanization.cache_clear()


@lru_cache(1)
def romanization():
    py=dict(json.loads((ROOT/'glyphs.json').read_bytes()))
    py.update(dict(zip('〇㘵坂桦渚瀚玺','LING BU BAN HUA ZHU HAN XI'.split())))
    return py

def draw_station_name(im,name,ink):
    # Both header types use the same 660px design grid and final sampling.
    py=romanization()
    def text(s,x,y,w,h):
        a=mask(s)
        if h==37 and a.getbbox():a=a.crop(a.getbbox())
        a=a.resize((max(1,2*w),2*h),Image.Resampling.NEAREST)
        im.paste(ink,(2*x,2*y),a)
    if name:
        w=278
        pitch=w/len(name)
        widths=[]
        for ch in name:
            a=mask(ch)
            widths.append(max(1,min(int(pitch*.94),round(37*1.28*a.width/a.height))))
        space=w-sum(widths)
        left=26
        for j,(ch,width) in enumerate(zip(name,widths)):
            gap=round(j*space/(len(name)-1)) if len(name)>1 else (w-width)//2
            text(ch,left+gap,90,width,37)
            left+=width
        roman=' '.join(py.get(c,c if c.isascii() else '') for c in name)
        letters=mask(roman)
        w=min(270,round(letters.width/letters.height*14*1.26))
        text(roman,(330-w)//2,133,w,14)


def header(name,group,terminal=False):
    X=Y=0
    im=Image.new('P',(660,660))
    d=ImageDraw.Draw(im)
    def box(x,y,w,h,c,edge=None,width=1):
        d.rectangle(((X+x)*2,(Y+y)*2,(X+x+w)*2-1,(Y+y+h)*2-1),c,edge,width*2)
    def text(s,x,y,w,h,c,angle=0):
        if not s:return
        a=mask(s).resize((max(1,2*w),max(1,2*h)),Image.Resampling.NEAREST)
        if angle:a=a.rotate(angle,expand=True)
        im.paste(c,(2*(X+x),2*(Y+y),2*(X+x)+a.width,2*(Y+y)+a.height),a)
    def route_text(s,x,y,w,h,c):
        if not mixed_route(im,s,2*x,2*y,2*w,2*h,c):
            text(s,x,y,w,h,c)
    def horizontal(s,x,y,w,h,c,scale=1):
        pitch=w/len(s)
        width=min(round((h+1)*scale),max(1,int(pitch*.92)))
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
    draw_station_name(im,name,7)
    box(14,163,302,156,10,14,2)
    if terminal:
        for j in range(1,6):
            box(14,163+j*26,302,1,14)
            box(14+j*50,163,1,156,14)
        cols=1 if len(group)<=3 else 2
        rows=math.ceil(len(group)/cols)
        w=174 if cols==1 else 264
        left=(330-w)//2
        box(left,176,w,102,15)
        for j,line in enumerate(group):
            col,row=divmod(j,rows)
            route_text(line,left+6+col*(w//cols),179+row*(96//rows),w//cols-12,96//rows-3,6)
        box(left,280,w,26,15)
        horizontal('始发站',left+10,284,w-20,18,6,1.35)
    for j in range(0 if terminal else 6):
        line=group[j] if j<len(group) else ""
        col,row=divmod(j,3)
        x=19+col*163
        y=166+row*51
        bg,fg=[(7,6),(12,13),(4,6)][row]
        box(x,y,129,46,bg,9)
        route_text(line,x+7,y+4,115,38,fg)

    lut=[0,1,2,3,4,4,5,6,2,7,2,1,5,3,7,4]
    out=im.point(lut+[0]*240).resize((256,256),0)
    out.putpalette(bytes(v for rgb in COLORS for v in rgb))
    return out
