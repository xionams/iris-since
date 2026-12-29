import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1]))
import iris_since as s

BASE = [("class", "%Library.RegisteredObject", "", ""), ("method", "%Library.RegisteredObject", "%New", "() %RegisteredObject"),
        ("class", "%Net.Http", "", "%RegisteredObject"), ("method", "%Net.Http", "Get", "(a) %Status")]
OLD = BASE + [("method", "%Net.Http", "Gone", "() ")]
NEW = [r for r in BASE if r[2] != "Get"] + [("method", "%Net.Http", "Get", "(a,b) %Status"),
       ("class", "%AI.Agent", "", "%RegisteredObject"), ("method", "%Net.Http", "Patch", "() %Status"), ("class", "%IPM.Main", "", "")]

class T(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        paths = []
        for v, rows in (("2026.1", NEW), ("2025.1", OLD)):   # wrong order on purpose
            p = self.dir / f"{v}.jsonl"
            p.write_text("\n".join([json.dumps({"version": v})] + [json.dumps(dict(zip("kcns", r))) for r in rows]))
            paths.append(p)
        self.i = s.build(paths)

    def test_lookup(self):
        self.assertEqual(s.lookup(self.i, "%AI.Agent")[0][2], "since 2026.1")
        self.assertEqual(s.lookup(self.i, "%Net.Http")[0][2], "2025.1 or earlier")
        self.assertIn("last seen in 2025.1", s.lookup(self.i, "%Net.Http.Gone")[0][2])

    def test_version_order(self):
        self.assertLess(s.vkey("2025.3"), s.vkey("2025.10"))

    def test_diff(self):
        d = s.diff(self.i, "2025.1", "2026.1")
        self.assertEqual(sorted(d["added"]), ["class|%AI.Agent|", "method|%Net.Http|Patch"])
        self.assertEqual(d["removed"], ["method|%Net.Http|Gone"])
        self.assertEqual(len(d["changed"]), 1)

    def test_check(self):
        f = self.dir / "A.mac"
        f.write_text('set r=##class(%Net.Http).%New()\nset a=##class(%AI.Agent).%New()\n'
                     'do ##class(%Net.Http).Patch()\n// ##class(%AI.Agent).%New()\nwrite "##class(%AI.Agent)"\n/* x\n##class(%AI.Agent)\n*/\n'
                     'do ##class(%My.Own).Run()\nProperty A As %AI.Agent;\nClass X.Y Extends (%Net.Http, %AI.Agent)\n')
        got = [(no, w) for _, no, w, _ in s.check(self.i, "2025.1", f)]
        self.assertEqual(got, [(2, "%AI.Agent"), (3, "%Net.Http.Patch"), (10, "%AI.Agent"), (11, "%AI.Agent")])
        self.assertEqual(s.check(self.i, "2026.1", f), [])

unittest.main()
