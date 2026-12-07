using IQOnlineStudio.Vers;
using System.Reflection;
using Newtonsoft.Json.Linq;

static void Assert(bool value, string message)
{
    if (!value) throw new Exception("ASSERT: " + message);
}

var dateMethod = typeof(VersClient).GetMethod("DateValue", BindingFlags.NonPublic | BindingFlags.Static)!;
var parsedRemoteDate = dateMethod.Invoke(null, new object[] { JValue.CreateString("2026-12-07") });
var parsedLocalDate = dateMethod.Invoke(null, new object[] { JValue.CreateString("2026-12-07T01:00:00+01:00") });
Console.WriteLine("Date parser: " + (parsedRemoteDate ?? "null") + " / " + (parsedLocalDate ?? "null"));
Assert(parsedRemoteDate != null && parsedLocalDate != null && parsedRemoteDate.Equals(parsedLocalDate), "date parser normalization");

var baseUrl = "http://127.0.0.1:8765";
var debugClient = new VersClient(new[] { baseUrl }, 2);
var debugRemote = debugClient.GetApp("demo");
var debugLocal = JObject.Parse("""{"schemaVer":1,"app":"demo","verCode":-1,"verDate":"2026-12-07T01:00:00+01:00"}""");
Console.WriteLine("Remote date token: " + debugRemote["verDate"] + " type=" + debugRemote["verDate"]?.Type);
Console.WriteLine("Local date token: " + debugLocal["verDate"] + " type=" + debugLocal["verDate"]?.Type);
var compareMethod = typeof(VersClient).GetMethod("CompareVersions", BindingFlags.NonPublic | BindingFlags.Static)!;
var compareArgs = new object?[] { debugLocal, debugRemote, null };
try { var debugCompare = compareMethod.Invoke(null, compareArgs); Console.WriteLine("CompareVersions: " + debugCompare + " field=" + compareArgs[2]); }
catch (TargetInvocationException ex) { Console.WriteLine("CompareVersions exception: " + ex.InnerException); }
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
Console.WriteLine("C# client: PASS");
