"""Compose large batches of single-line labels from exact client-rendered ink masks."""
import io,struct,zlib,re
from functools import lru_cache
from PIL import Image
from gb_render import split
from gb_bake import planes

def chunk(tag,data):
    return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data))

def compositor(render):
    @lru_cache(maxsize=16)
    def base(i,c,n,ascii_only):
        def sample(text):
            row=[i,[text],c,0,1]
            im=render.scene(row)[0]
            raw=split(im,c)[0]
            pic=Image.open(io.BytesIO(raw))
            assert pic.size==(192,64) and raw[24:26]==bytes((1,3))
            # Pack pixels as one integer including PNG's zero filter bytes.
            b=pic.tobytes().translate(bytes([0,255])+bytes(254))
            bits=Image.frombytes('L',pic.size,b).convert('1').tobytes()
            return int.from_bytes(b''.join(b'\0'+bits[j:j+24] for j in range(0,len(bits),24)),'big'),raw,im
        # An empty Chinese-width row would use Latin spacing. A non-ASCII
        # sentinel in the opposite half keeps the same layout while sampling.
        if ascii_only:
            blank,raw,im=sample(' '*n)
        else:
            a,raw,im=sample('路'+' '*(n-1))
            b=sample(' '*(n-1)+'路')[0]
            blank=a&b
        head=raw[:33]+chunk(b'PLTE',bytes(Image.open(io.BytesIO(raw)).getpalette())[:6])
        return blank,head,planes(im),sample

    @lru_cache(maxsize=4096)
    def ink(i,c,n,latin,j,ch):
        blank,_,_,sample=base(i,c,n,latin)
        s=[' ']*n
        if not latin and ch.isascii():
            guard=n-1 if j<n//2 else 0
            s[guard]='路'
            mask=sample(''.join(s))[0]
        else:mask=blank
        s[j]=ch
        return sample(''.join(s))[0]&~mask

    def compose(row):
        i,vals,c=row[:3]
        if len(row)!=5 or (i,c) not in {('6',0),('6',5),('37',1)}:return
        s=vals[0];n=len(s)
        if not 3<=n<=16 or s in ('建业街','北四环') or not re.fullmatch(r'[a-zA-Z0-9 \u4e00-\u9fff]+',s):return
        latin=s.isascii()
        blank,head,bounds,_=base(i,c,n,latin)
        bits=blank
        for j,ch in enumerate(s):
            if ch!=' ':bits|=ink(i,c,n,latin,j,ch)
        return bounds,[head+chunk(b'IDAT',zlib.compress(bits.to_bytes(1600,'big'),3))+chunk(b'IEND',b'')]
    return compose
