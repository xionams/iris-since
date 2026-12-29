/// Installs data and builds the index. Everything lives in <mgr>/since.
Class Since.Setup Extends %RegisteredObject
{

ClassMethod Dir() As %String
{
    quit ##class(%File).NormalizeDirectory($system.Util.ManagerDirectory() _ "since")
}

/// Take a snapshot of this very instance and rebuild the index
ClassMethod AddThisVersion() As %Status
{
    set sc = $$$OK
    try {
        set dir = ..Dir() _ "snapshots"
        if '##class(%File).DirectoryExists(dir) {
            if '##class(%File).CreateDirectoryChain(dir) $$$ThrowStatus($$$ERROR($$$GeneralError, "Cannot create " _ dir))
        }
        set file = $system.Version.GetMajor() _ "." _ $system.Version.GetMinor() _ ".jsonl"
        $$$ThrowOnError(##class(Since.Extract).Run(##class(%File).NormalizeFilename(file, dir)))
        write !, ..Build()
    }
    catch ex {
        set sc = ex.AsStatus()
    }
    quit sc
}

/// Add a snapshot taken on another version, or a directory of them
ClassMethod Import(path As %String) As %Status
{
    set sc = $$$OK
    try {
        write !, ..ImportFiles(path), !, ..Build()
    }
    catch ex {
        set sc = ex.AsStatus()
        do $system.Status.DisplayError(sc)
    }
    quit sc
}

ClassMethod ImportFiles(path As %String) As %String [ Internal, Language = python ]
{
    import iris, json, re, shutil
    from pathlib import Path
    src = Path(path)
    dest = Path(iris.cls("Since.Setup").Dir()) / "snapshots"
    dest.mkdir(parents=True, exist_ok=True)
    done = []
    for f in sorted(src.glob("*.jsonl")) if src.is_dir() else [src]:
        with open(f, encoding="utf-8") as fh:
            version = json.loads(fh.readline())["version"]
        if not re.fullmatch(r"\d+\.\d+", version):
            raise ValueError(f"{f.name}: not a snapshot")
        shutil.copyfile(f, dest / f"{version}.jsonl")
        done.append(version)
    return "imported: " + (", ".join(done) or "nothing")
}

ClassMethod Build() As %String [ Language = python ]
{
    import iris, json, os, sys
    from pathlib import Path
    home = Path(iris.cls("Since.Setup").Dir())
    if str(home) not in sys.path:
        sys.path.insert(0, str(home))
    import iris_since
    index = iris_since.build(sorted((home / "snapshots").glob("*.jsonl")))
    tmp = home / "index.tmp"
    tmp.write_text(json.dumps(index, separators=(",", ":")), "utf-8")
    os.replace(tmp, home / "index.json")
    return f"{len(index['items'])} items, versions: {', '.join(index['versions'])}"
}

}
