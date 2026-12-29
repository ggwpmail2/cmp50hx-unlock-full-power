from pathlib import Path
import difflib, subprocess
src=Path('src')
base=Path('/root/no01-src')
paths=set()
for patch in Path('inputs').glob('*.patch'):
    for l in patch.read_text().splitlines():
        if l.startswith('+++ b/'):
            paths.add(Path(l.split()[1][2:]))
changed = []
out = ''
for p in sorted(paths):
    before=(base/p).read_bytes()
    after=(src/p).read_bytes()
    if before!=after:
        changed.append(p.name)
        out+=''.join(difflib.unified_diff(before.decode().splitlines(True),after.decode().splitlines(True),'a/'+str(p),'b/'+str(p)))
assert sorted(changed)==['kernel_gsp_tu102.c','nv.c'], changed
assert all((src/p.relative_to('stock')).read_bytes()==p.read_bytes() for p in Path('stock/src').rglob('*') if p.is_file() and p.name!='kernel_gsp_tu102.c')
assert not list(src.rglob('*.rej'))
print(len(paths), 'patched targets checked, differences vs no01:',changed)
Path('no01-to-efi-native.patch').write_text(out)
subprocess.run(['patch','--dry-run','-R','-p1','--fuzz=0','-d','src'],input=out.encode(),check=True)
subprocess.run(['patch','--dry-run','-p1','--fuzz=0','-d',str(base)],input=out.encode(),check=True)
