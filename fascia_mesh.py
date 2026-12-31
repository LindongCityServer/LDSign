"""Pack complete straight runs into shared cuboids, never adding hidden faces."""
from itertools import combinations

def pack(walls):
    # A face fixes three bounds. Opposite or adjacent faces can determine
    # the remaining bound. No splitting, rotation or overlap of visible faces.
    edges={}
    for (x,y,w,h),faces in walls.items():
        for f in faces:
            edges[(x if f!='east' else None,y if f!='down' else None,
                   x+w if f!='west' else None,y+h if f!='up' else None)]=f
    def sides(l,t,r,b):
        return ((l,t,r,None),(l,None,r,b),(l,t,None,b),(None,t,r,b))
    options={}
    for a,b in combinations(edges,2):
        if edges[a]==edges[b]:continue
        if any(u!=v and u is not None and v is not None for u,v in zip(a,b)):continue
        rect=tuple(v if u is None else u for u,v in zip(a,b))
        l,t,r,d=rect
        if l<r and t<d:
            options[rect]=[e for e in sides(*rect) if e in edges]
    # Solve each connected set independently. A selected cuboid can omit
    # faces already covered by another one. Singleton faces cost one each.
    from functools import lru_cache
    neighbors={e:set() for e in edges}
    for rect,runs in options.items():
        for e in runs:neighbors[e].add(rect)
    @lru_cache(None)
    def solve(group):
        if not group:return ()
        e=min(group,key=lambda a:(len(neighbors[a]),str(a)))
        best=(None,)+solve(group-{e})
        for rect in sorted(neighbors[e]):
            taken=group.intersection(options[rect])
            if len(taken)<2:continue
            result=((rect,taken),)+solve(group-taken)
            if len(result)<len(best):best=result
        return best
    left=set(edges)
    for start in edges.copy():
        if start not in left:continue
        group={start}
        todo=[start]
        while todo:
            for rect in neighbors[todo.pop()]:
                for e in options[rect]:
                    if e not in group:
                        group.add(e)
                        todo.append(e)
        left-=group
        for item in solve(frozenset(group)):
            if item:
                (l,t,r,b),taken=item
                yield (l,t,r-l,b-t),[edges.pop(e) for e in sorted(taken,key=str)]
        solve.cache_clear()
    for (l,t,r,b),f in edges.items():
        if l is None:l=r-1
        if t is None:t=b-1
        if r is None:r=l+1
        if b is None:b=t+1
        yield (l,t,r-l,b-t),[f]


def outline(cells,x,y,width,height):
    """Read neighbours outside the tile, so tile seams never get end caps."""
    walls={}
    for face,dx,dy in [('up',0,-1),('down',0,1),('west',-1,0),('east',1,0)]:
        lines,length=(width,height) if dx else (height,width)
        for i in range(lines):
            first=None
            for j in range(length+1):
                col,row=(i,j) if dx else (j,i)
                u,v=x+col,y+row
                if j<length and cells[u,v] and not cells[u+dx,v+dy]:
                    if first is None:first=j
                elif first is not None:
                    rect=(i,first,1,j-first) if dx else (first,i,j-first,1)
                    walls.setdefault(rect,[]).append(face)
                    first=None
    yield from pack(walls)
