"""Pack the entire outline before clipping it to the actual small sign tiles."""
from fascia_mesh import outline

def compact(shapes,sizes,cells,solid):
    walls=list(outline(cells,16,5,182,39))
    for w,i in sizes:
        cubes=[]
        for y in (0,3,6,9,12,15):
            faces=['north','south','up','down']
            if not i:faces.append('west')
            if i==w-1:faces.append('east')
            cubes.append(dict(origin=[-8,y,6],size=[16,1,1],uv=solid(faces)))
        for px in ([-8,-.5,7] if i==w-1 else [-8,0]):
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
        for (x,y,width,h),faces in walls:
            a=cx+s*(x/2-46.5)
            b=a+width*s/2
            if b<=-8 or a>=8:continue
            uv=solid(faces,False)
            if a< -8:uv.pop('east',None)
            if b>8:uv.pop('west',None)
            if uv:cubes.append(dict(origin=[max(-8,a),cy+(9.625-(y+h)/2)*s,6-depth],
                size=[min(8,b)-max(-8,a),h*s/2,depth],uv=uv))
        desc=dict(shapes[0]['description'],identifier='geometry.ldsy_fascia'+str(len(shapes)))
        bones=[dict(name='board'+str(j),pivot=[0,0,0],cubes=cubes[j:j+96]) for j in range(0,len(cubes),96)]
        shapes.append(dict(description=desc,bones=bones))
