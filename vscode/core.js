// The logic of iris_since.py that the editor needs. tests/test_parity.py checks that both agree.
'use strict';

const vkey = v => v.split('.').map(Number);
const cmp = (a, b) => { const x = vkey(a), y = vkey(b); return x[0] - y[0] || x[1] - y[1]; };
const norm = c => c.startsWith('%') && !c.includes('.') ? '%Library.' + c.slice(1) : c;
const blank = s => s.replace(/[^\n]/g, ' ');

class Index {
  constructor(data) {
    if (!data || !Array.isArray(data.versions) || !data.versions.length || !data.items) throw Error('not an IRIS Since index');
    this.versions = data.versions;
    this.items = new Map(Object.entries(data.items));
  }
  cls(name) { return this.items.get(`class|${name}|`); }
  sigAt(item, version) { return item.sig.filter(s => cmp(s[0], version) <= 0).at(-1)[1]; }
  supers(name, version) {
    const it = this.cls(name);
    if (!it || !it.in.includes(version)) return [];
    return this.sigAt(it, version).split(',').map(s => s.trim()).filter(Boolean).map(norm);
  }
  /** Find a member in a class or its superclasses, as they were in that version. */
  member(name, member, version) {
    const todo = [name], seen = new Set();
    while (todo.length) {
      const c = todo.shift();
      if (seen.has(c)) continue;
      seen.add(c);
      for (const kind of ['method', 'property', 'parameter']) {
        const it = this.items.get(`${kind}|${c}|${member}`);
        if (it && it.in.includes(version)) return { kind, cls: c, item: it };
      }
      todo.push(...this.supers(c, version));
    }
    return null;
  }
  describe(item) {
    const first = item.in[0], last = item.in.at(-1);
    let text = first === this.versions[0] ? `${first} or earlier` : `since ${first}`;
    if (last !== this.versions.at(-1)) text += `, last seen in ${last}`;
    if (item.deprecated) text += `, deprecated by ${item.deprecated}`;
    return text;
  }
  /** What is known about one reference, or null when the index never saw it. */
  resolve(ref) {
    const c = this.cls(ref.cls);
    if (!c) return null;
    if (!ref.member) return { name: ref.cls, kind: 'class', in: c.in, text: this.describe(c), sig: c.sig };
    const hits = this.versions.map(v => [v, this.member(ref.cls, ref.member, v)]).filter(h => h[1]);
    if (!hits.length) return null;
    const last = hits.at(-1)[1], item = { in: hits.map(h => h[0]), deprecated: last.item.deprecated };
    return { name: `${ref.cls}.${ref.member}`, kind: last.kind, from: last.cls, in: item.in, text: this.describe(item), sig: last.item.sig };
  }
  /** References that the target version does not have. */
  check(text, target) {
    const out = [];
    for (const ref of refs(text)) {
      const c = this.cls(ref.cls);
      if (!c) continue;
      if (!c.in.includes(target)) {
        out.push({ ...ref, end: ref.clsEnd, name: ref.cls, why: this.describe(c) });
      } else if (ref.member && !this.member(ref.cls, ref.member, target)) {
        const found = this.versions.filter(v => this.member(ref.cls, ref.member, v));
        if (found.length) out.push({ ...ref, start: ref.memberStart, name: `${ref.cls}.${ref.member}`, why: this.describe({ in: found }) });
      }
    }
    return out;
  }
}

/** Blank out strings and comments, keeping every character position. */
function clean(text) {
  let block = false;
  return text.split(/\r\n|\r|\n/).map(raw => {
    let line = raw.replace(/"(?:[^"]|"")*"/g, m => '"' + ' '.repeat(m.length - 2) + '"');
    const cut = line.search(/\/\/|;/);
    if (cut >= 0) line = line.slice(0, cut);
    if (block) {
      const end = line.indexOf('*/');
      if (end < 0) return '';
      line = ' '.repeat(end + 2) + line.slice(end + 2);
      block = false;
    }
    line = line.replace(/\/\*.*?\*\//g, blank);
    const open = line.indexOf('/*');
    if (open >= 0) { line = line.slice(0, open); block = true; }
    return line;
  });
}

/** Every direct reference to a % class: {line, start, end, clsEnd, cls, member, memberStart}. */
function refs(text) {
  const out = [];
  clean(text).forEach((s, line) => {
    const add = (start, clsEnd, cls, member, end) =>
      out.push({ line, start, clsEnd, end, cls, member: member || '', memberStart: member ? end - member.length : start });
    for (const m of s.matchAll(/##class\(\s*(%[\w.]+)\s*\)(?:\.(%?\w+))?/gi)) {
      const start = m.index + m[0].indexOf('%');
      add(start, start + m[1].length, norm(m[1]), m[2], m[2] ? m.index + m[0].length : start + m[1].length);
    }
    for (const m of s.matchAll(/\$system\.(\w+)\.(%?\w+)/gi))
      add(m.index, m.index + 8 + m[1].length, '%SYSTEM.' + m[1], m[2], m.index + m[0].length);
    for (const m of s.matchAll(/\b(?:As|Of|Extends)\s+(\(?\s*%?\w[\w.]*(?:\s*,\s*%?\w[\w.]*)*)/gi)) {
      const base = m.index + m[0].length - m[1].length;
      for (const c of m[1].matchAll(/%\w[\w.]*/g)) add(base + c.index, base + c.index + c[0].length, norm(c[0]), '', base + c.index + c[0].length);
    }
  });
  return out;
}

module.exports = { Index, refs, cmp };
