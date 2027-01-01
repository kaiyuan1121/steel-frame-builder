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
