import app, os, sys
# 无头导入: app不启动GUI (main guard)
assert app.to_tekla_profile("H800X300X6X14")=="HI800-6-14*300"
assert app.to_tekla_profile("H(700~350)X200X6X10")=="HI700-350-6-10*200"
assert app.to_tekla_profile("□300X300X10")=="SHS300*300*10"
# 预览数据生成
import tempfile,ezdxf
d=ezdxf.new();m=d.modelspace();m.add_text("H450X200X6X12");f=tempfile.mktemp(suffix=".dxf");d.saveas(f)
specs,layers,lines=app.parse_dxf(f);assert specs,specs
# DXF解析 (有样本才跑)
p=os.environ.get("SAMPLE_DXF","")
if p and os.path.exists(p):
    sheets=app.split_sheets(p); assert sheets, "分块为空"
    elev=app.read_elevations(p); assert elev, "标高为空"
    print("sheets",len(sheets),"elev",elev)
print("ALL TESTS PASS")
# DWG无转换器报错断言
try:
    app.dwg_to_dxf("/tmp/nope.dwg"); raise AssertionError("应报错")
except RuntimeError as e:
    assert "转换器" in str(e)
# GUI无头: 有显示才跑, 无显示跳过不假装
import os
if os.environ.get("DISPLAY") or os.name=="nt":
    a=app.App(); a.update()
    import tempfile,ezdxf
    d=ezdxf.new();m=d.modelspace();m.add_text("H450X200X6X12");f=tempfile.mktemp(suffix=".dxf");d.saveas(f)
    a.load(f); a.update()
    assert len(a.tree.get_children())>=1, "预览表空"
    a.destroy(); print("GUI PASS")
else:
    print("GUI SKIP no display")
print("DEEP TESTS PASS")
# 建模逻辑断言: 未识别不建 (mock model不连Tekla时只测计数逻辑分支)
assert callable(app.build_in_tekla)
src=open('app.py', encoding='utf-8').read()
assert 'part.Insert()' in src and 'DepthEnum.MIDDLE' in src and 'CommitChanges' in src
assert '安全模式' not in src, "不能只写报告"
print("BUILD LOGIC PASS")
# 启动建模路径: 函数全定义
for fn in ["extract_members","extract_stlayer","build_in_tekla","split_sheets","read_elevations"]:
    assert callable(getattr(app,fn)), fn
src=open('app.py', encoding='utf-8').read()
assert src.index('def extract_members') < src.index('App().mainloop()')
print("STARTUP PATH PASS")
src=open('app.py', encoding='utf-8').read()
assert 'import Beam, Column' not in src and 'Column' not in src.split('build_in_tekla')[1].split('def ')[0]
print("IMPORT PATH PASS")
# Tekla API桩测试
import sys, types
calls={"insert":0,"commit":0}
class P:
 def __init__(s,x,y,z): s.x,s.y,s.z=x,y,z
class Prof: ProfileString=""
class Mat: MaterialString=""
class Pos:
 class DepthEnum: MIDDLE="MIDDLE"
 class PlaneEnum: MIDDLE="MIDDLE"
 class RotationEnum: FRONT="FRONT"
 Depth=Plane=Rotation=None
class Beam:
 def __init__(s): s.Profile=Prof();s.Material=Mat();s.Position=Pos();s.Class=""
 def Insert(s): calls["insert"]+=1; return True
class Model:
 def GetConnectionStatus(s): return True
 def CommitChanges(s): calls["commit"]+=1
tek=types.ModuleType("Tekla"); sm=types.ModuleType("Tekla.Structures.Model"); sg=types.ModuleType("Tekla.Structures.Geometry3d")
sm.Beam=Beam; sm.Position=Pos; sm.Model=Model; sg.Point=P
sys.modules.update({"Tekla":tek,"Tekla.Structures":tek,"Tekla.Structures.Model":sm,"Tekla.Structures.Geometry3d":sg})
members=[{"kind":"beam","start":[0,0],"end":[8200,0],"label":"H450X200X6X12"},
 {"kind":"column","start":[0,0],"end":[0,0],"label":"□300X300X10"},
 {"kind":"beam","start":[0,0],"end":[100,0],"label":"UNKNOWN"}]
built,skipped=app.build_in_tekla(Model(),members)
assert built==2 and skipped==1 and calls["insert"]==2, (built,skipped,calls)
print("TEKLA STUB PASS built",built,"skipped",skipped)
ms=[{"start":[5568000,960000],"end":[5576000,960000]}]
app.normalize_members(ms); assert ms[0]["start"]==[0,0]
print("NORMALIZE PASS")
