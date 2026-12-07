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

// libiqonlivers - .NET Framework 4.5+ / modern .NET
// Dependency: Newtonsoft.Json. Add a reference to System.Net.Http.

using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Net.Http;
using System.Numerics;
using System.Text;
using System.Text.RegularExpressions;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace IQOnlineStudio.Vers
{
    public sealed class VersResult
    {
        public string Status { get; set; }
        public string ComparedBy { get; set; }
        public string Source { get; set; }
        public JObject Remote { get; set; }
        public string Error { get; set; }
    }

    public sealed class VersClient
    {
        public static readonly string[] DefaultSources = {};

        private static readonly HttpClient Http = new HttpClient();
        private string[] sources;
        private readonly TimeSpan timeout;
        private const int SchemaVersion = 1;
        private const string AppChars = "abcdefghijklmnopqrstuvwxyz0123456789-._~!$&'()+,;=@";

        public VersClient(IEnumerable<string> dataSources = null, int timeoutSeconds = 5)
        {
            SetSources(dataSources ?? DefaultSources);
            timeout = TimeSpan.FromSeconds(timeoutSeconds > 0 ? timeoutSeconds : 5);
        }

        public void SetSources(IEnumerable<string> dataSources)
        {
            sources = dataSources.Select(s => s.TrimEnd('/')).ToArray();
        }

        public void AddSources(IEnumerable<string> dataSources)
        {
            SetSources(sources.Concat(dataSources));
        }

        public static bool ValidApp(string app)
        {
            if (String.IsNullOrEmpty(app) || app == "." || app == ".." || app == "all" || app.EndsWith(".", StringComparison.Ordinal)) return false;
            if (app.Any(c => AppChars.IndexOf(c) < 0)) return false;
            string baseName = app.Split('.')[0];
            if (new[] { "con", "prn", "aux", "nul", "conin$", "conout$" }.Contains(baseName)) return false;
            for (int i = 1; i <= 9; i++)
                if (baseName == "com" + i || baseName == "lpt" + i) return false;
            return true;
        }

        private static JObject ParseObject(string raw)
        {
            using (var text = new StringReader(raw))
            using (var reader = new JsonTextReader(text) { DateParseHandling = DateParseHandling.None })
            {
                JObject value = JObject.Load(reader);
                if (reader.Read()) throw new Exception("trailing JSON data");
                return value;
            }
        }

        private static JObject ParseApp(string raw, string expected = null)
        {
            JObject value = ParseObject(raw);
            JToken schema = value["schemaVer"];
            if (schema == null || schema.Type != JTokenType.Integer || schema.Value<int>() != SchemaVersion)
                throw new Exception("unsupported or missing schemaVer");
            JToken appToken = value["app"];
            string app = appToken != null && appToken.Type == JTokenType.String ? appToken.Value<string>() : null;
            if (!ValidApp(app) || (expected != null && app != expected))
                throw new Exception("invalid or mismatched app");
            return value;
        }

        private static JObject ParseAll(string raw)
        {
            JObject value = ParseObject(raw);
            JToken schema = value["schemaVer"];
            JObject apps = value["apps"] as JObject;
            if (schema == null || schema.Type != JTokenType.Integer || schema.Value<int>() != SchemaVersion || apps == null)
                throw new Exception("invalid all.json");
            foreach (JProperty p in apps.Properties())
            {
                JObject record = p.Value as JObject;
                if (!ValidApp(p.Name) || record == null || record["app"] == null || record["app"].Type != JTokenType.String ||
                    record["app"].Value<string>() != p.Name)
                    throw new Exception("invalid app entry in all.json");
            }
            return value;
        }

        private string Request(string url)
        {
            using (var request = new HttpRequestMessage(HttpMethod.Get, url))
            {
                request.Headers.TryAddWithoutValidation("Cache-Control", "no-cache");
                request.Headers.TryAddWithoutValidation("Accept", "application/json, text/plain, */*");
                using (var cts = new System.Threading.CancellationTokenSource(timeout))
                using (var response = Http.SendAsync(request, cts.Token).ConfigureAwait(false).GetAwaiter().GetResult())
                {
                    if (!response.IsSuccessStatusCode) throw new Exception("HTTP " + (int)response.StatusCode);
                    return response.Content.ReadAsStringAsync().ConfigureAwait(false).GetAwaiter().GetResult();
                }
            }
        }

        private T Fetch<T>(string path, Func<string, T> validator, out string usedSource)
        {
            if (sources.Length == 0) throw new Exception("no data sources configured");
            List<string> errors = new List<string>();
            foreach (string source in sources)
            {
                try
                {
                    string raw = Request(source + "/" + path.TrimStart('/'));
                    T value = validator(raw);
                    usedSource = source;
                    return value;
                }
                catch (Exception ex) { errors.Add(source + ": " + ex.Message); }
            }
            usedSource = null;
            throw new Exception("all data sources failed: " + String.Join(" | ", errors));
        }

        private JObject FetchApp(string app, string requiredField, out string source, out string raw)
        {
            if (!ValidApp(app)) throw new Exception("invalid app identifier");
            string capturedRaw = null;
            JObject value = Fetch(app + ".json", text => {
                JObject parsed = ParseApp(text, app);
                if (requiredField != null && parsed.Property(requiredField, StringComparison.Ordinal) == null)
                    throw new Exception("field not found");
                capturedRaw = text;
                return parsed;
            }, out source);
            raw = capturedRaw;
            return value;
        }

        public string GetRawApp(string app)
        {
            string source, raw = null;
            FetchApp(app, null, out source, out raw);
            return raw;
        }

        public JObject GetApp(string app)
        {
            string source, raw;
            return FetchApp(app, null, out source, out raw);
        }

        public JToken GetField(string app, string field)
        {
            string source, raw;
            JObject value = FetchApp(app, field, out source, out raw);
            return value[field];
        }

        public string GetFieldText(string app, string field)
        {
            if (!ValidApp(app) || String.IsNullOrEmpty(field) || field.Contains("/") || field.Contains("\\"))
                throw new Exception("invalid app or field name");
            string encoded = Uri.EscapeDataString(field);
            return Fetch(app + "/" + encoded + ".txt", text => text, out _);
        }

        public string GetRawAll()
        {
            return Fetch("all.json", text => { ParseAll(text); return text; }, out _);
        }

        public JObject GetAll()
        {
            return Fetch("all.json", text => ParseAll(text), out _);
        }

        private static int DecimalCompare(string a, string b)
        {
            a = a.TrimStart('0'); b = b.TrimStart('0');
            if (a.Length == 0) a = "0";
            if (b.Length == 0) b = "0";
            if (a.Length != b.Length) return a.Length > b.Length ? 1 : -1;
            return String.CompareOrdinal(a, b);
        }

        private static List<char> SeparatorOrder(string value)
        {
            List<char> result = new List<char>();
            foreach (char c in value)
                if (".+-_".IndexOf(c) >= 0 && !result.Contains(c)) result.Add(c);
            return result;
        }

        private static int UnicodeCompare(string a, string b)
        {
            List<int> aa = CodePoints(a), bb = CodePoints(b);
            for (int i = 0; i < Math.Min(aa.Count, bb.Count); i++)
                if (aa[i] != bb[i]) return aa[i] > bb[i] ? 1 : -1;
            return aa.Count == bb.Count ? 0 : aa.Count > bb.Count ? 1 : -1;
        }

        private static List<int> CodePoints(string value)
        {
            List<int> result = new List<int>();
            for (int i = 0; i < value.Length; i++)
            {
                if (Char.IsHighSurrogate(value[i]) && i + 1 < value.Length && Char.IsLowSurrogate(value[i + 1]))
                    result.Add(Char.ConvertToUtf32(value[i++], value[i]));
                else result.Add(value[i]);
            }
            return result;
        }

        private static int? VersionCompare(string a, string b)
        {
            if (a.Any(c => "0123456789.+-_".IndexOf(c) < 0) || b.Any(c => "0123456789.+-_".IndexOf(c) < 0))
                return UnicodeCompare(a, b);
            List<char> oa = SeparatorOrder(a), ob = SeparatorOrder(b);
            string pa = new string(oa.Where(ob.Contains).ToArray());
            string pb = new string(ob.Where(oa.Contains).ToArray());
            if (pa != pb) return null;
            string[] aa = Regex.Split(a, @"[.+_-]"), bb = Regex.Split(b, @"[.+_-]");
            for (int i = 0; i < Math.Max(aa.Length, bb.Length); i++)
            {
                int cmp = DecimalCompare(i < aa.Length ? aa[i] : "0", i < bb.Length ? bb[i] : "0");
                if (cmp != 0) return cmp;
            }
            return 0;
        }

        private static long? DateValue(JToken token)
        {
            if (token == null || token.Type != JTokenType.String) return null;
            string s = token.Value<string>();
            DateTime date;
            if (Regex.IsMatch(s, @"^[0-9]{4}-[0-9]{2}-[0-9]{2}\z"))
            {
                if (!DateTime.TryParseExact(s, "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.None, out date))
                    return null;
                return date.Ticks;
            }

            Match m = Regex.Match(s, @"^([0-9]{4}-[0-9]{2}-[0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})(Z|([+-])([0-9]{2}):([0-9]{2}))\z");
            if (!m.Success || !DateTime.TryParseExact(m.Groups[1].Value, "yyyy-MM-dd",
                CultureInfo.InvariantCulture, DateTimeStyles.None, out date)) return null;
            int hour = Int32.Parse(m.Groups[2].Value);
            int minute = Int32.Parse(m.Groups[3].Value);
            int second = Int32.Parse(m.Groups[4].Value);
            if (hour > 23 || minute > 59 || second > 59) return null;

            int offsetMinutes = 0;
            if (m.Groups[5].Value != "Z")
            {
                int offsetHour = Int32.Parse(m.Groups[7].Value);
                int offsetMinute = Int32.Parse(m.Groups[8].Value);
                if (offsetHour > 23 || offsetMinute > 59)
                    return null;
                int sign = m.Groups[6].Value == "+" ? 1 : -1;
                offsetMinutes = sign * (offsetHour * 60 + offsetMinute);
            }

            DateTime local = DateTime.SpecifyKind(date.AddHours(hour).AddMinutes(minute).AddSeconds(second),
                DateTimeKind.Unspecified);
            return local.Ticks - (long)offsetMinutes * TimeSpan.TicksPerMinute;
        }

        private static BigInteger? IntegerValue(JToken token)
        {
            if (token == null || token.Type != JTokenType.Integer) return null;
            BigInteger value;
            if (!BigInteger.TryParse(token.ToString(), NumberStyles.Integer, CultureInfo.InvariantCulture, out value) || value.Sign < 0)
                return null;
            return value;
        }

        private static int CompareVersions(JObject local, JObject remote, out string field)
        {
            foreach (string name in new[] { "verCode", "verDate", "verName", "verFull" })
            {
                JToken a = local[name], b = remote[name];
                if (a == null || b == null) continue;
                if (name == "verCode")
                {
                    BigInteger? x = IntegerValue(a), y = IntegerValue(b);
                    if (x.HasValue && y.HasValue) { field = name; return y.Value.CompareTo(x.Value); }
                }
                else if (name == "verDate")
                {
                    long? x = DateValue(a), y = DateValue(b);
                    if (x.HasValue && y.HasValue) { field = name; return y.Value.CompareTo(x.Value); }
                }
                else if (a.Type == JTokenType.String && b.Type == JTokenType.String)
                {
                    int? cmp = VersionCompare(a.Value<string>(), b.Value<string>());
                    if (cmp.HasValue) { field = name; return -cmp.Value; }
                }
            }
            field = null;
            throw new Exception("no comparable version field");
        }

        public VersResult Check(string localJson)
        {
            string source = null;
            JObject remote = null;
            try
            {
                JObject local = ParseObject(localJson);
                ParseApp(local.ToString(Formatting.None));
                remote = FetchApp(local["app"].Value<string>(), null, out source, out _);
                string field;
                int cmp = CompareVersions(local, remote, out field);
                return new VersResult { Status = cmp > 0 ? "UPDATE" : cmp < 0 ? "OLDER" : "SAME",
                    ComparedBy = field, Source = source, Remote = remote };
            }
            catch (Exception ex)
            {
                return new VersResult { Status = "ERROR", Source = source, Remote = remote, Error = ex.Message };
            }
        }
    }
}
