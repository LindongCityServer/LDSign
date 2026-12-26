"""Local sign editor. Only exports recipes, never writes to the game directory."""
import io,json,tkinter as tk
from tkinter import ttk,filedialog,messagebox
from PIL import Image,ImageTk
from gb_studio import ROOT,paint,SIZES
DICT=json.loads((ROOT/'gb/pinyin.json').read_bytes())
def roman(text):
    suffix=''
    for word,abbr in [('大道','AVE.'),('街道','ST.'),('公路','HWY.'),('大街','ST.'),('街','ST.'),('路','RD.'),('巷','LN.')]:
        if text.endswith(word) and len(text)>len(word):
            text,suffix=text[:-len(word)],' '+abbr
            break
    out=''
    while text:
        hit=max((k for k in DICT['phrases'] if text.startswith(k)),key=len,default='')
        out+=DICT['phrases'].get(hit,DICT['chars'].get(text[0],text[0]))
        text=text[len(hit) or 1:]
    return (out+suffix).upper()

class Editor:
    def __init__(self,root):
        self.root=root;root.title('LDSign   /   路牌设计')
        self.v={};self.rows=[]
        frame=ttk.Frame(root,padding=18);frame.pack(fill='both',expand=True)
        ttk.Label(frame,text='路牌设计',font=('Microsoft YaHei',17,'bold')).grid(row=0,column=0,columnspan=2,sticky='w',pady=8)
        def field(i,key,title,value,opts=None):
            value=tk.StringVar(value=value);self.v[key]=value
            ttk.Label(frame,text=title).grid(row=i,column=0,sticky='w',padx=(0,14))
            widget=ttk.Entry(frame,textvariable=value,width=27) if not opts else ttk.Combobox(frame,textvariable=value,values=opts,width=25,state='readonly')
            widget.grid(row=i,column=1,pady=3,sticky='ew')
        field(1,'name','设计名','铁工二街')
        field(2,'size','尺寸','3×2',SIZES)
        field(3,'color','配色','蓝底白字',['蓝底白字','绿底白字','棕底白字','白底黑字'])
        for i,prefix,title,default,heading in [(4,'','正面','铁工二街','南'),(7,'b','背面','北站路','北')]:
            field(i,prefix+'cn',title+'路名',default)
            field(i+1,prefix+'en',title+'英文',roman(default))
            field(i+2,prefix+'dir',title+'方位',heading,['东','南','西','北','无'])
            self.v[prefix+'cn'].trace_add('write',lambda *a,p=prefix:self.v[p+'en'].set(roman(self.v[p+'cn'].get())))
        field(10,'type','背面处理','双面',['双面','铝板','铝板及支架'])
        field(11,'finish','表面','全新',['全新','褪色','污渍'])
        field(12,'orientation','牌面朝向','北',['北','西','南','东'])
        field(13,'radius','安装','独立',['独立','细杆','方杆','粗杆','墙面'])
        for n,(k,l) in enumerate([('x','文字左右'),('y','文字上下'),('arrow','箭头左右'),('gap','图文间距')],14):
            field(n,k,l,'0')
        field(19,'route','编号（选填）','')
        self.shiny=tk.BooleanVar(value=True)
        ttk.Checkbutton(frame,text='低粗糙度反光材质',variable=self.shiny).grid(row=18,columnspan=2,sticky='w')
        self.preview=tk.Canvas(frame,width=660,height=490,bg='#142833',highlightthickness=0)
        self.preview.grid(row=0,column=2,rowspan=16,columnspan=3,padx=(22,0))
        self.status=ttk.Label(frame,text='');self.status.grid(row=16,column=2,columnspan=3,sticky='w',padx=22)
        self.shiny.trace_add('write',self.refresh)
        for v in self.v.values():v.trace_add('write',self.refresh)
        for n,(text,callback) in enumerate([('加入清单',self.add),('撤销上一项',self.undo),('导出设计 JSON',self.export)]):
            ttk.Button(frame,text=text,command=callback).grid(row=17,column=n+2,padx=6)
        self.refresh()
    def read(self):
        v={k:a.get().strip() for k,a in self.v.items()}
        def face(p):
            return [v[p+'cn'],v[p+'en'],v[p+'dir'].replace('无','')]
        o=dict(name=v['name'],size=v['size'],finish={'全新':'new','褪色':'faded','污渍':'dirty'}[v['finish']],
               reflect=self.shiny.get(),hardware=v['type']=='铝板及支架')
        if v["route"]:o["route"]=v["route"].upper()
        for k in ('x','y','arrow','gap'):o[k]=int(v[k])
        if v['type']=='双面':o['back']=face('b')
        return ['AJ',face(''),'蓝绿棕--白'.index(v['color'][0]),'北西南东'.index(v['orientation']),dict(独立=16,细杆=1,方杆=2,粗杆=3,墙面=8)[v['radius']],0,None,o]
    def refresh(self,*_):
        self.preview.delete('all');self.photos=[]
        try:
            row=self.read()
            for j in range(2 if 'back' in row[7] else 1):
                im=Image.open(io.BytesIO(paint(row,bool(j)))).convert('RGB')
                scale=min(620/im.width,211/im.height)
                self.photos.append(ImageTk.PhotoImage(im.resize((int(scale*im.width),int(scale*im.height)),Image.Resampling.NEAREST)))
                self.preview.create_image(330,130+235*j,image=self.photos[-1])
            self.status.configure(text=f'已加入 {len(self.rows)} 款    ·    修改中文后可手动修正英文')
            return row
        except Exception as e:self.status.configure(text=str(e))
    def add(self):
        row=self.refresh()
        if not row:return
        if any(r[7]['name']==row[7]['name'] for r in self.rows):return messagebox.showwarning('重名','请修改设计名。')
        self.rows.append(row);self.refresh()
    def undo(self):
        if self.rows:self.rows.pop()
        self.refresh()
    def export(self):
        if not self.rows:self.add()
        if not self.rows:return
        name=filedialog.asksaveasfilename(defaultextension='.json',filetypes=[('LDSign','*.json')])
        if name:
            with open(name,'w',encoding='utf8') as f:json.dump(self.rows,f,ensure_ascii=False,indent=2)
if __name__=='__main__':
    root=tk.Tk();Editor(root);root.mainloop()
