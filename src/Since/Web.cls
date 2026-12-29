/// Serves the page only. Its web application is open, because IRIS sends no login prompt
/// for a class that an anonymous user cannot read. The data itself is behind Since.REST.
Class Since.Web Extends %CSP.REST
{

XData UrlMap [ XMLNamespace = "http://www.intersystems.com/urlmap" ]
{
<Routes>
<Route Url="/" Method="GET" Call="Home"/>
</Routes>
}

ClassMethod Home() As %Status
{
    set %response.ContentType = "text/html"
    set %response.CharSet = "utf-8"
    // The file is already UTF-8: send its bytes untouched
    set %response.NoCharSetConvert = 1
    set file = ##class(%Stream.FileBinary).%New()
    set sc = file.LinkToFile(##class(Since.Setup).Dir() _ "web/index.html")
    if $$$ISERR(sc) quit sc
    quit file.OutputToDevice()
}

}
