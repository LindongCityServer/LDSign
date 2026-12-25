from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote
from PIL import Image
import bus
from bus_render import render,MESSAGES

def verify():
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
            sheet=render(name,[[*routes[k][:2],i,start,[]] for k,i,start in items])
            for tile,key in enumerate(a['tiles'][str(j)]):
                im=Image.open(bus.CACHE/(key+'.png'))
                assert im.mode=='P' and len(im.getpalette())==3*len(im.getcolors())
                x,y=tile%3*660,tile//3*660
                sheet.info['transparency']=0
                assert im.convert('RGBA').tobytes()==sheet.crop((x,y,x+660,y+660)).resize((576,576),0).convert('RGBA').tobytes()
        assert a['tiles']['1'][0]==a['tiles']['2'][0]
        rows=[r for r in rows if r['name']!=routes[keys[1]][0]]
        src.write_bytes(bus.encode(dict(data=rows)))
        assert bus.compile_bus(root,log)==2
        b=bus.load()
        assert b['slots']==a['slots'] and b['hashes'][:2]==a['hashes'][:2] and not any(b['dual'])
        im=Image.open(bus.CACHE/(b['tiles']['3'][1]+'.png'))
        assert im.convert('RGBA').tobytes()==render('临东站',[]).crop((660,0,1320,660)).resize((576,576),0).convert('RGBA').tobytes()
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
            assert len(result['tiles']['4'])==7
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
