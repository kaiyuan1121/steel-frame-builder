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
def members(path):
    doc=ezdxf.readfile(path); msp=doc.modelspace()
    labels=[(e.dxf.text.strip().upper(),e.dxf.insert.x,e.dxf.insert.y) for e in msp if e.dxftype()=='TEXT' and re.match(r'^(GKL|GL|GKZ|GZ|KZ)\d+$|^H\(?\d',e.dxf.text.strip().upper())]
    out=[]; uncertain=[]
    for e in msp:
        if e.dxftype()!='LINE' or e.dxf.layer not in ('梁构件','柱构件'): continue
        s,t=e.dxf.start,e.dxf.end; L=((s.x-t.x)**2+(s.y-t.y)**2)**.5
        if L<500: uncertain.append(('短段',e.dxf.layer,round(L))); continue
        if abs(s.x-t.x)>50 and abs(s.y-t.y)>50: uncertain.append(('斜线',e.dxf.layer,round(L))); continue
        mx,my=(s.x+t.x)/2,(s.y+t.y)/2
        ranked=sorted(labels,key=lambda a:(a[1]-mx)**2+(a[2]-my)**2)
        d=((ranked[0][1]-mx)**2+(ranked[0][2]-my)**2)**.5 if ranked else 99999
        label=ranked[0][0] if ranked and d<2000 else '?不确定超距'
        out.append({'kind':'column' if e.dxf.layer=='柱构件' else 'beam','layer':e.dxf.layer,
          'start':[round(s.x),round(s.y)],'end':[round(t.x),round(t.y)],'length':round(L),'label':label})
    # 最密分块
    if out:
        buckets=collections.Counter((m['start'][0]//100000,m['start'][1]//100000) for m in out)
        best=buckets.most_common(1)[0][0]
        out=[m for m in out if (m['start'][0]//100000,m['start'][1]//100000)==best]
        ox=min(m['start'][0] for m in out); oy=min(m['start'][1] for m in out)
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
        self.sheet_box['values']=[s[0] for s in sheets(p)]; self.sheet_box.current(0)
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
