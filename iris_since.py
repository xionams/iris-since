#!/usr/bin/env python3
"""IRIS Since: which InterSystems IRIS version has this class or member?

  iris_since.py build SNAPSHOT... -o index.json
  iris_since.py lookup index.json %Net.HttpRequest.SSLConfiguration
  iris_since.py diff index.json 2025.1 2026.1
  iris_since.py check index.json 2025.1 src/
"""
import argparse, json, re, sys
from pathlib import Path

# Shipped in the image but not part of the product: IPM, cached queries, compiled CSP pages.
SKIP = ("%IPM.", "%ZPM.", "%sqlcq.", "%SYS.sqlcq", "%cspapp.", "%csr.")
MEMBERS = ("method", "property", "parameter")


def vkey(v):
    return tuple(int(x) for x in re.findall(r"\d+", v))


def norm(cls):
    """%String is short for %Library.String."""
    return "%Library." + cls[1:] if cls.startswith("%") and "." not in cls else cls


def build(paths):
    snaps = {}
    for path in paths:
        with open(path, encoding="utf-8") as f:
            version = json.loads(next(f))["version"]
            if version in snaps:
                raise ValueError(f"two snapshots for version {version}")
            snaps[version] = [json.loads(line) for line in f if line.strip()]
    versions, items = sorted(snaps, key=vkey), {}
    for v in versions:
        for r in snaps[v]:
            if r["c"].startswith(SKIP):
                continue
            key = "|".join((r["k"], norm(r["c"]), r["n"]))
            it = items.setdefault(key, {"in": [], "sig": []})
            it["in"].append(v)
            if not it["sig"] or it["sig"][-1][1] != r["s"]:
                it["sig"].append([v, r["s"]])
            if r.get("d") and "deprecated" not in it:
                it["deprecated"] = v
    return {"versions": versions, "items": items}


def describe(index, it):
    versions = index["versions"]
    first, last = it["in"][0], it["in"][-1]
    # An item in the oldest snapshot may be older: never claim it appeared there.
    text = f"{first} or earlier" if first == versions[0] else f"since {first}"
    if last != versions[-1]:
        text += f", last seen in {last}"
    if "deprecated" in it:
        text += f", deprecated by {it['deprecated']}"
    return text


def supers(index, cls, version):
    it = index["items"].get(f"class|{cls}|")
    if not it or version not in it["in"]:
        return []
    sig = [s for v, s in it["sig"] if vkey(v) <= vkey(version)][-1]
    return [norm(s.strip()) for s in sig.split(",") if s.strip()]


def find_member(index, cls, name, version):
    """Walk the superclasses as they were in that version."""
    todo, seen = [cls], set()
    while todo:
        c = todo.pop(0)
        if c in seen:
            continue
        seen.add(c)
        for k in MEMBERS:
            it = index["items"].get(f"{k}|{c}|{name}")
            if it and version in it["in"]:
                return c
        todo += supers(index, c, version)
    return None


def lookup(index, text):
    hits = []
    cls, _, member = text.rpartition(".")
    for key, it in index["items"].items():
        k, c, n = key.split("|", 2)
        if (k == "class" and c == norm(text)) or (n and n == member and c == norm(cls)):
            hits.append((k, c + ("." + n if n else ""), describe(index, it), it["sig"]))
    return hits


def diff(index, a, b):
    out = {"added": [], "removed": [], "changed": []}
    for key, it in index["items"].items():
        ina, inb = a in it["in"], b in it["in"]
        if inb and not ina:
            out["added"].append(key)
        elif ina and not inb:
            out["removed"].append(key)
        elif ina and inb:
            at = lambda v: [s for x, s in it["sig"] if vkey(x) <= vkey(v)][-1]
            if at(a) != at(b):
                out["changed"].append((key, at(a), at(b)))
    return out


CALL = re.compile(r'##class\(\s*(%[\w.]+)\s*\)(?:\.(%?\w+))?', re.I)
# "As %Type", "Of %Type" and "Extends %Class" / "Extends (%A, %B)"
TYPE = re.compile(r'\b(?:As|Of|Extends)\s+(\(?\s*%?\w[\w.]*(?:\s*,\s*%?\w[\w.]*)*)', re.I)
SYSTEM = re.compile(r'\$system\.(\w+)\.(%?\w+)', re.I)


def strip_comments(line):
    """Blank out strings, then drop // ; and ## ; comments."""
    line = re.sub(r'"(?:[^"]|"")*"', lambda m: '"' + " " * (len(m[0]) - 2) + '"', line)
    return re.split(r"//|;", line)[0]


def check_text(index, target, text):
    """Return (line, name, why) for system references that target does not have.

    Only names seen in another version are reported: an unknown %Class may be your own.
    """
    problems, block = [], False
    for no, raw in enumerate(text.splitlines(), 1):
        line = strip_comments(raw)
        if block:
            if "*/" not in line:
                continue
            line, block = line.split("*/", 1)[1], False
        line = re.sub(r"/\*.*?\*/", " ", line)
        if "/*" in line:
            line, block = line.split("/*", 1)[0], True
        refs = [(norm(c), m) for c, m in CALL.findall(line)]
        refs += [("%SYSTEM." + c, m) for c, m in SYSTEM.findall(line)]
        refs += [(norm(c), "") for group in TYPE.findall(line) for c in re.findall(r"%\w[\w.]*", group)]
        for c, m in refs:
            it = index["items"].get(f"class|{c}|")
            if it and target not in it["in"]:
                problems.append((no, c, describe(index, it)))
            elif it and m and not find_member(index, c, m, target):
                found = [v for v in index["versions"] if find_member(index, c, m, v)]
                if found:
                    problems.append((no, f"{c}.{m}", describe(index, {"in": found})))
    return problems


def check(index, target, root):
    files = [root] if root.is_file() else sorted(
        p for p in root.rglob("*") if p.suffix.lower() in (".cls", ".mac", ".int", ".inc"))
    return [(p, *x) for p in files for x in check_text(index, target, p.read_text("utf-8", "replace"))]


def search(index, text, limit=200):
    """Case-insensitive substring search, best matches first."""
    q, hits = text.strip().lower(), []
    if not q:
        return []
    for key, it in index["items"].items():
        k, c, n = key.split("|", 2)
        name = c + ("." + n if n else "")
        if q in name.lower():
            hits.append((name.lower() != q, not ("." + name.lstrip("%").lower()).endswith("." + q.lstrip("%")), k != "class", len(name), name, k, it))
    hits.sort(key=lambda h: h[:6])
    return [{"kind": k, "name": name, "when": describe(index, it), "in": it["in"], "sig": it["sig"]}
            for *_, name, k, it in hits[:limit]]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("build"); s.add_argument("snapshots", nargs="+"); s.add_argument("-o", default="index.json")
    s = sub.add_parser("lookup"); s.add_argument("index"); s.add_argument("name")
    s = sub.add_parser("diff"); s.add_argument("index"); s.add_argument("old"); s.add_argument("new")
    s = sub.add_parser("check"); s.add_argument("index"); s.add_argument("target"); s.add_argument("path")
    a = ap.parse_args(argv)
    if a.cmd == "build":
        index = build(a.snapshots)
        Path(a.o).write_text(json.dumps(index, separators=(",", ":")), "utf-8")
        print(f"{len(index['items'])} items, versions: {', '.join(index['versions'])}")
        return 0
    index = json.loads(Path(a.index).read_text("utf-8"))
    for v in (getattr(a, x, None) for x in ("old", "new", "target")):
        if v and v not in index["versions"]:
            raise SystemExit(f"no data for {v}; have {', '.join(index['versions'])}")
    if a.cmd == "lookup":
        hits = lookup(index, a.name)
        for k, n, d, sig in hits:
            print(f"{k} {n}: {d}")
            for v, s in sig if len(sig) > 1 else []:
                print(f"    {v}: {s}")
        if not hits:
            print("not found")
        return 0 if hits else 1
    if a.cmd == "diff":
        d = diff(index, a.old, a.new)
        for k in ("added", "removed"):
            print(f"{k}: {len(d[k])}", *("  " + x for x in d[k]), sep="\n")
        print(f"changed: {len(d['changed'])}", *(f"  {k}: {o} -> {n}" for k, o, n in d["changed"]), sep="\n")
        return 0
    problems = check(index, a.target, Path(a.path))
    for p, no, what, why in problems:
        print(f"{p}:{no}: {what} is not in {a.target} ({why})")
    print(f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
