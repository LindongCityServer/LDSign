from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote
from PIL import Image
import bus
from bus_render import Renderer,MESSAGES,service,price,stops,marked,station_box

def verify_card_text():
    from bus_render import number,destination,route_label,PAPER,WHITE,header
    for raw,label in [('155路','155'),('155路区间','155区间'),('323路区间','323区间'),
                      ('178路支线','178支线'),('机场巴士一号线','机场巴士一号线'),
                      ('临东站东西专线','临东站东西专线'),('青年路专线','青年路专线')]:
        assert route_label(raw)==label
        assert number(raw).tobytes()==number(label).tobytes()
    for label in ('118','111','188','1111','88'):
        tile=number(label)
        seen={}
        for i,ch in enumerate(label):
            pad=3 if ch=='1' else 2
            x=11+round(i*53/len(label))+pad
            glyph=tile.crop((x,9,x+round(53/len(label))-2*pad,36)).convert('RGB').tobytes()
            assert glyph==seen.setdefault(ch,glyph)
    panel=number('155路区间')
    assert panel.size==(134,76)
    assert all(WHITE in panel.crop((22,y,128,y+5)).tobytes() for y in (18,67))
    tiles=Renderer(lambda im:im).panels('人杰湖公园',[['155路区间',['机场','人杰湖公园'],1,False,[]]])
    assert tiles[24].tobytes()==header('人杰湖公园',('155区间',),True).tobytes()
    for x in (22,371):
        assert [y for y in range(23,216,10) if tiles[3].getpixel((x,y))==PAPER]==[
            y-6 for y in range(39,219,10) if y not in (119,129,139)]
    from bus_render import card_mask,solid_mask
    for ch in '高德南街站':
        raw=card_mask(ch,15,12,False)
        protected=solid_mask(ch,15,12,False)
        for x in range(15):
            for y in range(12):
                a=raw.getpixel((x,y))
                b=protected.getpixel((x,y))
                if a>=113:assert b==255
                if b and a<113:
                    assert 0<y<11 and min(raw.getpixel((x,v)) for v in (y-1,y,y+1))>=72
    route=number('214路')
    terminal=destination('','机场高速口','北站北广场')
    for x in (70,133):
        assert terminal.crop((x,16,x+35,51)).getextrema()[1]>PAPER
    assert terminal.crop((105,16,133,51)).getextrema()==(PAPER,PAPER)
    nxt=destination('金阳大街临北路','机场高速口','北站北广场')
    assert route.size==(67,38) and nxt.size==(250,76)
    assert len(route.getcolors())==6 and len(nxt.getcolors())==6
    assert max(nxt.crop((0,0,33,76)).tobytes())<8
    assert max(nxt.crop((33,0,233,76)).tobytes())==9
    info=service('机场高速口','北站北广场',['05:30-22:00','05:45-21:52'],'','2元')
    from bus_render import coach_panel,BLUE,NAVY
    coach=coach_panel(['214',['甲','乙'],0,False,[],'','2元'])[0]
    assert max(coach.crop((12,175,102,186)).tobytes())>=8
    for amount in ('2元','1.5元','2元，学生免费'):
        panel=coach_panel(['214',['甲','乙'],0,False,[],'',amount])[0]
        ink=[x for x in range(10,246) if any(panel.getpixel((x,y))!=PAPER for y in range(175,186))]
        assert (min(ink),max(ink))==(29,226) and not set(ink).intersection(range(105,109))
    for tile,y,right,width in ((info,4,368,136),(coach,175,227,118)):
        xs=[x for x in range(right-width,right) if any(tile.getpixel((x,j))!=PAPER for j in range(y,y+11))]
        assert tile.getpalette()[3*NAVY:3*NAVY+3]==tile.getpalette()[3*BLUE:3*BLUE+3]==[16,51,128]
        assert (BLUE if tile is coach else NAVY) in tile.crop((right-width,y,right,y+11)).tobytes()
        assert max(xs)==right-1 and width-11<=max(xs)-min(xs)<width
    from bus_render import time_range,TIME_LABEL
    assert TIME_LABEL=="首末车时间："
    for tile,x,w,y,h in ((info,28,114,26,26),(coach,20,78,121,19)):
        rows=[j for j in range(y-2,y+h+2) if WHITE in tile.crop((x,j,x+w,j+1)).tobytes()]
        assert (min(rows),max(rows))==(y,y+h-1)
    assert NAVY not in coach.tobytes()
    from io import BytesIO
    for tile in (info,coach):
        buffer=BytesIO()
        bus.save_indexed(tile,buffer)
        assert buffer.getvalue()[24:26]==bytes((4,3))
        decoded=Image.open(buffer)
        assert decoded.convert('RGB').tobytes()==tile.convert('RGB').tobytes()
        assert len(decoded.getcolors())==len(decoded.convert('RGB').getcolors())
    assert time_range('05:30','22:00')=='5:30—22:00'
    assert time_range('—','—')=='—'
    assert WHITE in info.crop((22,29,148,48)).tobytes()
    assert WHITE in coach.crop((17,124,101,137)).tobytes()
    assert info.size==(384,68) and 8<=max(info.tobytes())<12
    assert max(info.crop((0,19,384,68)).tobytes())<8
    from bus_render import GREEN
    for fare,top in [('2元',19),('2元，学生免费',23)]:
        strip=service('甲','乙',[],'',fare)
        assert [y for y in range(68) if strip.getpixel((17,y))==GREEN]==list(range(top,top+40))
    assert coach.getpixel((17,194))==2 and coach.getpixel((17,193))==PAPER
    seq=['人杰湖公园']*35
    base=stops(seq)
    assert base.size==(394,262) and max(base.tobytes())<8
    for i in (0,17,18,34):
        x,y,u,v=station_box(i,35)
        assert v-y==12 and u-x==150
        assert 2 in marked(base,i,35).crop((x,y,u,v)).tobytes()

def verify_fares():
    line=dict(name='146路',stations=['甲','乙'],times=['05:30-22:30','05:45-22:45'],
              firstLastBus={'first':'05:30','last':'22:45'},fare='1.5元')
    routes=bus.catalog([line])
    assert set(routes)==set(bus.catalog([dict(name='146路',stations=['甲','乙'])]))
    for row in routes.values():
        assert row[2]==(line['times'] if row[1][0]=='甲' else line['times'][::-1])
        assert row[3:]==['05:30-22:45','1.5元']
    assert price('1.5元')=='票价壹元伍角'
    assert price('2元')=='票价贰元'
    assert price('40元')=='票价肆拾元'
    assert price('2元，学生免费')=='票价贰元，学生免费'
    assert price('')==''
    from bus_render import departures
    assert departures('甲','乙',line['times'],'')==[('甲','05:30','22:30'),('乙','05:45','22:45')]
    assert departures('甲','乙',[], '05:30-22:45')==[('甲','05:30','22:45'),('乙','05:30','22:45')]
    assert departures('甲','乙',['末班 22:45'],'')==[('甲','—','22:45'),('乙','—','—')]
    from PIL import ImageChops
    def image(*args):return service('甲','乙',*args).convert('RGB')
    for args,box in [(([], '', '2元'),(18,0,135,25)),(([], '05:30-22:45',''),(17,19,368,59)),((line['times'],'',''),(17,19,368,59))]:
        diff=ImageChops.difference(image([], '', ''),image(*args)).getbbox()
        assert diff and box[0]<=diff[0]<diff[2]<=box[2] and box[1]<=diff[1]<diff[3]<=box[3],diff
    from bus_render import station_rows
    assert station_rows(14)==9
    assert station_box(9,14)[1]==station_box(0,26)[1]
    for size in range(2,81):
        rows=station_rows(size)
        assert station_box(0,size)[1]==3
        for i in range(size):
            l,t,r,b=station_box(i,size)
            assert 2<=t<b<=239 and (l,r)==((34,184) if i<rows else (210,360))
            if i>=rows:assert station_box(i-rows,size)[1::2]==(t,b)
            if i%rows:assert station_box(i-1,size)[3]+1<=t
    seq=['甲乙']*17
    base=stops(seq)
    assert base.crop(station_box(8,17)).getcolors()!=[(150*14,1)]
    assert base.crop(station_box(17,18)).getcolors()==[(150*14,1)]
    assert marked(base,9,17).tobytes()!=base.tobytes()
    assert base.getpixel((22,24))==2
    assert base.getpixel((22,34))==1
    assert base.getpixel((21,30))==2

def verify():
    verify_card_text()
    verify_fares()
    from bus_render import EDGE,PAPER,fare_width,slogan
    assert fare_width({'a':[None]*4+['2元'],'b':[None]*4+['25元']})==96
    for amount in ('2元','1.5元','25元'):
        card=service('甲','乙',[],'',amount,96)
        xs=[x for x in range(18,133) if any(card.getpixel((x,y))!=PAPER for y in range(19))]
        assert abs(min(xs)+max(xs)-149)<=4
        if amount=='2元':
            assert max(xs)-min(xs)<56
            for left,right in ((18,133),(140,368)):
                strip=card.crop((left,0,right,19))
                assert max(strip.tobytes())>=8
                assert all(strip.getpixel((x,y))==PAPER for x in range(strip.width) for y in (*range(4),*range(15,19)))
    for label in ('104路','138路区间',''):
        tiles=Renderer(lambda im:im).panels('甲',[[label,['甲','乙'],0,True,[]]]) if label else slogan(MESSAGES[0])
        for im,(x,y,w,h) in zip(tiles,[(0,0,134,76),(134,0,250,76),(0,76,384,68),(0,144,384,256)]):
            for j,c in enumerate(im.resize((w,h),0).tobytes()):
                u,v=x+j%w,y+j//w
                assert (c==EDGE)==(10<=u<374 and 10<=v<390 and not (12<=u<372 and 12<=v<388)),(label,u,v)

    with TemporaryDirectory() as d:
        root=Path(d)
        bus.CACHE=root/'cache'
        src=root/'mods/LDPublicData/lines.json'
        src.parent.mkdir(parents=True)
        rows=[dict(name=str(i)+'路',stations=['临东站','青年大街',str(i)+'街']) for i in range(7)]
        rows.append(dict(name='88路',stations=['市府广场','临东站','青年大街']))
        src.write_bytes(bus.encode(dict(data=rows)))
        log=root/'test.log'
        routes=bus.catalog(rows)
        keys=[k for k,v in routes.items() if v[1][0]=='临东站']
        ids=[[k,0,True] for k in keys]
        via=next(k for k,v in routes.items() if v[1][0]=='市府广场')
        choices=[ids[:1],ids[:6],[[via,1,False],ids[1]],ids]
        log.write_text('\n'.join('LDSIGN_BUS '+quote(bus.encode(['临东站',c]))  + '\x1b[0m\x1b[0m' for c in choices))
        assert bus.compile_bus(root,log)==1
        a=bus.load()
        assert a['dual']==[False,False,False,True]
        times=[p.stat().st_mtime_ns for p in sorted(bus.CACHE.glob('*.png'))]
        assert bus.compile_bus(root,log)==1
        assert times==[p.stat().st_mtime_ns for p in sorted(bus.CACHE.glob('*.png'))]
        assert len(set(MESSAGES))==len(MESSAGES)==6
        from bus_render import BLANK_PAIRS,glyph
        assert len(BLANK_PAIRS)==6 and set(BLANK_PAIRS)==set(MESSAGES)
        for face in (BLANK_PAIRS[:3],BLANK_PAIRS[3:]):assert len(set(face))==3
        for h in range(1,81):
            _,y,_,bottom=glyph('一',h,h).getbbox()
            assert abs(y+bottom-h)<=1 and 1<=bottom-y<=max(1,round(h*.2))
        pool=Renderer(lambda im:im)
        first=pool.panels('甲',[])
        second=pool.panels('乙',[])
        assert all(x is y for x,y in zip(first[:24],second[:24]))
        assert BLANK_PAIRS[-1]==('热爱祖国 服务乘客','贡献社会 发展公交')
        coach=pool.panels('甲',[['K1',['甲','乙'],0,True,[]]],True)
        assert coach[6] is coach[7]
        pool.close()
        for j,(name,items) in enumerate(a['slots']):
            renderer=Renderer(lambda im:im)
            panels=renderer.panels(name,[[*routes[k][:2],i,start,[]] for k,i,start in items])
            assert len(panels)==len(a['tiles'][str(j)])
            for tile,key in enumerate(a['tiles'][str(j)]):
                im=Image.open(bus.CACHE/(key+'.png'))
                assert im.mode=='P' and len(im.getpalette())==3*len(im.getcolors())
                expected=panels[tile]
                if tile>=24:assert expected.size==(256,256)
                expected.info['transparency']=0
                assert im.convert('RGBA').tobytes()==expected.convert('RGBA').tobytes()
            renderer.close()
        assert a['tiles']['1'][0]==a['tiles']['2'][0]
        rows=[r for r in rows if r['name']!=routes[keys[1]][0]]
        src.write_bytes(bus.encode(dict(data=rows)))
        assert bus.compile_bus(root,log)==2
        b=bus.load()
        assert b['slots']==a['slots'] and b['hashes'][:2]==a['hashes'][:2] and not any(b['dual'])
        assert b['tiles']['3'][4:8]==Renderer(lambda im:bus.hashlib.sha256(bus.encode(im.size)+bytes(im.getpalette())+im.tobytes()).hexdigest()[:24]).panels('临东站',[])[4:8]
        from unittest.mock import patch
        log.write_text('')
        for refs in [{0,1},{0},{0,1}]:
            with patch('bus_refs.scan',return_value=(refs,[])):
                bus.compile_bus(root,log,'test')
            state=bus.load()
            assert set(state['active'])==refs
            assert {f.stem for f in bus.CACHE.glob('*.png')}=={k for v in state['tiles'].values() for k in v}
            if 1 in refs:assert state['tiles']['1']==a['tiles']['1']
        # New station, no log, then both sources report the same request.
        request=['青年大街',[[keys[0],1,False]]]
        log.unlink()
        with patch('bus_refs.scan',side_effect=lambda *args:({0},[request])):
            rev=bus.compile_bus(root,log,'test')
            result=bus.load()
            assert result['slots'][-1]==request and result['active']==[0,4]
            assert len(result['tiles']['4'])==25
            log.write_text('LDSIGN_BUS '+quote(bus.encode(request)))
            assert bus.compile_bus(root,log,'test')==rev and bus.load()==result
        print('bus tests OK')

if __name__=='__main__':verify()

def verify_rims():
    import math
    from bus_pack import geometry
    for dual in (False,True):
        rims=[c for c in geometry(4,dual)['bones'][0]['cubes'] if 'rotation' in c]
        assert len(rims)==16*(1+dual)
        for i,c in enumerate(rims):
            # Block geometry uses mirrored X, so positive JSON roll slopes down.
            angle=-math.radians(c['rotation'][2])
            assert (angle>0)==(i%16<8)
            x,y,_=c['pivot']
            length=c['size'][0]-.07
            end=(x+length*math.cos(angle),y+length*math.sin(angle))
            if i%16!=15:assert math.dist(end,rims[i+1]['pivot'][:2])<.0001

if __name__=='__main__':verify_rims()

def verify_pool():
    from bus_render import slogan,coach_panel,WHITE
    from bus_pack import inject_bus
    from unittest.mock import patch
    import json
    a,b,c=[[k,0,True] for k in 'abc']
    slots=[['',[]],['甲',[a,b]],['甲',[a,c]],['甲',[a],'intercity']]
    owners=bus.layer_owners(slots,1,1)
    assert owners==[[0,0,0],[0,1,1],[0,2,1],[3,3,3]]
    assert bus.layer_owners(slots,1,3)[2]==[0,2,2]
    assert bus.layer_owners(slots,3,3)[1]==[1,1,1]
    for pair in MESSAGES:
        left,right,middle,lower=slogan(pair)
        assert left.size==(134,76)
        for y in range(19,380):
            a,b,t=(left,right,y) if y<76 else ((middle,middle,y-76) if y<144 else (lower,lower,y-144))
            for dx in range(3):
                assert a.getpixel((20+dx,t))==b.getpixel(((229 if y<76 else 363)+dx,t))
    assert all(slogan(MESSAGES[0])[3].getpixel((x,13))==WHITE for x in (21,364))
    from bus_render import RED,PAPER
    for tile in coach_panel(None):
        for y in (40,128,210):
            assert [tile.getpixel((x,y)) for x in (125,128,130)]==[RED,PAPER,RED]
    paper=stops(['甲','乙']).convert('RGB').getpixel((0,0))
    assert slogan(MESSAGES[0])[0].convert('RGB').getpixel((0,0))==paper
    for card in (None,['214路',['甲','乙'],0,True,[],'05:30-22:00','2元']):
        tiles=coach_panel(card)
        assert all(tile.convert('RGB').getpixel((0,0))==paper for tile in tiles)
        for x in (18,236):
            assert sum(tile.getpixel((x,y))==WHITE for k,tile in enumerate(tiles) for y in range(256) if (k*256+y)>= (194 if card else 36))==30
    with TemporaryDirectory() as folder:
        root=Path(folder)
        for key in ['blank','live']:(root/(key+'.png')).write_bytes(key.encode())
        state=dict(registered=[0,2],active=[0,2],legacy=1,owners=owners,slots=slots,
            points=[],routes={},dual=[False]*4,tiles={'0':['blank']*25,'2':['live']*25})
        packed,panels,heads=bus.layout(slots,state['tiles'],state['active'],[])
        assert packed[2]==[0,2,1] and panels[2]==[0,0,0]
        state.update(owners=packed,panels=panels,heads=heads,repairs=[])
        files={p+'/manifest.json':b'{"header":{},"dependencies":[{}]}' for p in ('BP','RP')}
        files['BP/item_catalog/crafting_item_catalog.json']=bus.encode({'minecraft:crafting_items_catalog':dict(categories=[dict(groups=[dict(items=[],group_identifier=dict(name='test'))])])})
        for lang in ('zh_CN','en_US'):files['RP/texts/'+lang+'.lang']=b''
        with patch('bus_pack.CACHE',root),patch('bus_pack.load',return_value=state),patch('bus_pack.version',return_value=[1,19,1]):
            inject_bus(files,{})
        assert 'BP/blocks/bus1_4.json' not in files
        assert 'BP/blocks/bus2_3.json' not in files
        assert b'lsb1' in files['BP/blocks/bus1_3.json']
        block=json.loads(files['BP/blocks/bus2_2.json'])['minecraft:block']
        assert 'ldsy:panel' not in block['description']['states']
        images={str(i):[str(i)]*24+['head'] for i in range(4)}
        _,_,heads=bus.layout(slots,images,range(4),[])
        assert heads==[0,1,1,3]
        images['2'][-1]='changed'
        assert bus.layout(slots,images,range(4),heads)[2]==[0,1,2,3]
    print('shared panels survive donor removal OK')

if __name__=='__main__':verify_pool()

def verify_columns():
    from bus_render import column_y
    for city,top,end,delta in [(False,24,332,44),(True,32,688,48)]:
        for col in range(2):
            for n in ([16,17] if city else range(5,10)):
                ys=[column_y(i,n,col,32,city) for i in range(n)]
                assert ys[0]==top+delta*col and ys[-1]+32==end+delta*col
                gaps=[b-a for a,b in zip(ys,ys[1:])]
                assert max(gaps)-min(gaps)<=1
if __name__=='__main__':verify_columns()

def verify_compaction():
    import io
    from custom import compact_pages

    # Sparse 0/255 palette, translucent leading entry and an exact duplicate.
    pic=Image.new('P',(32,32))
    pic.putpalette(bytes(range(256))*3)
    pic.putpixel((1,2),255)
    raw=io.BytesIO()
    pic.save(raw,'PNG',bits=8,transparency=bytes([7]+[255]*255))
    files={'RP/'+k+'.png':raw.getvalue() for k in ('a','b')}
    pages={'one':'a','two':'b'}
    compact_pages(files,pages)
    assert pages=={'one':'a','two':'a'} and list(files)==['RP/a.png']
    out=files['RP/a.png']
    assert out[24]==1
    assert Image.open(io.BytesIO(out)).convert('RGBA').tobytes()==Image.open(io.BytesIO(raw.getvalue())).convert('RGBA').tobytes()

    slots=[['',[]]]+[[str(j),[['r',j,False]]] for j in range(10)]
    images={str(j):[str(j)]*25 for j in range(11)}
    def pool(active,prior=None):
        owners,panels,heads=bus.layout(slots,images,active,[],active,prior)
        return dict(owners=owners,panels=panels,heads=heads,compact=True)
    first=pool(range(9))
    # Slots 2..8 keep their positions, slot 9 fills the vacated zero.
    sparse=pool([0,2,5,8],first)
    assert [sparse['panels'][j][2] for j in (2,5,8)]==[1,4,7]
    singleton=pool([0,8],first)
    assert singleton['panels'][8][2]==7
    filled=pool([0,*range(2,10)],first)
    assert filled['panels'][9][2]==0
    revived=pool(range(10),filled)
    assert revived['owners'][1][2]!=revived['owners'][2][2]
    assert pool(range(10),revived)==revived
    print('sparse palettes, aliases and panel reuse OK')

if __name__=='__main__':verify_compaction()


def verify_coach_title():
    from bus_render import coach_title,coach_head,COACH_ASPECT,COACH_RISE,number,card_text
    from bus_pack import geometry
    skin=geometry(4,coach=True)['bones'][0]['cubes'][7]
    assert abs(skin['size'][1]/skin['size'][0]-COACH_ASPECT)<.0001
    chars=list(coach_title())
    assert ''.join(ch for ch,*_ in chars)=='城际巴士站'
    im=coach_head('机场高速口',None)
    for (_,x,y,a),(_,u,v,b) in zip(chars,reversed(chars)):
        assert abs(x+u-255)<.001 and y==v and a==-b
        assert 0<y<COACH_RISE and 5 in im.crop((int(x)-10,int(y)-9,int(x)+10,int(y)+9)).tobytes()
    from unittest.mock import patch
    for route in ('323路区间','178路支线'):
        with patch('bus_render.card_text',wraps=card_text) as draw:
            tile=number(route)
            assert ''.join(c.args[1] for c in draw.call_args_list if c.kwargs.get('numeric'))==route[:3]
            assert len(tile.getcolors())==6

if __name__=='__main__':verify_coach_title()


def verify_shared_names():
    from bus_render import header,coach_head,coach_panel,RED,BLUE
    for name in ('机场高速口','一','CT中心','青年大街304巷','临东站','临东国际机场航站楼公交停车场'):
        regular=header(name,()).convert('RGB').crop((16,66,240,118))
        coach=coach_head(name,None).convert('RGB').crop((16,103,240,155))
        assert regular.tobytes()==coach.tobytes(),name
    for name in ('中金启城','临东','机场高速口'):
        ink=header(name,()).crop((16,68,240,100)).point(lambda v:255 if v==6 else 0)
        l,_,r,_=ink.getbbox()
        assert l<=6 and r>=218,(name,l,r)
    for n in (2,14,35,80):
        tiles=coach_panel(['241',['临东站']*n,n-1,False,[]])
        assert BLUE in tiles[0].crop((32,195,224,201)).tobytes()
        assert RED in tiles[2].crop((32,195,224,201)).tobytes()

if __name__=='__main__':verify_shared_names()
