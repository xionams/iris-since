# IRIS Since

**TL;DR** Which InterSystems IRIS version has this class, method or property? And will my code run on an older one? IRIS Since builds an index of the system classes of several IRIS versions. A VS Code extension then marks code that will not run on the oldest version you support, while you type. A web page, REST and a command line use the same index.

Implements the idea [Know what IRIS version a class, method or property first appeared in](https://ideas.intersystems.com/ideas/DPI-I-640).

![VS Code](docs/vscode.png)

## In VS Code

1. Build an index (needs Docker and Python 3):

   ```bash
   bash collect.sh 2026.1 2026.2 2026.3
   python3 iris_since.py build snapshots/*.jsonl -o index.json
   ```

2. Package and install the extension (needs Node.js):

   ```bash
   cd vscode
   npx @vscode/vsce package
   code --install-extension iris-since-1.0.0.vsix
   ```

3. Open an ObjectScript file, choose `index.json` from the status bar, then click the version and pick the oldest one you support.

Anything that version does not have is underlined. Hover over a system class or member to see since when it exists and how its signature changed. The extension reads the local index only and never connects to a server.

## On the web page

- **Find** a class or member and see since which version it exists, and how its signature changed.
- **What changed** between two versions: added, removed and changed.
- **Check my code**: paste ObjectScript, pick a version, and get the lines that use something it does not have.

![Find](docs/find.png)

![Check](docs/check.png)

## Run it with Docker

You need Docker. Python 3 is needed only for the command line.

```bash
git clone https://github.com/xionams/iris-since.git
cd iris-since
bash collect.sh 2026.1 2026.2 2026.3
docker compose up -d --build
```

Open <http://localhost:52773/since/> (with the last slash) and log in with `_SYSTEM` / `SYS`. This is a demo password: change it on anything but your own machine.

`collect.sh` downloads the official Community image of each version, about 1 GB each, and takes a snapshot of its system classes. You can skip it: then the index holds only the version of the container itself.

## Install it with IPM

Needs IRIS with Embedded Python and permission to write to the manager directory.

```objectscript
zpm "load /path/to/iris-since"
```

This indexes your own version. Add snapshots of other versions, one file or a whole directory:

```objectscript
do ##class(Since.Setup).Import("/path/to/snapshots")
```

## Older versions

The built-in license of older Community images has expired (2025.3 and below, checked in December 2026), so `collect.sh` skips them. If you have a licensed instance, load `src/Since/Extract.cls` there and run:

```objectscript
do ##class(Since.Extract).Run("/tmp/snapshot.jsonl")
```

Then import the file. A snapshot holds only names and signatures of system classes, never source code.

## Command line

```bash
python3 iris_since.py build snapshots/*.jsonl -o index.json
python3 iris_since.py lookup index.json %ConfigStore.Configuration
python3 iris_since.py diff index.json 2026.1 2026.3
python3 iris_since.py check index.json 2026.1 path/to/src
```

`check` exits with 1 when it finds a problem, so it can fail a build.

## REST

All calls need a login (Basic).

| Call | Answer |
| --- | --- |
| `GET /since/api/versions` | versions in the index |
| `GET /since/api/search?q=HttpRequest` | up to 200 matches |
| `GET /since/api/diff?old=2026.1&new=2026.3` | added, removed, changed |
| `POST /since/api/check?target=2026.1` | problems in the code sent as the body |

```bash
curl -u _SYSTEM:SYS -H "Content-Type: text/plain" --data-binary @MyClass.cls "http://localhost:52773/since/api/check?target=2026.1"
```

## Limits

- An item found in the oldest snapshot is shown as "or earlier", because it may be older.
- The checks see `##class(%...)`, `$system.`, `As`, `Of` and `Extends`, not calls through object variables, macros or indirection.
- A `%` class that is in no snapshot is not reported, because it may be your own.
- Only classes whose name starts with `%` are indexed. IPM, cached queries and compiled CSP pages are left out.
- Same signature does not mean same behavior: read the release notes too.

## Tests

```bash
python3 tests/test_since.py
python3 tests/test_parity.py   # needs node and index.json
```

Developed with the help of an AI assistant.
