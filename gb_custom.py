"""Shared custom-board sprites and pixel positions for pack and offline compiler."""
import io,math
from functools import lru_cache
from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
from gb_render import GRIDS,PALETTE

def indexed(img,color):
    out=io.BytesIO()
    pic=img.convert('P');pic.putpalette(bytes.fromhex('000000'+color))
    pic.save(out,'PNG',bits=1,transparency=0,optimize=True)
    return out.getvalue()

def bounds(w,h,short):
    cut=5 if w==128 and h==64 else 0
    top=64 if short else cut
    return 0,top,w,h-cut,max(4,round(min(w,h-top-cut)*.06))

@lru_cache(maxsize=1)
def frames():
    result={'stopbar':indexed(Image.new('L',(16,16),1),'EE2D2D')}
    for (cols,rows),_ in GRIDS.values():
        w,h=cols*64,rows*64
        for short in ([0,1] if rows==3 and cols in (3,5,6) else [0]):
            l,t,r,b,radius=bounds(w,h,short)
            a=Image.new('L',(w,h))
            line=max(1,round(min(w,b-t)/88))
            gap=max(1,round(min(w,b-t)/60))
            ImageDraw.Draw(a).rounded_rectangle((gap,t+gap,r-gap-1,b-gap-1),max(2,radius-gap),outline=1,width=line)
            result['frame%d%d%d'%(cols,rows,short)]=indexed(a,'FFFFFF')
    return result

def badge_atlas():
    # Non-overlapping binary colour masks keep the whole frame transparent.
    colors=['FFFFFF','1C7E28','EE2D2D','F4EB35','000000','034CA5']
    font=ImageFont.truetype(str(Path(__file__).parent/'gb/jtbz_A.ttf'),18)
    atlas=Image.new('L',(1024,1024))
    def paste(n,img):atlas.paste(img,(128*(n%8),128*(n//8)))
    for k in range(1,9):
        pic=Image.new('L',(128,128));pen=ImageDraw.Draw(pic);pen.fontmode='1'
        if k<=2:
            pen.rounded_rectangle((0,0,127,127),10,fill=2,outline=1,width=3)
            pen.rounded_rectangle((3,3,124,30),7,fill=k+2)
            pen.rectangle((3,16,124,30),fill=k+2)
            for n,ch in enumerate('国家高速' if k==1 else '省级高速'):
                pen.text((25+n*26,16),ch,font=font,anchor='mm',fill=1 if k==1 else 5)
        elif k==8:pen.rectangle((0,0,127,127),fill=1)
        else:
            pen.rounded_rectangle((0,0,127,127),9,fill=[3,4,1,1,6][k-3])
            pen.rounded_rectangle((3,5,124,122),7,outline=5 if k in (4,5,6) else 1,width=3)
        paste(k,pic)
    arrow=Image.new('L',(128,128))
    ImageDraw.Draw(arrow).polygon([(64,2),(112,48),(112,75),(76,43),(76,126),(52,126),(52,43),(16,75),(16,48)],fill=1)
    for n in range(8):paste(9+n,arrow.rotate(-45*n))
    turn=Image.new('L',(128,128));pen=ImageDraw.Draw(turn)
    pen.line([(105,124),(105,81),(100,65),(88,53),(72,48),(25,48)],fill=1,width=21,joint='curve')
    pen.polygon([(3,48),(47,3),(73,3),(35,48),(73,93),(47,93)],fill=1)
    paste(17,turn);paste(18,turn.transpose(Image.Transpose.FLIP_LEFT_RIGHT))
    u=Image.new('L',(128,128));pen=ImageDraw.Draw(u)
    pen.arc((25,3,120,98),180,360,fill=1,width=20)
    pen.rectangle((101,49,120,125),fill=1);pen.rectangle((25,49,44,89),fill=1)
    pen.polygon([(1,60),(35,91),(68,60),(68,84),(35,118),(1,84)],fill=1)
    paste(19,u)
    return atlas,colors

@lru_cache(maxsize=1)
def sprites():
    # The offline canvas samples whole pages. Pack builds only need strips.
    result=frames().copy()
    atlas,colors=badge_atlas()
    for j,color in enumerate(colors,1):result['mask'+str(j)]=indexed(atlas.point([int(n==j) for n in range(256)]),color)
    return result

def compose(overlay,c,short):
    w,h=overlay.size
    x,y,r,b,radius=bounds(w,h,short)
    plate=Image.new('RGBA',(w,h))
    ImageDraw.Draw(plate).rounded_rectangle((x,y,r-1,b-1),radius,fill='#'+PALETTE[c])
    plate.alpha_composite(overlay)
    return plate

def install(files,pages,pre,plane,word,bits):
    for k,raw in frames().items():
        pages[k]='textures/guide/'+k
        files['RP/'+pages[k]+'.png']=raw
    for k in frames():
        if k.startswith('frame'):
            w,h,short=map(int,k[-3:])
            plane(k,str(w*32),str(h*32),str(w*64),str(h*64),'.0625',
                  f'v.w=={w} && v.h=={h} && v.i=={511-short}','Texture.'+k)
    def emit(s):pre.append('v.flex ? {'+s+'};')
    for j in range(6):
        a,b=word(j*2),word(j*2+1)
        last='0' if not j else f'v.end{j-1}'
        emit(f'v.fx{j}={bits(a,0,512)};v.fy{j}={bits(a,9,256)};v.fw{j}={bits(b,0,512)};v.fh{j}={bits(b,9,256)};v.fi{j}={bits(b,19,32)};')
        if j in (0,1,2,5):
            for layer in range(1,7 if not j else 2):
                plane(f'badge{j}_{layer}',f'v.fx{j}',f'v.fy{j}',f'v.fw{j}',f'v.fh{j}', '.125',f'v.fi{j}>0','Texture.mask'+str(layer),f'v.fi{j}')
        emit(f'v.rev{j}={bits(b,17,4)};v.a{j}={bits(a,17,64)};v.end{j}={last}+v.a{j};')
        high=j==0
        box=('.82' if high else '.76' if j<3 else '1')
        scale='(v.fi0<=6?1.21:.94)' if high else '.94'
        height='(v.fi0<=2?.52:.68)' if high else box
        emit(f'v.y{j}=v.fy{j}'+('+ (v.fi0<=2?v.fh0*.11:0)' if high else '')+f';v.sh{j}=math.max(1,math.floor(.5+v.fh{j}*{height}));'
             f'v.step{j}=math.min(v.fw{j}*{box}/math.max(1,v.a{j}),v.sh{j}*({a}>=8388608?.78:1.12));'
             f'v.start{j}=v.fx{j}-v.step{j}*({last}+v.a{j}*.5-.5);v.sw{j}=math.max(1,math.floor(v.step{j}*{scale}+.5));')
    emit('v.end6=v.end5;v.end7=v.end5;v.end8=v.end5;v.end9=v.end5;')
    emit(''.join(f'v.han{j}=0;' for j in range(34,46)))
    # Optional bilingual line occupies words 12/13, Latin runs pack backwards.
    a,b=word(12),word(13)
    emit(f'v.end10=v.rev5?{bits(a,17,64)}:0;v.y10={bits(a,9,256)};v.sh10=math.max(1,{bits(b,9,256)});')
    emit(f'v.step10=math.min({bits(b,0,512)}/math.max(1,v.end10),v.sh10*.71);v.start10={bits(a,0,512)}-v.step10*(v.end10*.5-.5);v.sw10=math.max(1,math.floor(v.step10*1.14+.5));v.sh10=math.max(1,math.floor(v.sh10*1.24+.5));')
    emit(''.join(f'v.end{j}=v.end10;' for j in range(11,18)))
    for j in range(34):
        flag=bits("q.property('ldsy:body')",10+j,2) if j<14 else bits("q.property('ldsy:radius')",5+j-14,2) if j<33 else bits("q.property('ldsy:art')",9,2)
        source=f'(v.rev5?{word(14+j//2)}:{word(12+j//2)})' if j<30 else word(12+j//2)
        code=bits(source,j%2*12,4096)+'+4096*'+flag
        emit(f'v.han{j}={j}<v.end9?({code}):0;')

