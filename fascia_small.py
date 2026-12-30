"""Reuse the original 3-D channel edges and texture on single-row fascia."""
def compact(shapes,sizes,geos,key,solid):
    walls=[]
    for lower in (False,True):
        for col in range(7):
            model=shapes[16+geos.index(key(7,col,lower))]
            for c in model['bones'][0]['cubes']:
                a,b,z=c['origin']
                if z!=4.25 or 'north' in c['uv']:continue
                # Source artwork is centred at 432, 93.
                walls.append((col*16+a+8-56,b+(0 if lower else 16)-20.375,c))
    for w,i in sizes:
        cubes=[]
        for y in (0,3.75,7.5,11.25,15):
            faces=['north','south','up','down']
            if not i:faces.append('west')
            if i==w-1:faces.append('east')
            cubes.append(dict(origin=[-8,y,6],size=[16,1,1],uv=solid(faces)))
        for px in ([-8,7] if i==w-1 else [-8]):
            cubes.append(dict(origin=[px,0,7],size=[1,16,1],uv=solid(['north','south','east','west','down','up'])))
        def plane(a,b,width,h,z,depth,mat):
            l=max(a,-8)
            r=min(a+width,8)
            if r<=l:return
            u=(l-a)*128/width
            du=(r-l)*128/width
            cubes.append(dict(origin=[l,b,z],size=[r-l,h,depth],uv={
                'north':dict(uv=[u,0],uv_size=[du,128],material_instance=mat),
                'south':dict(uv=[u+du,0],uv_size=[-du,128],material_instance=mat)}))
        s={1:.15625,2:.34375}.get(w,.5)
        cx=8*w-16*i-8
        cy=10.25
        depth=1.5*s
        plane(cx-46.5*s,cy-9.875*s,91*s,19.5*s,6-depth,depth,'mark')
        plane(-8,0,16,6.5,5.75,.125,'ink')
        for x,y,c in walls:
            a=cx+s*x
            b=a+c['size'][0]*s
            if b<=-8 or a>=8:continue
            uv=c['uv'].copy()
            if a< -8:uv.pop('east',None)
            if b>8:uv.pop('west',None)
            if uv:cubes.append(dict(origin=[max(-8,a),cy+y*s,6-depth],
                size=[min(8,b)-max(-8,a),c['size'][1]*s,depth],uv=uv))
        desc=dict(shapes[0]['description'],identifier='geometry.ldsy_fascia'+str(len(shapes)))
        bones=[dict(name='board'+str(j),pivot=[0,0,0],cubes=cubes[j:j+96]) for j in range(0,len(cubes),96)]
        shapes.append(dict(description=desc,bones=bones))
