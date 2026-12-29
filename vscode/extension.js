'use strict';
const vscode = require('vscode');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { Index } = require('./core');

const LANGS = new Set(['objectscript', 'objectscript-class', 'objectscript-macros', 'objectscript-int']);
const isCode = doc => LANGS.has(doc.languageId) || /\.(cls|mac|int|inc)$/i.test(doc.uri.path);

function activate(context) {
  const problems = vscode.languages.createDiagnosticCollection('iris-since');
  const status = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Right, 90);
  const timers = new Map();
  let cache = {};

  const config = () => vscode.workspace.getConfiguration('irisSince');

  function indexPath() {
    let p = config().get('index', '').trim();
    if (!p) return '';
    if (p === '~' || /^~[\\/]/.test(p)) p = path.join(os.homedir(), p.slice(1));
    const root = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath;
    return path.isAbsolute(p) || !root ? p : path.join(root, p);
  }

  /** Load the index, again only when the file has changed. Never throws. */
  function load() {
    const file = indexPath();
    if (!file) return (cache = {}), null;
    try {
      const stamp = fs.statSync(file).mtimeMs;
      if (cache.file !== file || cache.stamp !== stamp)
        cache = { file, stamp, index: new Index(JSON.parse(fs.readFileSync(file, 'utf8'))) };
    } catch (e) {
      cache = { file, error: e.message };
    }
    return cache.index || null;
  }

  /** The version to check against: the setting, or the oldest one in the index. */
  const target = index => config().get('targetVersion', '') || index.versions[0];

  function lint(doc) {
    if (!isCode(doc)) return;
    const index = load();
    if (!index || !index.versions.includes(target(index))) return problems.delete(doc.uri);
    const version = target(index);
    problems.set(doc.uri, index.check(doc.getText(), version).map(p => {
      const d = new vscode.Diagnostic(new vscode.Range(p.line, p.start, p.line, p.end),
        `${p.name} is not in IRIS ${version} (${p.why})`, vscode.DiagnosticSeverity.Error);
      d.source = 'IRIS Since';
      return d;
    }));
  }

  function showStatus() {
    const doc = vscode.window.activeTextEditor?.document;
    if (!doc || !isCode(doc)) return status.hide();
    const index = load();
    if (!index) {
      status.text = cache.error ? '$(warning) IRIS Since' : '$(history) IRIS Since: choose index';
      status.tooltip = cache.error ? `Cannot read ${cache.file}: ${cache.error}` : 'Choose the index.json built by IRIS Since';
      status.command = 'irisSince.selectIndex';
    } else {
      const v = target(index), known = index.versions.includes(v);
      status.text = `${known ? '$(history)' : '$(warning)'} IRIS ${v}+`;
      status.tooltip = known ? 'Oldest IRIS version this code has to run on' : `The index has no data for ${v}`;
      status.command = 'irisSince.selectVersion';
    }
    status.show();
  }

  const refresh = () => { vscode.workspace.textDocuments.forEach(lint); showStatus(); };
  const later = doc => {
    const key = doc.uri.toString();
    clearTimeout(timers.get(key));
    timers.set(key, setTimeout(() => { timers.delete(key); if (!doc.isClosed) lint(doc); }, 300));
  };
  const save = (key, value) => config().update(key, value,
    vscode.workspace.workspaceFolders ? vscode.ConfigurationTarget.Workspace : vscode.ConfigurationTarget.Global);

  async function selectIndex() {
    const pick = await vscode.window.showOpenDialog({ title: 'Choose the IRIS Since index', filters: { Index: ['json'] } });
    if (pick) await save('index', pick[0].fsPath);
  }

  async function selectVersion() {
    const index = load();
    if (!index) return selectIndex();
    const v = await vscode.window.showQuickPick(index.versions, { placeHolder: 'Oldest IRIS version this code has to run on' });
    if (v) await save('targetVersion', v);
  }

  const hover = {
    provideHover(doc, pos) {
      if (!isCode(doc)) return;
      const index = load();
      if (!index) return;
      const { refs } = require('./core');
      const ref = refs(doc.getText()).find(r => r.line === pos.line && pos.character >= r.start && pos.character < r.end);
      if (!ref) return;
      const onMember = ref.member && pos.character >= ref.memberStart;
      const info = index.resolve(onMember ? ref : { ...ref, member: '' });
      if (!info) return;
      const md = new vscode.MarkdownString();
      md.appendMarkdown('**IRIS Since:** ');
      md.appendText(`${info.name}: ${info.text}`);
      if (info.from && info.from !== ref.cls) md.appendText(` (from ${info.from})`);
      if (info.sig.length > 1) md.appendCodeblock(info.sig.map(s => `${s[0]}  ${s[1]}`).join('\n'), 'text');
      const range = onMember ? [ref.memberStart, ref.end] : [ref.start, ref.clsEnd];
      return new vscode.Hover(md, new vscode.Range(pos.line, range[0], pos.line, range[1]));
    }
  };

  context.subscriptions.push(problems, status,
    { dispose: () => timers.forEach(clearTimeout) },
    vscode.commands.registerCommand('irisSince.selectIndex', selectIndex),
    vscode.commands.registerCommand('irisSince.selectVersion', selectVersion),
    vscode.languages.registerHoverProvider([...LANGS].map(language => ({ language })).concat({ pattern: '**/*.{cls,mac,int,inc,CLS,MAC,INT,INC}' }), hover),
    vscode.workspace.onDidOpenTextDocument(lint),
    vscode.workspace.onDidChangeTextDocument(e => later(e.document)),
    vscode.workspace.onDidCloseTextDocument(d => problems.delete(d.uri)),
    vscode.window.onDidChangeActiveTextEditor(e => { if (e) lint(e.document); showStatus(); }),
    vscode.workspace.onDidChangeConfiguration(e => { if (e.affectsConfiguration('irisSince')) refresh(); }));
  refresh();
}

module.exports = { activate };
