"""Read persisted references from a stopped world, without copying it."""
import json,re,sys,struct,warnings
from pathlib import Path

def palette_refs(v,nb,guide=False):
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
            if guide:
                name=t.compound['name'].py_str
                if re.fullmatch(r'ldsy:panel\d+',name):name='ldsy:gb0'
                m=re.fullmatch(r'ldsy:gb(\d+)',name)
            if m and j in used:
                for pos in range(4096):
                    if not bits or (words[pos//per]>>(bits*(pos%per)))&((1<<bits)-1)==j:
                        states=t.compound.get('states',{})
                        if guide:
                            yield int(m[1])*16+int(getattr(states.get('ldsy:slot'),'py_int',0)),pos
                            continue
                        yield int(m[1]),int(m[0][-1]),pos,int(getattr(states.get('ldsy:panel'),'py_int',0))

def legacy_mount(db,nb,pos,row):
    # Only pre-alignment, unedited drafts need a backing check. No persistent position index.
    x,y,z=pos
    for delta in (0,1,3,2):
        d=(row[3]+delta)%4
        dx,dz=((0,-1),(-1,0),(0,1),(1,0))[d]
        a,c=x-dx,z-dz
        try:v=db.get(struct.pack('<iiBb',a//16,c//16,47,y//16))
        except KeyError:continue
        if v[0] not in (8,9) or not v[1]:continue
        off=3 if v[0]==9 else 2
        bits=v[off]>>1
        off+=1
        idx=0
        if bits:
            per=32//bits
            n=(a%16)*256+(c%16)*16+y%16
            idx=(struct.unpack_from('<I',v,off+4*(n//per))[0]>>(bits*(n%per)))&((1<<bits)-1)
            off+=4*(4095//per+2)
        for _ in range(idx+1):
            t,size=nb.load(v[off:],compressed=False,little_endian=True,offset=True,string_decoder=nb.utf8_escape_decoder)
            off+=size
        name=t.compound['name'].py_str
        if name in ('ldsy:pole','mtc:ts_post'):return row[:3]+[d,1]
        if re.fullmatch('roadstuff:zz[1-9]',name) or re.search(':(.*)(pole|ganzi|_post|_rod|_fence|iron_bars|_pillar)',name,re.I):
            return row[:3]+[d,2]
    return row

class GuideScan:
    # Consume references in the existing stopped-world pass. Ignore stale palette entries.
    def __init__(self):
        self.complete=False
        self.fascia=[]
        self.slots=set()
        self.anchors=set()
        self.actors=[]
        # Canonical rows are read-only during reconciliation. Bound distinct keys.
        self._rows={}
    def observe(self,k,v,nb,db=None):
        if k==b'DynamicProperties' and b'ldsy:fas_' in v:
            for match in re.finditer(rb'\{"row":\[',v):
                try:
                    obj,_=json.JSONDecoder().raw_decode(v[match.start():match.start()+2048].decode('utf8','replace'))
                    if 'd' in obj:self.fascia.append(obj['row'])
                except ValueError:pass
        if b'ldsy:fas_wait_' in v:
            for match in re.finditer(rb'\{"fascia":',v):
                try:
                    item,_=json.JSONDecoder().raw_decode(v[match.start():match.start()+2048].decode('utf8','replace'))
                    self.fascia.append(item['fascia'])
                except (ValueError,KeyError):pass
        if b'ldsy:gb' not in v and b'ldsy:panel' not in v:return
        if len(k) in (10,14) and k[-2]==47:
            x,z=struct.unpack_from('<ii',k)
            y=struct.unpack('b',k[-1:])[0]
            for slot,pos in palette_refs(v,nb,True):
                if slot:self.slots.add(slot)
                else:self.anchors.add((16*x+pos//256,16*y+pos%16,16*z+pos//16%16))
        elif k.startswith(b'actorprefix') and b'ldsy:gbrow' in v:
            import math
            t=nb.load(v,compressed=False,little_endian=True,string_decoder=nb.utf8_escape_decoder).compound
            if t['identifier'].py_str!='ldsy:gb_preview':return
            props=t['DynamicProperties']['cbb6be12-6b37-4448-9522-662cd94aa300']
            pos=tuple(math.floor(n.py_float) for n in t['Pos'])
            raw=props['ldsy:gbrow'].py_str
            row=self._rows.get(raw)
            if row is None:
                row=json.loads(raw)
                if len(self._rows)<64:self._rows[raw]=row
            if db is not None and row[4]==16 and 'ldsy:draft' in props and 'ldsy:aligned' not in props:
                row=legacy_mount(db,nb,pos,row)
            self.actors.append((pos,row))
    def pending(self):
        self._rows.clear()
        return [r for pos,r in self.actors if pos in self.anchors]

def scan(server,world,replaced,locations,guides=None):
    pending=[]
    source=server/'worlds'/world/'db'
    if not (source/'CURRENT').exists():return None,[]
    try:
        lib=server.parent.parent/'EastGarden/lib'
        if lib.is_dir() and str(lib) not in sys.path:sys.path.append(str(lib))
        import leveldb,amulet_nbt as nb
        refs={0}
        # Keep decoded requests even if a later block scan fails.
        blocks={}
        replacements={}
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',FutureWarning)
            db=leveldb.LevelDB(str(source.resolve()),create_if_missing=False)
            chunks=0
            try:
                for k,v in db.items():
                    if guides is not None:guides.observe(k,v,nb,db)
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
            if guides is not None:guides.complete=True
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
        return None,pending
