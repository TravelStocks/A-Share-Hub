from pathlib import Path as P
root=P(__file__).resolve().parent
src=root.parent
d=root/'round16'
for p in (d,d/'build',d/'release'):p.mkdir(exist_ok=True)
for name in ('sector16','core16'):
 code=(src/'round16'/(name+'.py')).read_text(encoding='utf-8-sig')
 code=code.replace('round7/build/ids.i32','build/ids.i32').replace('== 201583','== 201591')
 code=code.replace("CACHE = HERE.parent / 'round3/cache'","CACHE = HERE.parent / 'cache'")
 code=code.replace("CACHE/'bars-all.i32'","HERE.parent.parent/'round3/cache/bars-all.i32'").replace('M.path / "bars-all.i32"', 'WORK.parent / "round3/cache/bars-all.i32"')
 if name=='core16':
  code=code.replace("import market as M","import sys\nfrom pathlib import Path\nsys.path.insert(0,str(Path(__file__).resolve().parents[1]/'round3'))\nimport market as M")
 else:
  code=code.replace('    panel[:, retired] = 0','''    active = M.codes.get_loc("302132")
    inherit = (panel[:, active]==0) & (panel[:, retired]==mapping["S6505"])
    assert int(inherit.sum()) == 720
    panel[inherit, active] = panel[inherit, retired]
    panel[:, retired] = 0''')
  code=code.replace('原编号 300114 按底稿排除','原编号 300114 在 302132 无登记时沿用 S6505，之后排除旧代码')
 compile(code,name,'exec')
 (d/(name+'.py')).write_text(code,encoding='utf8')
