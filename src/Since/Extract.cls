/// Writes a snapshot of the system classes of this IRIS version as JSON lines.
/// Only names and signatures are exported, never source code.
Class Since.Extract Extends %RegisteredObject
{

/// do ##class(Since.Extract).Run("/tmp/snapshot.jsonl")
ClassMethod Run(path As %String) As %Status
{
    set sc = $$$OK
    try {
        set out = ##class(%Stream.FileCharacter).%New()
        set out.TranslateTable = "UTF8"
        $$$ThrowOnError(out.LinkToFile(path))
        set ver = $system.Version.GetMajor() _ "." _ $system.Version.GetMinor()
        do out.WriteLine({"version":(ver), "build":($zversion)}.%ToJSON())

        do ..Dump(out, "class", "SELECT Name AS c, '' AS n, Super AS s, Deprecated AS d FROM %Dictionary.CompiledClass WHERE Name %STARTSWITH '%'")
        do ..Dump(out, "method", "SELECT parent AS c, Name AS n, '(' || COALESCE(FormalSpec,'') || ') ' || COALESCE(ReturnType,'') AS s, Deprecated AS d FROM %Dictionary.CompiledMethod WHERE parent %STARTSWITH '%' AND Origin = parent")
        do ..Dump(out, "property", "SELECT parent AS c, Name AS n, Type AS s, Deprecated AS d FROM %Dictionary.CompiledProperty WHERE parent %STARTSWITH '%' AND Origin = parent")
        do ..Dump(out, "parameter", "SELECT parent AS c, Name AS n, Type AS s, 0 AS d FROM %Dictionary.CompiledParameter WHERE parent %STARTSWITH '%' AND Origin = parent")
        $$$ThrowOnError(out.%Save())
    }
    catch ex {
        set sc = ex.AsStatus()
        do $system.Status.DisplayError(sc)
    }
    quit sc
}

ClassMethod Dump(out As %Stream.FileCharacter, kind As %String, sql As %String) [ Private ]
{
    set rs = ##class(%SQL.Statement).%ExecDirect(, sql)
    if rs.%SQLCODE < 0 throw ##class(%Exception.SQL).CreateFromSQLCODE(rs.%SQLCODE, rs.%Message)
    set count = 0
    while rs.%Next() {
        // SQL returns an empty string as $char(0)
        set row = {"k":(kind), "c":(rs.%Get("c")), "n":($translate(rs.%Get("n"), $char(0))), "s":($translate(rs.%Get("s"), $char(0)))}
        if +rs.%Get("d") set row.d = 1
        do out.WriteLine(row.%ToJSON())
        set count = count + 1
    }
    if rs.%SQLCODE < 0 throw ##class(%Exception.SQL).CreateFromSQLCODE(rs.%SQLCODE, rs.%Message)
    write !, kind, ": ", count
}

}
