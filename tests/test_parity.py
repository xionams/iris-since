"""The editor extension and the command line must report the same problems. Needs node and an index.json."""
import json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
import iris_since as s

index = json.loads((ROOT / "index.json").read_text("utf-8"))
new = [k.split("|") for k, it in index["items"].items() if it["in"][0] != index["versions"][0]]
old = [k.split("|") for k, it in index["items"].items() if it["in"][-1] != index["versions"][-1]]
lines = []
for i, (kind, c, n) in enumerate(new[::7] + old[::3] + [k.split("|") for k in list(index["items"])[::400]]):
    lines.append([f"\tset x = ##class({c}){'.' + n if n else ''}", f"Property P{i} As {c};", f"Class A.B{i} Extends ({c}, %String)",
                  f'\twrite "##class({c})" // ##class({c})', f"/* ##class({c}) */ do ##class( {c} ).{n or '%New'}()",
                  f"\tdo $SYSTEM.{c[8:]}.{n}()" if c.startswith("%SYSTEM.") else "/* open", f"##class({c}) */ do ##class(%My.Own).X()"][i % 7])
text = "\n".join(lines)
total = 0
for v in index["versions"]:
    js = subprocess.run(["node", "-e", """
const {Index}=require(process.argv[1]+'/vscode/core.js'),fs=require('fs');
const t=fs.readFileSync(0,'utf8'),i=new Index(JSON.parse(fs.readFileSync(process.argv[1]+'/index.json','utf8'))),L=t.split('\\n');
const r=i.check(t,process.argv[2]);
for(const p of r){const w=L[p.line].slice(p.start,p.end);if(!w||!p.name.endsWith(w.replace(/^%(?=\\w+$)/,'').replace(/^\\$system/i,'')))throw Error('bad range '+JSON.stringify([p,w]))}
console.log(JSON.stringify(r.map(p=>[p.line+1,p.name,p.why])))""", str(ROOT), v], input=text, capture_output=True, text=True, encoding="utf-8")
    if js.returncode:
        sys.exit(js.stderr)
    py, got = [list(p) for p in s.check_text(index, v, text)], json.loads(js.stdout)
    assert sorted(py) == sorted(got), (v, [p for p in py if p not in got][:5], [p for p in got if p not in py][:5])
    total += len(py)
assert total > 100
print(f"{len(lines)} lines x {len(index['versions'])} versions, {total} problems: same result")
