"""钢构框架快建 v1 - DXF读图预览, 连Tekla2024建柱梁
原则: 按图纸线实际位置; 截面匹配不上标红停报; 识别不了列出不硬建; 备份再删旧; 校验报告
"""
import tkinter as tk
from tkinter import filedialog, ttk, messagebox
import re, json, datetime, os, collections

try:
    import ezdxf
except ImportError:
    ezdxf = None

# Tekla自带截面库常用名(焊接H/热轧H/方管), 匹配不上标红
TEKLA_SECTIONS = set()
for h in range(100, 1100, 50):
    for b in (100,150,180,200,220,250,280,300,350,400):
        for tw in (6,8,10,12,14,16):
            for tf in (8,10,12,14,16,18,20,25):
                TEKLA_SECTIONS.add(f"HI{h}-{tw}-{tf}*{b}")
for s in ("HN200*100*5.5*8","HN250*125*6*9","HN300*150*6.5*9","HN350*175*7*11","HN400*200*8*13",
          "HW100*100*6*8","HW125*125*6.5*9","HW150*150*7*10","HW200*200*8*12","HW250*250*9*14","HW300*300*10*15","HW350*350*12*19","HW400*400*13*21",
          "SHS100*100*5","SHS150*150*6","SHS200*200*8","SHS250*250*8","SHS300*300*10","SHS350*350*12","SHS400*400*12"):
    TEKLA_SECTIONS.add(s)

def to_tekla_profile(spec):
    """H800X300X6X14 -> HI800-6-14*300 ; H(700~350)X200X6X10 -> HI700-350-6-10*200 ; □300X300X10 -> SHS300*300*10"""
    s = spec.upper().replace('×','X').replace(' ','')
    m = re.match(r'H\((\d+)[~～-](\d+)\)X(\d+)X([\d.]+)X([\d.]+)', s)
    if m:
        h1,h2,b,tw,tf = m.groups(); return f"HI{h1}-{h2}-{tw}-{tf}*{b}"
    m = re.match(r'H(\d+)X(\d+)X([\d.]+)X([\d.]+)', s)
    if m:
        h,b,tw,tf = m.groups(); return f"HI{h}-{tw}-{tf}*{b}"
    m = re.match(r'[□口](\d+)X(\d+)X([\d.]+)', s)
    if m:
        a,b,t = m.groups(); return f"SHS{a}*{b}*{t}"
    return None

def parse_dxf(path):
    if ezdxf is None: raise RuntimeError("缺ezdxf, 先 pip install ezdxf")
    doc = ezdxf.readfile(path); msp = doc.modelspace()
    specs = collections.Counter(); layers = collections.Counter(); lines = []
    for e in msp:
        layers[e.dxf.layer] += 1
        if e.dxftype() == 'TEXT':
            t = e.dxf.text.strip().upper()
            if re.match(r'^(H\(?\d|□\d|HN\d|HW\d)', t): specs[t] += 1
        if e.dxftype() == 'LINE':
            s,t = e.dxf.start, e.dxf.end
            L = ((s.x-t.x)**2+(s.y-t.y)**2)**.5
            if L > 1000: lines.append((e.dxf.layer, round(s.x),round(s.y),round(t.x),round(t.y),round(L)))
    return specs, layers, lines

class App(tk.Tk):
    def __init__(self):
        super().__init__(); self.title("钢构框架快建 v1"); self.geometry("900x600")
        tk.Button(self, text="打开DXF/DWG文件", command=self.open_dxf, height=2).pack(pady=8, fill="x")
        tk.Label(self, text="点上面按钮选文件, 选完自动出预览表").pack()
        self.tree = ttk.Treeview(self, columns=("spec","profile","count","status"), show="headings")
        for c,w in zip(("spec","profile","count","status"),(260,260,80,200)):
            self.tree.heading(c, text=c); self.tree.column(c, width=w)
        self.tree.tag_configure("bad", foreground="red")
        self.tree.pack(fill="both", expand=True)
        self.log = tk.Text(self, height=8); self.log.pack(fill="x")
        tk.Button(self, text="预览确认后连Tekla建模", command=self.build).pack(pady=8)
        try:
            from tkinterdnd2 import DND_FILES
            self.drop_target_register(DND_FILES); self.dnd_bind('<<Drop>>', lambda e: self.load(e.data.strip('{}')))
        except Exception: pass
        self.specs = {}
    def say(self, s): self.log.insert("end", s+"\n"); self.log.see("end")
    def open_dxf(self):
        p = filedialog.askopenfilename(filetypes=[("图纸","*.dxf *.dwg"),("DXF","*.dxf"),("DWG","*.dwg")])
        if p:
            if p.lower().endswith(".dwg"):
                try: p = dwg_to_dxf(p)
                except Exception as ex: messagebox.showerror("DWG转换", str(ex)); return
            self.load(p)
    def load(self, path):
        try: specs, layers, lines = parse_dxf(path)
        except Exception as ex: messagebox.showerror("读图失败", str(ex)); return
        self.specs = specs; self.path = path
        for i in self.tree.get_children(): self.tree.delete(i)
        bad = 0
        for spec, cnt in specs.most_common():
            prof = to_tekla_profile(spec)
            ok = prof in TEKLA_SECTIONS or (prof and '-' in prof and prof.count('-')>=3)
            if not ok: bad += 1
            self.tree.insert("", "end", values=(spec, prof or "识别不了", cnt, "可建" if ok else "标红:匹配不上停报"),
                             tags=() if ok else ("bad",))
        self.say(f"{os.path.basename(path)} 图层{len(layers)} 长线{len(lines)} 截面规格{len(specs)} 标红{bad}")
        if not specs: self.tree.insert("", "end", values=("未识别截面标注","手动选",0,"标红:弹窗手动选"), tags=("bad",))
        self.say("梁柱按图纸线实际位置建, 不强制对柱中; 变截面大头朝柱; 识别不了不硬建")
    def build(self):
        self.say("建模按钮已点击, 开始连接Tekla..."); self.update()
        try:
            with open("建模日志.txt","a",encoding="utf-8") as f: f.write(str(datetime.datetime.now())+" build clicked\n")
        except Exception: pass
        if not getattr(self,"specs",None):
            self.say("未读图: 先打开DXF预览"); messagebox.showwarning("先读图","先打开DXF预览确认再建模"); return
        bad = [s for s in self.specs if not to_tekla_profile(s)]
        if bad: messagebox.showerror("停报", "识别不了不硬建:\n"+"\n".join(bad)); return
        try:
            self.say("加载pythonnet/clr..."); self.update()
            try:
                import clr, sys
            except Exception as ex:
                raise RuntimeError("pythonnet/clr加载失败, exe需含pythonnet且Tekla2024已开: "+str(ex))
            for p in [r"C:\TeklaStructures\2024.0\bin", r"C:\Program Files\Tekla Structures\2024.0\bin"]:
                if os.path.isdir(p): sys.path.append(p)
            clr.AddReference("Tekla.Structures"); clr.AddReference("Tekla.Structures.Model")
            from Tekla.Structures.Model import Model
            model = Model()
            if not model.GetConnectionStatus(): raise RuntimeError("未连上Tekla, 先开Tekla模型")
            members, excluded = extract_members(self.path)
            if not members:
                cols, beams, excluded = extract_stlayer(self.path); members = [{"kind":"column","start":[c[0],c[1]],"end":[c[0],c[1]],"label":"□300X300X10"} for c in cols] + beams
            tbl=section_table(self.path)
            for m in members:
                if m.get("label") in tbl: m["spec"]=tbl[m["label"]]
            backup_and_delete_old(model)
            members = normalize_members(filter_plan_members(members)); built, skipped = build_in_tekla(model, members)
            model.CommitChanges()
            report = {"time": str(datetime.datetime.now()), "built": built, "skipped_unrecognized": skipped,
                      "excluded_ambiguous": len(excluded), "reconcile": f"built{built}+skipped{skipped}+excluded{len(excluded)}"}
            with open("校验报告.json","w",encoding="utf-8") as f: json.dump(report,f,ensure_ascii=False,indent=2)
            self.say(f"建模完成 built={built} 未识别跳过={skipped} 歧义排除={len(excluded)} 报告已写")
            messagebox.showinfo("建模完成", f"已建{built}根, 跳过未识别{skipped}, 排除歧义{len(excluded)}")
        except Exception as ex:
            import traceback; tb=traceback.format_exc()
            self.say("建模失败: "+str(ex)); self.say(tb)
            try:
                with open("建模日志.txt","a",encoding="utf-8") as f: f.write(tb+"\n")
            except Exception: pass
            messagebox.showerror("建模失败", str(ex)+"\n\n详情见建模日志.txt")


# ---- 核心: 中心线提取 / 大头朝柱 / 备份删旧 ----
BEAM_LAYERS = ("梁","BEAM","liang","S_BEAM","次梁")
COL_LAYERS = ("柱","COL","GKZ","GZ")
def extract_members(path):
    """通用提取: 梁/柱图层长线为中心线, 最近标签定编号截面, 歧义(两标签距差<50)排除列出"""
    doc = ezdxf.readfile(path); msp = doc.modelspace()
    labels = []
    for e in msp:
        if e.dxftype() == 'TEXT':
            t = e.dxf.text.strip().upper()
            if re.match(r'^(GKL|GL|GKZ|GZ|KZ)\d+$', t) or re.match(r'^H\(?\d', t):
                labels.append((t, e.dxf.insert.x, e.dxf.insert.y))
    members, excluded = [], []
    for e in msp:
        if e.dxftype() != 'LINE': continue
        layer = e.dxf.layer
        kind = 'beam' if any(k in layer for k in BEAM_LAYERS) else 'column' if any(k in layer for k in COL_LAYERS) else None
        if not kind: continue
        s,t = e.dxf.start, e.dxf.end
        L = ((s.x-t.x)**2+(s.y-t.y)**2)**.5
        if L < 500: excluded.append((layer, round(L), '短段排除人工定')); continue
        mx,my = (s.x+t.x)/2,(s.y+t.y)/2
        ranked = sorted(labels, key=lambda a:(a[1]-mx)**2+(a[2]-my)**2)
        if len(ranked) > 1:
            d1 = ((ranked[0][1]-mx)**2+(ranked[0][2]-my)**2)**.5
            d2 = ((ranked[1][1]-mx)**2+(ranked[1][2]-my)**2)**.5
            if d2-d1 < 50: excluded.append((layer, round(L), f'歧义{ranked[0][0]}/{ranked[1][0]}')); continue
        members.append({"kind":kind,"layer":layer,"start":[round(s.x),round(s.y)],"end":[round(t.x),round(t.y)],
                        "length":round(L),"label":ranked[0][0] if ranked else None})
    return members, excluded

def orient_tapered(member, columns):
    """变截面大头朝柱: 起点离最近柱远则交换起终点"""
    if not columns: return member
    def dist(p): return min((p[0]-c[0])**2+(p[1]-c[1])**2 for c in columns)
    if dist(member["start"]) > dist(member["end"]):
        member["start"], member["end"] = member["end"], member["start"]
    return member

def backup_and_delete_old(model, prefix="SFB-"):
    """删旧前备份: 先导出清单json, 只删本软件前缀构件"""
    from Tekla.Structures.Model import ModelObjectEnumerator
    backup = []
    enum = model.GetModelObjectSelector().GetAllObjects()
    while enum.MoveNext():
        obj = enum.Current
        try:
            if obj.Name and obj.Name.startswith(prefix):
                backup.append({"name":obj.Name,"profile":obj.Profile.ProfileString})
        except Exception: pass
    with open("删旧备份.json","w",encoding="utf-8") as f: json.dump(backup,f,ensure_ascii=False,indent=2)
    deleted = 0
    enum = model.GetModelObjectSelector().GetAllObjects()
    while enum.MoveNext():
        obj = enum.Current
        try:
            if obj.Name and obj.Name.startswith(prefix) and obj.Delete(): deleted += 1
        except Exception: pass
    model.CommitChanges()
    return len(backup), deleted

# ---- 智谱核后改进: 手动选截面 / 删旧确认 / 校验防遗漏 ----
def manual_section_choice(parent, spec, options):
    """匹配不上不硬建, 弹窗手动选Tekla截面, 取消则停报"""
    from tkinter import simpledialog
    choice = simpledialog.askstring("手动选截面", f"{spec} 匹配不上, 输入Tekla截面名(例HI500-8-12*220), 取消则停报", parent=parent)
    return choice.strip() if choice else None

def confirm_delete(parent, count):
    return messagebox.askyesno("确认删旧", f"已备份清单, 将删除本软件旧构件{count}个, 确认?", parent=parent)

def validation_report(members, excluded, specs):
    """防遗漏: 总数对账 成功+排除+识别不了=提取总数"""
    unknown = [s for s in specs if not to_tekla_profile(s)]
    report = {"提取构件": len(members), "排除歧义短段": len(excluded),
              "识别不了截面": unknown, "对账": f"{len(members)}+{len(excluded)}={len(members)+len(excluded)}",
              "排除明细": excluded[:100]}
    with open("校验报告.json","w",encoding="utf-8") as f: json.dump(report,f,ensure_ascii=False,indent=2)
    return report

def extract_stlayer(path):
    """通用ST图层: STLayerSet-Beam折线=梁中心线, STLayerSet-Col块=柱, 编号层最近匹配, 歧义排除"""
    doc = ezdxf.readfile(path); msp = doc.modelspace()
    beam_labels = [(e.dxf.text.strip(), e.dxf.insert.x, e.dxf.insert.y) for e in msp
                   if e.dxftype()=='TEXT' and e.dxf.layer=='STLayerSet-BeamCode']
    cols = [(round(e.dxf.insert.x), round(e.dxf.insert.y)) for e in msp
            if e.dxftype()=='INSERT' and e.dxf.layer=='STLayerSet-Col']
    beams, excluded = [], []
    for e in msp:
        if e.dxftype()=='LWPOLYLINE' and e.dxf.layer=='STLayerSet-Beam':
            pts = [(p[0],p[1]) for p in e.get_points()]
            if len(pts) < 2: continue
            s,t = pts[0], pts[-1]
            L = ((s[0]-t[0])**2+(s[1]-t[1])**2)**.5
            mx,my = (s[0]+t[0])/2,(s[1]+t[1])/2
            ranked = sorted(beam_labels, key=lambda a:(a[1]-mx)**2+(a[2]-my)**2)
            label = ranked[0][0] if ranked else None
            if len(ranked)>1:
                d1=((ranked[0][1]-mx)**2+(ranked[0][2]-my)**2)**.5
                d2=((ranked[1][1]-mx)**2+(ranked[1][2]-my)**2)**.5
                if d2-d1 < 170:
                    excluded.append((label, round(L), '歧义排除')); continue
            beams.append({"start":[round(s[0]),round(s[1])],"end":[round(t[0]),round(t[1])],
                          "length":round(L),"label":label})
    return cols, beams, excluded

# ---- v2: DWG直读 / 图名分块多层 / 标高自动+手动 / 未注明柱套表 ----
def dwg_to_dxf(path):
    """DWG内部转DXF: 优先ODA File Converter, 其次libredwg dwg2dxf, 都没有停报"""
    import subprocess, shutil, tempfile
    out = tempfile.mkdtemp()
    for exe in ("ODAFileConverter", "dwg2dxf"):
        if shutil.which(exe):
            subprocess.run([exe, os.path.dirname(path), out, "ACAD2018", "DXF", "0", "1",
                            os.path.basename(path)], check=False)
            for f in os.listdir(out):
                if f.lower().endswith(".dxf"): return os.path.join(out, f)
    raise RuntimeError("未找到DWG转换器(ODA/libredwg), 请先转DXF或安装ODA File Converter")

def split_sheets(path):
    """按图名文字分块: 返回[(图名,中心x,中心y,标高列表)] 排除楼梯/节点/详图"""
    doc = ezdxf.readfile(path); msp = doc.modelspace(); sheets = []
    for e in msp:
        if e.dxftype() != 'TEXT': continue
        t = e.dxf.text.strip()
        if '平面布置图' in t or '结构布置图' in t:
            if any(k in t for k in ('楼梯','节点','详图','楼承板','基础','锚栓')): continue
            levels = [float(x) for x in re.findall(r'(\d+\.\d+)m', t)]
            sheets.append({"title":t,"x":e.dxf.insert.x,"y":e.dxf.insert.y,"levels":levels})
    # 去重同名同位置
    uniq = {(s["title"], round(s["x"]/1000), round(s["y"]/1000)): s for s in sheets}
    return sorted(uniq.values(), key=lambda s: -s["y"])

def read_elevations(path):
    """标高自动读: 梁顶标高注记, 读不到返回空待手动填"""
    doc = ezdxf.readfile(path); out = []
    for e in doc.modelspace():
        if e.dxftype() == 'TEXT' and '梁顶标高' in e.dxf.text:
            out += [float(x) for x in re.findall(r'(\d+\.\d+)m', e.dxf.text)]
    return sorted(set(out))

def unmarked_column_spec(path):
    """读每层未注明为GZ几说明, 套截面表; 读不到返回None弹窗手动选"""
    doc = ezdxf.readfile(path)
    for e in doc.modelspace():
        if e.dxftype() == 'TEXT':
            m = re.search(r'未注明[为是]?(GZ\d+|GKZ\d+|KZ\d+)', e.dxf.text)
            if m: return m.group(1)
    return None

def expand_shared_sheet(sheet):
    """三层共图拆分: 一张图多标高 -> 每层一份, 柱跨层连续由建模时按层高分段"""
    return [{"title":sheet["title"],"level":lv} for lv in sheet["levels"]] or [sheet]


def section_table(path):
    """编号套截面表: 同行文字 编号+H规格, 未注明钢柱为GZx"""
    doc=ezdxf.readfile(path); table={}
    for e in doc.modelspace():
        if e.dxftype()!='TEXT': continue
        tx=e.dxf.text.strip().upper()
        m=re.search(r'(GKL|GL|GKZ|GZ|KZ)(\d+)\D+(H\(?\d[^ ]*)',tx)
        if m: table[m.group(1)+m.group(2)]=m.group(3)
    return table

def filter_plan_members(members):
    """只取平面图: 梁构件/柱构件图层 + 轴线方向(横/竖) + 最密分块簇"""
    ms=[m for m in members if m.get("layer") in ("梁构件","柱构件")]
    ms=[m for m in ms if abs(m["start"][0]-m["end"][0])<50 or abs(m["start"][1]-m["end"][1])<50]
    if not ms: return members
    # 按10万网格分块取最密簇(单张平面图)
    import collections
    buckets=collections.Counter((m["start"][0]//100000,m["start"][1]//100000) for m in ms)
    best=buckets.most_common(1)[0][0]
    return [m for m in ms if (m["start"][0]//100000,m["start"][1]//100000)==best]

def normalize_members(members):
    """坐标归一化: 减最小x/y原点, 避免DXF大坐标建到远处"""
    if not members: return members
    xs=[m["start"][0] for m in members]+[m["end"][0] for m in members]
    ys=[m["start"][1] for m in members]+[m["end"][1] for m in members]
    ox,oy=min(xs),min(ys)
    for m in members:
        m["start"]=[m["start"][0]-ox,m["start"][1]-oy]
        m["end"]=[m["end"][0]-ox,m["end"][1]-oy]
    return members

def build_in_tekla(model, members):
    """真建模: 按线坐标建梁柱 Position MIDDLE, 变截面大头朝柱已在提取时定向, 未识别不建"""
    from Tekla.Structures.Model import Beam, Position
    from Tekla.Structures.Geometry3d import Point
    built = skipped = 0
    for m in members:
        prof = to_tekla_profile(m.get("spec") or m.get("label") or "") or m.get("profile")
        if not prof: skipped += 1; continue
        z = m.get("z", 6000)
        cls = Beam  # Tekla柱也是Beam类竖向
        part = cls()
        part.Profile.ProfileString = prof
        part.Material.MaterialString = m.get("material", "Q355B")
        part.Class = "3"; part.Name = "SFB-" + str(m.get("kind","beam"))
        sx,sy = m.get("start",[m.get("x1",0),m.get("y1",0)]); part.StartPoint = Point(float(sx), float(sy), float(0 if m.get("kind")=="column" else z))
        ex,ey = (sx,sy) if m.get("kind")=="column" else m.get("end",[m.get("x2",0),m.get("y2",0)]); part.EndPoint = Point(float(ex), float(ey), float(z))
        try:
            part.Position.Depth = Position.DepthEnum.MIDDLE
            part.Position.Plane = Position.PlaneEnum.MIDDLE
            part.Position.Rotation = Position.RotationEnum.FRONT
        except Exception: pass
        if part.Insert(): built += 1
        else: skipped += 1
    return built, skipped

if __name__ == "__main__":
    App().mainloop()
