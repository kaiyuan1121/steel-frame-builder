"""读平面图软件: 选DXF/DWG识别平面区域, 提取轴网柱梁编号截面标高, 清单预览可改导出JSON/CSV. 不连Tekla"""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import ezdxf, re, json, csv, os, collections
def sheets(path):
    doc=ezdxf.readfile(path); out=[]
    for e in doc.modelspace():
        if e.dxftype()=='TEXT' and ('平面布置图' in e.dxf.text or '结构布置图' in e.dxf.text):
            if any(k in e.dxf.text for k in ('楼梯','节点','详图','楼承板','基础','锚栓')): continue
            out.append((e.dxf.text.strip(),round(e.dxf.insert.x),round(e.dxf.insert.y)))
    return out
def elevations(path):
    doc=ezdxf.readfile(path); out=[]
    for e in doc.modelspace():
        if e.dxftype()=='TEXT' and '梁顶标高' in e.dxf.text:
            out+=[float(x) for x in re.findall(r'(\d+\.\d+)m',e.dxf.text)]
    return sorted(set(out))
BEAM_LAYERS=('梁构件','STLayerSet-Beam')
COL_LAYERS=('柱构件','STLayerSet-Col')
def _text(e):
    t=getattr(e.dxf,'text','') or ''
    return re.sub(r'\\[A-Za-z][^;]*;|[{}]','',t).strip().upper()
def members(path):
    doc=ezdxf.readfile(path); msp=doc.modelspace()
    labels=[]
    for e in msp:
        if e.dxftype() in ('TEXT','MTEXT'):
            t=_text(e)
            if re.match(r'^(GKL|GL|GKZ|GZ|KZ|XGZ|XGL)\d+(-\d+)?$',t):
                labels.append((t,e.dxf.insert.x,e.dxf.insert.y))
    def nearest(mx,my,kind='beam',seg=None):
        pool=[a for a in labels if a[0].startswith(('GKZ','GZ','KZ','XGZ'))] if kind=='column' else [a for a in labels if a[0].startswith(('GKL','GL','XGL'))]
        if not pool: return '?无编号',99999
        def dist(a):
            x,y=a[1],a[2]
            if seg:
                (sx,sy),(tx,ty)=seg; dx,dy=tx-sx,ty-sy; L2=dx*dx+dy*dy
                u=0 if L2==0 else max(0,min(1,((x-sx)*dx+(y-sy)*dy)/L2))
                return ((x-(sx+u*dx))**2+(y-(sy+u*dy))**2)**.5
            return ((x-mx)**2+(y-my)**2)**.5
        a=min(pool,key=dist); d=dist(a)
        return (a[0] if d<3000 else '?不确定超距'),d
    out=[]; uncertain=[]; short=[]
    for e in msp:
        layer=e.dxf.layer
        if layer in COL_LAYERS and e.dxftype()=='INSERT':
            x,y=e.dxf.insert.x,e.dxf.insert.y; label,d=nearest(x,y,'column')
            out.append({'kind':'column','layer':layer,'start':[round(x),round(y)],'end':[round(x),round(y)],'length':0,'label':label}); continue
        if layer not in BEAM_LAYERS+COL_LAYERS: continue
        if e.dxftype()=='LINE':
            pts=[(e.dxf.start.x,e.dxf.start.y),(e.dxf.end.x,e.dxf.end.y)]
        elif e.dxftype()=='LWPOLYLINE':
            pts=[(q[0],q[1]) for q in e.get_points()]
            if len(pts)<2: continue
            pts=[pts[0],pts[-1]] if pts[0]!=pts[-1] else [pts[0],pts[len(pts)//2]]
        else: continue
        (sx,sy),(tx,ty)=pts; L=((sx-tx)**2+(sy-ty)**2)**.5
        if L<200: uncertain.append(('短段',layer,round(L))); continue
        if abs(sx-tx)>50 and abs(sy-ty)>50: uncertain.append(('斜线',layer,round(L))); continue
        label,d=nearest((sx+tx)/2,(sy+ty)/2,'column' if layer in COL_LAYERS else 'beam',seg=((sx,sy),(tx,ty)))
        (short if L<500 else out).append({'kind':'column' if layer in COL_LAYERS else 'beam','layer':layer,
          'start':[round(sx),round(sy)],'end':[round(tx),round(ty)],'length':round(L),'label':label,'_d':round(d)})
    if out:
        # 选编号能对上的最密分块,避免选中详图区(编号全超距)
        buckets=collections.Counter((m['start'][0]//100000,m['start'][1]//100000) for m in out)
        labeled=collections.Counter((m['start'][0]//100000,m['start'][1]//100000) for m in out if not m['label'].startswith('?'))
        if sum(labeled.values())<len(out)//2:
            best=max(buckets,key=lambda b:(labeled.get(b,0),buckets[b]))
            out=[m for m in out if (m['start'][0]//100000,m['start'][1]//100000)==best]
        xs=[m['start'][0] for m in out]+[m['end'][0] for m in out]; ys=[m['start'][1] for m in out]+[m['end'][1] for m in out]
        for m in short:
            mx=(m['start'][0]+m['end'][0])/2; my=(m['start'][1]+m['end'][1])/2
            if min(xs)-1000<=mx<=max(xs)+1000 and min(ys)-1000<=my<=max(ys)+1000 and m['_d']<1500 and not m['label'].startswith('?'):
                out.append(m)
            else:
                uncertain.append(('短段',m['layer'],m['length']))
        for m in out: m.pop('_d',None)
        ox=min(min(m['start'][0],m['end'][0]) for m in out); oy=min(min(m['start'][1],m['end'][1]) for m in out)
        for m in out:
            m['start']=[m['start'][0]-ox,m['start'][1]-oy]; m['end']=[m['end'][0]-ox,m['end'][1]-oy]
    return out,uncertain
class App(tk.Tk):
    def __init__(self):
        super().__init__(); self.title('读平面图清单'); self.geometry('1000x650')
        tk.Button(self,text='打开DXF/DWG',command=self.open,height=2).pack(fill='x',pady=6)
        self.info=tk.Label(self,text='选文件后出清单, 双击行可改截面'); self.info.pack()
        self.sheet_box=ttk.Combobox(self,values=[]); self.sheet_box.pack(fill='x')
        self.tree=ttk.Treeview(self,columns=('kind','label','start','end','length'),show='headings')
        for c in ('kind','label','start','end','length'): self.tree.heading(c,text=c)
        self.tree.pack(fill='both',expand=True); self.tree.bind('<Double-1>',self.edit)
        tk.Button(self,text='导出JSON',command=lambda:self.export('json')).pack(side='left',pady=6)
        tk.Button(self,text='导出Excel(CSV)',command=lambda:self.export('csv')).pack(side='left',pady=6)
        self.data=[]
    def open(self):
        p=filedialog.askopenfilename(filetypes=[('图纸','*.dxf *.dwg')])
        if not p: return
        if p.lower().endswith('.dwg'): messagebox.showerror('DWG','需ODA转换器, 先转DXF'); return
        self.data,unc=members(p)
        for i in self.tree.get_children(): self.tree.delete(i)
        for m in self.data: self.tree.insert('','end',values=(m['kind'],m['label'],m['start'],m['end'],m['length']))
        vals=[s[0] for s in sheets(p)]; self.sheet_box['values']=vals or ['未识别到平面图标题']; self.sheet_box.current(0)
        self.info.config(text=f"平面图{sheets(p)} 标高{elevations(p)} 清单{len(self.data)}根 不确定{len(unc)}项")
    def edit(self,e):
        item=self.tree.focus()
        if item:
            from tkinter import simpledialog
            v=simpledialog.askstring('改截面','输入新截面',parent=self)
            if v:
                vals=list(self.tree.item(item,'values')); vals[1]=v; self.tree.item(item,values=vals); self.data[self.tree.index(item)]['label']=v
    def export(self,kind):
        p=filedialog.asksaveasfilename(defaultextension='.'+kind)
        if not p: return
        if kind=='json': json.dump(self.data,open(p,'w',encoding='utf-8'),ensure_ascii=False,indent=2)
        else:
            with open(p,'w',newline='',encoding='utf-8-sig') as f:
                w=csv.DictWriter(f,fieldnames=['kind','label','start','end','length']); w.writeheader(); w.writerows(self.data)
        messagebox.showinfo('导出','完成')
if __name__=='__main__': App().mainloop()
