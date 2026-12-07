/*
MIT License

Copyright (c) 2026 IQ Online Studio

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
*/
// by IQ Online Studio, github.com/iqonli/vers

using IQOnlineStudio.Vers;
using Newtonsoft.Json.Linq;
using Newtonsoft.Json;

static JArray ReadCases(string raw)
{
    using var reader = new JsonTextReader(new StringReader(raw)) { DateParseHandling = DateParseHandling.None };
    return JArray.Load(reader);
}

static void Assert(bool value, string message)
{
    if (!value) throw new Exception("ASSERT: " + message);
}

var baseUrl = "http://127.0.0.1:8765";
var configured = new VersClient();
Assert(configured.Check("{\"schemaVer\":1,\"app\":\"demo\",\"verCode\":1}").Status == "ERROR", "empty defaults");
var values = new List<string> { baseUrl+"/bad/" };
configured.SetSources(values); values.Clear();
configured.AddSources(new[] { baseUrl+"/" });
configured.AddSources(Array.Empty<string>());
Assert((int)configured.GetApp("demo")["verCode"]! == 2, "append/fallback");
configured.SetSources(Array.Empty<string>());
bool emptyFailed = false;
try { configured.GetApp("demo"); } catch (Exception e) { emptyFailed = e.Message == "no data sources configured"; }
Assert(emptyFailed,"clear sources");
var client = new VersClient(new[] { baseUrl + "/bad", baseUrl }, 2);
Assert(VersClient.ValidApp("demo.app_1"), "valid app");
foreach (var bad in new[] { "", ".", "..", "Demo", "demo/", "con", "com1", "name." })
    Assert(!VersClient.ValidApp(bad), "reject " + bad);

var raw = client.GetRawApp("demo");
var app = client.GetApp("demo");
Assert(raw.Contains("\"schemaVer\":1"), "raw app");
Assert((string?)client.GetField("demo", "note") == "from-json", "field");
Assert(client.GetFieldText("demo", "note") == "plain text; not JSON\n", "plain text field");
Assert(client.GetFieldText("demo", "empty") == "", "empty text field");
Assert((string?)client.GetAll()["apps"]?["demo"]?["app"] == "demo", "all");
Assert(client.GetRawAll().Contains("\"apps\""), "raw all");

var result = client.Check("""{"schemaVer":1,"app":"demo","verCode":1,"verDate":"1900-01-01","verFull":"0"}""");
Assert(result.Status == "UPDATE" && result.ComparedBy == "verCode", "verCode direction and priority");
result = client.Check("""{"schemaVer":1,"app":"demo","verCode":3}""");
Assert(result.Status == "OLDER", "older");
result = client.Check("""{"schemaVer":1,"app":"demo","verCode":-1,"verDate":"invalid","verName":"1.2+3-4_5","verFull":"1.9.0_1"}""");
Assert(result.Status == "UPDATE" && result.ComparedBy == "verFull", "separator-order fallback");
result = client.Check("""{"schemaVer":1,"app":"demo","verCode":-1,"verDate":"2026-12-07T01:00:00+01:00"}""");
Assert(result.Status == "SAME" && result.ComparedBy == "verDate", "date offset: " + result.Status + "/" + result.ComparedBy + "/" + result.Error);
result = client.Check("""{"schemaVer":1,"app":"demo"}""");
Assert(result.Status == "ERROR" && result.Source == baseUrl, "incomparable");
var cases = ReadCases(client.GetFieldText("demo", "cases"));
for (int i = 0; i < cases.Count; i++) {
    var c = cases[i];
    var source = baseUrl + "/case/" + i;
    var got = new VersClient(new[] { source, baseUrl }).Check(c["local"]!.ToString());
    Assert(got.Status == (string?)c["status"] && got.ComparedBy == (string?)c["field"] && got.Source == source && JToken.DeepEquals(got.Remote, c["remote"]),
        c["name"] + ": " + got.Status + "/" + got.ComparedBy + " " + got.Error);
}
var ids = JObject.Parse(client.GetFieldText("demo", "ids"));
foreach (var id in ids["valid"]!) Assert(VersClient.ValidApp((string)id!), "valid id " + id);
foreach (var id in ids["invalid"]!) Assert(!VersClient.ValidApp((string)id!), "invalid id " + id);
var transport = ReadCases(client.GetFieldText("demo", "transport"));
for (int i = 0; i < transport.Count; i++) {
    var tested = new VersClient(new[] { baseUrl+"/transport/"+i, baseUrl });
    Assert((int)tested.GetApp("demo")["verCode"]! == 2, "app fallback " + transport[i]["name"]);
    Assert((int)tested.GetAll()["apps"]!["demo"]!["verCode"]! == 2, "all fallback " + transport[i]["name"]);
}
var fields = new VersClient(new[] { baseUrl+"/fields/missing", baseUrl+"/fields/good" });
Assert((string?)fields.GetField("demo", "") == "empty-key", "empty key fallback");
Assert(fields.GetField("demo", "flag").Type == JTokenType.Boolean, "false field");
Assert(fields.GetField("demo", "nil").Type == JTokenType.Null, "null field");
Assert(fields.GetAll()["apps"]!["demo"]!["stamp"]!.Type == JTokenType.String, "merged date string");
Console.WriteLine($"C# client: PASS ({cases.Count} shared cases)");
