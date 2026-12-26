"""Read persisted references from a stopped world, without copying it."""
import json,re,sys,struct,warnings
from pathlib import Path

def palette_refs(v,nb):
    if v[0] not in (8,9):raise ValueError('unknown subchunk')
    offset=3 if v[0]==9 else 2
    for _ in range(v[1]):
        bits=v[offset]>>1
        offset+=1
        used={0}
        count=1
        if bits:
            per=32//bits
            size=4095//per+1
            words=struct.unpack_from(f'<{size}I',v,offset)
            offset+=4*size
            count=struct.unpack_from('<I',v,offset)[0]
            offset+=4
            used={(words[i//per]>>(bits*(i%per)))&((1<<bits)-1) for i in range(4096)}
        for j in range(count):
            t,n=nb.load(v[offset:],compressed=False,little_endian=True,offset=True,string_decoder=nb.utf8_escape_decoder)
            offset+=n
            m=re.fullmatch(r'ldsy:bus(\d+)_[0-4]',t.compound['name'].py_str)
            if m and j in used:
                for pos in range(4096):
                    if not bits or (words[pos//per]>>(bits*(pos%per)))&((1<<bits)-1)==j:
                        states=t.compound.get('states',{})
                        yield int(m[1]),int(m[0][-1]),pos,int(getattr(states.get('ldsy:panel'),'py_int',0))

def scan(server,world,replaced,locations):
    source=server/'worlds'/world/'db'
    if not (source/'CURRENT').exists():return None,[]
    try:
        lib=server.parent.parent/'EastGarden/lib'
        if lib.is_dir() and str(lib) not in sys.path:sys.path.append(str(lib))
        import leveldb,amulet_nbt as nb
        refs={0}
        pending=[]
        blocks={}
        replacements={}
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',FutureWarning)
            db=leveldb.LevelDB(str(source.resolve()),create_if_missing=False)
            chunks=0
            try:
                for k,v in db.items():
                    if len(k) in (10,14) and k[-2]==47:
                        chunks+=1
                        if b'ldsy:bus' in v:
                            x,z=struct.unpack_from('<ii',k)
                            y=struct.unpack('b',k[-1:])[0]
                            dim=struct.unpack_from('<i',k,8)[0] if len(k)==14 else 0
                            for slot,layer,pos,panel in palette_refs(v,nb):
                                base=(dim,16*x+pos//256,16*y+pos%16-layer,16*z+pos//16%16)
                                blocks.setdefault(base,{})[layer]=(slot,panel)
                    else:
                        if b'ldsy:bus' in v:refs.update(map(int,re.findall(rb'ldsy:bus(\d+)_[0-4]',v)))
                        if b'ldsy:bus_pending_' in v:
                            found=False
                            for match in re.finditer(rb'\{"dim":',v):
                                obj,_=json.JSONDecoder().raw_decode(v[match.start():].decode('utf8','replace'))
                                if 'slot' in obj:
                                    found=True
                                    refs.add(obj['slot'])
                                    continue
                                if 'row' in obj:
                                    found=True
                                    pending.append(obj['row'])
                                    loc=obj['loc']
                                    dim={'minecraft:overworld':0,'minecraft:nether':1,'minecraft:the_end':2}.get(obj['dim'])
                                    replacements[dim,loc['x'],loc['y'],loc['z']]=obj['row']
                            if not found:raise ValueError('unknown pending format')
            finally:db.close(compact=False)
            if not chunks:raise ValueError('no subchunks')
        from bus import load
        state=load()
        if 'panels' not in state:return None,pending
        lookup={tuple(zip(o,p)):j for j,(o,p) in enumerate(zip(state['owners'],state['panels']))}
        for base,layers in blocks.items():
            if len(layers)!=5:raise ValueError('incomplete pole')
            slot=lookup[tuple(layers[i] for i in range(1,4))]
            locations[base]=(slot,layers[4][0])
            row=replacements.get(base)
            if row and row!=state['slots'][slot]:
                replaced.append((slot,row))
                continue
            refs.add(slot)
        print('[LDSign] bus references',sorted(refs),'pending',len(pending),flush=True)
        return refs,pending
    except Exception as exc:
        print('[LDSign] retain all bus slots:',exc,flush=True)
        return None,[]
