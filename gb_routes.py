"""Lossless 12x36 strips across all four classes. No per-number textures."""
from gb_render import D,browser,example
from PIL import Image
import io,zipfile
def build():
    bank={};lookup=[]
    import os
    from pathlib import Path
    cache=os.environ.get('ROUTE_TEST_CACHE')
    with browser() as render,zipfile.ZipFile(D/'routes.zip','w',zipfile.ZIP_DEFLATED) as z:
        for prefix,c in zip('GSXY',[3,4,5,5]):
            frame=None
            for n in range(1000):
                v=[str(n).zfill(3)]+([] if prefix=='G' else [prefix])
                file=Path(cache)/(prefix+str(n)+'.png') if cache else None
                raw=file.read_bytes() if file and file.exists() else render(['5',v,c,0,1])
                if file and not file.exists():file.write_bytes(raw)
                im=Image.open(io.BytesIO(raw))
                if frame is None:
                    frame=im.copy()
                    frame.paste(0,(12,10,116,54))
                trial=frame.copy()
                for x in range(16,112,12):
                    tile=im.crop((x,14,x+12,50))
                    idx=bank.setdefault(tile.tobytes(),len(bank))
                    lookup.append(chr(0x4000+idx))
                    trial.paste(tile,(x,14))
                assert trial.tobytes()==im.tobytes(),(prefix,n)
            print(prefix,len(bank),flush=True)
        assert len(bank)<=16384
        z.writestr('index',''.join(lookup).encode())
        for i,data in enumerate(bank):
            if i%64==0:
                page=Image.new('P',(96,288));page.putpalette(bytes.fromhex('000000FFFFFF'))
            page.paste(Image.frombytes('L',(12,36),data),(12*(i%8),36*(i//8%8)))
            if i%64==63 or i==len(bank)-1:
                out=io.BytesIO();page.save(out,'PNG',bits=1,transparency=0,optimize=True)
                z.writestr(str(i//64)+'.png',out.getvalue())
if __name__=='__main__':build()
