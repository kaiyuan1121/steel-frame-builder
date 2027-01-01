import ast
def test_reader():
    src=open('app.py',encoding='utf-8').read(); ast.parse(src)
    assert '读平面图' in src and 'Tekla' not in src.split('不连Tekla')[0][-20:]
