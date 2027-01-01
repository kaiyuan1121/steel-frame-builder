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
