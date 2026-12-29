/// JSON API of IRIS Since. Its web application requires a login.
Class Since.REST Extends %CSP.REST
{

Parameter CHARSET = "utf-8";

Parameter MAXCODE = 1000000;

XData UrlMap [ XMLNamespace = "http://www.intersystems.com/urlmap" ]
{
<Routes>
<Route Url="/versions" Method="GET" Call="Versions"/>
<Route Url="/search" Method="GET" Call="Search"/>
<Route Url="/diff" Method="GET" Call="Diff"/>
<Route Url="/check" Method="POST" Call="Check"/>
</Routes>
}

ClassMethod Versions() As %Status
{
    quit ..Reply("versions")
}

ClassMethod Search() As %Status
{
    quit ..Reply("search", $get(%request.Data("q", 1)))
}

ClassMethod Diff() As %Status
{
    quit ..Reply("diff", $get(%request.Data("old", 1)), $get(%request.Data("new", 1)))
}

ClassMethod Check() As %Status
{
    set code = ""
    if $isobject(%request.Content) {
        if %request.Content.Size > ..#MAXCODE {
            set %response.Status = "413 Payload Too Large"
            write {"error":"the code is too long"}.%ToJSON()
            quit $$$OK
        }
        set code = $zconvert(%request.Content.Read(..#MAXCODE), "I", "UTF8")
    }
    // A form content type, the default of curl, is parsed by the server and leaves no body.
    // Without this, the caller would read "no problems" for code that was never checked.
    if code = "" {
        set %response.Status = "400 Bad Request"
        set %response.ContentType = "application/json"
        write {"error":"no code received: send it with Content-Type: text/plain"}.%ToJSON()
        quit $$$OK
    }
    quit ..Reply("check", $get(%request.Data("target", 1)), code)
}

ClassMethod Reply(op As %String, a As %String = "", b As %String = "") As %Status [ Private ]
{
    set %response.ContentType = "application/json"
    set out = ##class(%Stream.TmpCharacter).%New()
    set ok = ..Call(op, a, b, out)
    if 'ok set %response.Status = "400 Bad Request"
    quit out.OutputToDevice()
}

/// Runs iris_since.py. The parsed index is kept in the process until the file changes.
ClassMethod Call(op As %String, a As %String, b As %String, out As %Stream.TmpCharacter) As %Boolean [ Internal, Language = python ]
{
    import iris, json, os, sys
    home = iris.cls("Since.Setup").Dir()
    if home not in sys.path:
        sys.path.insert(0, home)
    import iris_since as s

    def send(value):
        text = json.dumps(value)
        for i in range(0, len(text), 30000):
            out.Write(text[i:i + 30000])

    path = os.path.join(home, "index.json")
    stamp = os.stat(path).st_mtime_ns
    if getattr(s, "cached", (None,))[0] != stamp:
        with open(path, encoding="utf-8") as f:
            s.cached = (stamp, json.load(f))
    index = s.cached[1]
    asked = {"diff": (a, b), "check": (a,)}.get(op, ())
    for v in asked:
        if v not in index["versions"]:
            send({"error": "no data for version " + str(v)})
            return 0
    if op == "versions":
        send({"versions": index["versions"], "items": len(index["items"])})
    elif op == "search":
        send(s.search(index, a or ""))
    elif op == "diff":
        send(s.diff(index, a, b))
    else:
        send([{"line": n, "name": x, "why": w} for n, x, w in s.check_text(index, a, b or "")])
    return 1
}

}
