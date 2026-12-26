from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote
from PIL import Image
import bus
from bus_render import Renderer,MESSAGES,service,price,stops,marked,station_box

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
    from PIL import ImageChops
    def image(*args):return service('甲','乙',*args).convert('RGB')
    for args,box in [(([], '', '2元'),(18,0,135,25)),(([], '05:30-22:45',''),(139,25,368,65)),((line['times'],'',''),(139,25,368,65))]:
        diff=ImageChops.difference(image([], '', ''),image(*args)).getbbox()
        assert diff and box[0]<=diff[0]<diff[2]<=box[2] and box[1]<=diff[1]<diff[3]<=box[3],diff
    for size in range(2,81):
        rows=(size+1)//2
        for i in range(size//2):
            l,t,r,b=station_box(i,size)
            x,y,u,v=station_box(i+rows,size)
            assert (t,b)==(y,v) and l-24==189-r==x-196==361-u==9
            assert 8<=y<v<=239
            if i:assert station_box(i-1,size)[3]+2<=t
    seq=['甲乙']*17
    base=stops(seq)
    assert base.crop(station_box(8,17)).getcolors()!=[(147*13,1)]
    assert base.crop(station_box(17,18)).getcolors()==[(147*13,1)]
    assert marked(base,9,17).tobytes()!=base.tobytes()
    assert base.getpixel((21,30))==5
    assert base.getpixel((21,36))==2

def verify():
    verify_fares()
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
        assert len(set(MESSAGES))==len(MESSAGES)>=6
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
