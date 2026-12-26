from gb_fast import *
from gb_render import browser
import random
if __name__=='__main__':
    rng=random.Random(101)
    with browser() as r:
     f=compositor(r)
     for i,c in [('6',5),('6',0),('37',1)]:
      for n in range(3,17):
       for chars in ['临东路123456789','ABC012345','北京建业街路']:
        s=''.join(rng.choices(chars,k=n))
        row=[i,[s],c,0,1]
        a=f(row)
        if a:
         b=Image.open(io.BytesIO(a[1][0])).convert('RGB')
         ref=Image.open(io.BytesIO(r(row))).convert('RGB')
         assert b.tobytes()==ref.tobytes(),(row,b.getpixel((3,3)),ref.getpixel((3,3)))
    print('mask replay OK')
