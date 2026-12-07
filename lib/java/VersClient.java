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

package iqonli.vers;

import com.google.gson.*;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.math.BigInteger;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.time.LocalDate;
import java.time.DateTimeException;
import java.util.*;

public final class VersClient {
    public static final int SCHEMA_VERSION = 1;
    public static final List<String> DEFAULT_SOURCES = Collections.emptyList();

    public static final class Result {
        public final String status, comparedBy, source, error;
        public final JsonObject remote;
        Result(String status, String comparedBy, String source, JsonObject remote, String error) {
            this.status = status; this.comparedBy = comparedBy; this.source = source;
            this.remote = remote; this.error = error;
        }
    }

    private interface Validator<T> { T validate(String raw) throws Exception; }
    private static final class Fetched<T> {
        final String raw, source; final T value;
        Fetched(String raw, T value, String source) { this.raw = raw; this.value = value; this.source = source; }
    }

    private List<String> sources;
    private final int timeoutMillis;

    public VersClient() { this(null, 5000); }
    public VersClient(List<String> sources, int timeoutMillis) {
        setSources(sources == null ? DEFAULT_SOURCES : sources);
        this.timeoutMillis = timeoutMillis > 0 ? timeoutMillis : 5000;
    }

    public void setSources(List<String> sources) {
        List<String> clean = new ArrayList<String>();
        for (String source : sources) clean.add(source.replaceAll("/+$", ""));
        this.sources = clean;
    }

    public void addSources(List<String> sources) {
        List<String> combined = new ArrayList<String>(this.sources);
        combined.addAll(sources);
        setSources(combined);
    }

    public static boolean validApp(String app) {
        if (app == null || app.isEmpty() || app.equals(".") || app.equals("..") || app.equals("all") || app.endsWith(".")) return false;
        String allowed = "abcdefghijklmnopqrstuvwxyz0123456789-._~!$&'()+,;=@";
        for (int i = 0; i < app.length(); i++) if (allowed.indexOf(app.charAt(i)) < 0) return false;
        String base = app.split("\\.", 2)[0];
        if (Arrays.asList("con", "prn", "aux", "nul", "conin$", "conout$").contains(base)) return false;
        for (int i = 1; i <= 9; i++) if (base.equals("com" + i) || base.equals("lpt" + i)) return false;
        return true;
    }

    private static JsonObject parseObject(String raw) {
        com.google.gson.stream.JsonReader reader = new com.google.gson.stream.JsonReader(new java.io.StringReader(raw));
        reader.setStrictness(Strictness.STRICT);
        JsonElement parsed;
        try {
            parsed = new Gson().fromJson(reader, JsonElement.class);
            if (reader.peek() != com.google.gson.stream.JsonToken.END_DOCUMENT)
                throw new IllegalArgumentException("trailing JSON data");
        } catch (java.io.IOException ex) { throw new IllegalArgumentException("invalid JSON", ex); }
        if (parsed == null) throw new IllegalArgumentException("empty JSON");
        if (!parsed.isJsonObject()) throw new IllegalArgumentException("JSON root must be an object");
        return parsed.getAsJsonObject();
    }

    private static void validateApp(JsonObject value, String expected) {
        JsonElement schema = value.get("schemaVer");
        if (schema == null || !schema.isJsonPrimitive() || !schema.getAsJsonPrimitive().isNumber() ||
            !schema.getAsString().equals("1")) throw new IllegalArgumentException("unsupported or missing schemaVer");
        JsonElement appValue = value.get("app");
        if (appValue == null || !appValue.isJsonPrimitive() || !appValue.getAsJsonPrimitive().isString() ||
            !validApp(appValue.getAsString()) || (expected != null && !expected.equals(appValue.getAsString())))
            throw new IllegalArgumentException("invalid or mismatched app");
    }

    private static JsonObject validateAll(String raw) {
        JsonObject root = parseObject(raw);
        JsonElement schema = root.get("schemaVer"), appsValue = root.get("apps");
        if (schema == null || !schema.isJsonPrimitive() || !schema.getAsJsonPrimitive().isNumber() ||
            !schema.getAsString().equals("1") || appsValue == null || !appsValue.isJsonObject()) throw new IllegalArgumentException("invalid all.json");
        for (Map.Entry<String, JsonElement> entry : appsValue.getAsJsonObject().entrySet()) {
            if (!validApp(entry.getKey()) || !entry.getValue().isJsonObject())
                throw new IllegalArgumentException("invalid app entry in all.json");
            JsonElement app = entry.getValue().getAsJsonObject().get("app");
            if (app == null || !app.isJsonPrimitive() || !app.getAsJsonPrimitive().isString() ||
                !entry.getKey().equals(app.getAsString()))
                throw new IllegalArgumentException("invalid app entry in all.json");
        }
        return root;
    }

    private String request(String address) throws Exception {
        HttpURLConnection connection = (HttpURLConnection) new URL(address).openConnection();
        connection.setRequestMethod("GET");
        connection.setConnectTimeout(timeoutMillis);
        connection.setReadTimeout(timeoutMillis);
        connection.setInstanceFollowRedirects(true);
        connection.setRequestProperty("Accept", "application/json, text/plain, */*");
        connection.setRequestProperty("Cache-Control", "no-cache");
        try {
            int status = connection.getResponseCode();
            if (status < 200 || status >= 300) throw new IllegalStateException("HTTP " + status);
            try (InputStream in = connection.getInputStream(); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
                byte[] buffer = new byte[8192]; int n;
                while ((n = in.read(buffer)) >= 0) out.write(buffer, 0, n);
                return new String(out.toByteArray(), StandardCharsets.UTF_8);
            }
        } finally { connection.disconnect(); }
    }

    private <T> Fetched<T> fetch(String path, Validator<T> validator) throws Exception {
        if (sources.isEmpty()) throw new IllegalStateException("no data sources configured");
        List<String> errors = new ArrayList<String>();
        for (String source : sources) {
            try {
                String raw = request(source + "/" + path.replaceFirst("^/+", ""));
                return new Fetched<T>(raw, validator.validate(raw), source);
            } catch (Exception ex) { errors.add(source + ": " + ex.getMessage()); }
        }
        throw new IllegalStateException("all data sources failed: " + String.join(" | ", errors));
    }

    private Fetched<JsonObject> fetchApp(String app, String requiredField) throws Exception {
        if (!validApp(app)) throw new IllegalArgumentException("invalid app identifier");
        return fetch(app + ".json", raw -> {
            JsonObject value = parseObject(raw);
            validateApp(value, app);
            if (requiredField != null && !value.has(requiredField)) throw new IllegalArgumentException("field not found");
            return value;
        });
    }

    public String getRawApp(String app) throws Exception { return fetchApp(app, null).raw; }
    public JsonObject getApp(String app) throws Exception { return fetchApp(app, null).value; }
    public JsonElement getField(String app, String field) throws Exception { return fetchApp(app, field).value.get(field); }

    public String getFieldText(String app, String field) throws Exception {
        if (!validApp(app) || field == null || field.isEmpty() || field.contains("/") || field.contains("\\"))
            throw new IllegalArgumentException("invalid app or field name");
        String encoded = URLEncoder.encode(field, "UTF-8").replace("+", "%20");
        return fetch(app + "/" + encoded + ".txt", raw -> raw).raw;
    }

    public String getRawAll() throws Exception { return fetch("all.json", raw -> { validateAll(raw); return raw; }).raw; }
    public JsonObject getAll() throws Exception { return fetch("all.json", VersClient::validateAll).value; }

    private static int decimalCompare(String a, String b) {
        a = a.replaceFirst("^0+", ""); b = b.replaceFirst("^0+", "");
        if (a.isEmpty()) a = "0"; if (b.isEmpty()) b = "0";
        if (a.length() != b.length()) return a.length() > b.length() ? 1 : -1;
        return a.compareTo(b);
    }

    private static List<Character> separatorOrder(String s) {
        List<Character> out = new ArrayList<Character>();
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (".+-_".indexOf(c) >= 0 && !out.contains(c)) out.add(c);
        }
        return out;
    }

    private static int unicodeCompare(String a, String b) {
        int[] aa = a.codePoints().toArray(), bb = b.codePoints().toArray();
        for (int i = 0; i < Math.min(aa.length, bb.length); i++)
            if (aa[i] != bb[i]) return aa[i] > bb[i] ? 1 : -1;
        return Integer.compare(aa.length, bb.length);
    }

    private static Integer versionCompare(String a, String b) {
        if (!a.matches("[0-9.+_-]*") || !b.matches("[0-9.+_-]*")) return unicodeCompare(a, b);
        List<Character> oa = separatorOrder(a), ob = separatorOrder(b);
        StringBuilder pa = new StringBuilder(), pb = new StringBuilder();
        for (char c : oa) if (ob.contains(c)) pa.append(c);
        for (char c : ob) if (oa.contains(c)) pb.append(c);
        if (!pa.toString().equals(pb.toString())) return null;
        String[] aa = a.split("[.+_-]", -1), bb = b.split("[.+_-]", -1);
        for (int i = 0; i < Math.max(aa.length, bb.length); i++) {
            int cmp = decimalCompare(i < aa.length ? aa[i] : "0", i < bb.length ? bb[i] : "0");
            if (cmp != 0) return cmp;
        }
        return 0;
    }

    private static Long dateValue(JsonElement element) {
        if (element == null || !element.isJsonPrimitive() || !element.getAsJsonPrimitive().isString()) return null;
        String s = element.getAsString();
        try {
            if (s.matches("[0-9]{4}-[0-9]{2}-[0-9]{2}"))
                return LocalDate.parse(s).atStartOfDay(java.time.ZoneOffset.UTC).toEpochSecond();
            java.util.regex.Matcher m = java.util.regex.Pattern.compile(
                "^([0-9]{4}-[0-9]{2}-[0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})(Z|([+-])([0-9]{2}):([0-9]{2}))$"
            ).matcher(s);
            if (!m.matches()) return null;
            LocalDate date = LocalDate.parse(m.group(1));
            int h = Integer.parseInt(m.group(2)), mi = Integer.parseInt(m.group(3)), sec = Integer.parseInt(m.group(4));
            if (h > 23 || mi > 59 || sec > 59) return null;
            int offset = 0;
            if (!m.group(5).equals("Z")) {
                int oh = Integer.parseInt(m.group(7)), om = Integer.parseInt(m.group(8));
                if (oh > 23 || om > 59) return null;
                offset = (oh * 60 + om) * 60 * (m.group(6).equals("+") ? 1 : -1);
            }
            return date.atStartOfDay(java.time.ZoneOffset.UTC).toEpochSecond() + h * 3600L + mi * 60L + sec - offset;
        } catch (DateTimeException | NumberFormatException ex) { return null; }
    }

    private static BigInteger integerValue(JsonElement e) {
        if (e == null || !e.isJsonPrimitive() || !e.getAsJsonPrimitive().isNumber()) return null;
        String raw = e.getAsString();
        if (!raw.matches("0|[1-9][0-9]*")) return null;
        return new BigInteger(raw);
    }

    private static String compareField(JsonObject local, JsonObject remote) {
        for (String field : Arrays.asList("verCode", "verDate", "verName", "verFull")) {
            JsonElement a = local.get(field), b = remote.get(field);
            if (a == null || b == null || a.isJsonNull() || b.isJsonNull()) continue;
            if (field.equals("verCode") && integerValue(a) != null && integerValue(b) != null) return field;
            if (field.equals("verDate") && dateValue(a) != null && dateValue(b) != null) return field;
            if ((field.equals("verName") || field.equals("verFull")) && a.isJsonPrimitive() &&
                b.isJsonPrimitive() && a.getAsJsonPrimitive().isString() && b.getAsJsonPrimitive().isString() &&
                versionCompare(a.getAsString(), b.getAsString()) != null) return field;
        }
        return null;
    }

    private static int compareVersions(JsonObject local, JsonObject remote, String field) {
        JsonElement a = local.get(field), b = remote.get(field);
        if (field.equals("verCode")) return integerValue(b).compareTo(integerValue(a));
        if (field.equals("verDate")) return Long.compare(dateValue(b), dateValue(a));
        return -versionCompare(a.getAsString(), b.getAsString());
    }

    public Result check(String localJson) {
        String source = null;
        JsonObject remote = null;
        try {
            JsonObject local = parseObject(localJson);
            validateApp(local, null);
            Fetched<JsonObject> fetched = fetchApp(local.get("app").getAsString(), null);
            source = fetched.source; remote = fetched.value;
            String field = compareField(local, remote);
            if (field == null) throw new IllegalStateException("no comparable version field");
            int cmp = compareVersions(local, remote, field);
            return new Result(cmp > 0 ? "UPDATE" : cmp < 0 ? "OLDER" : "SAME",
                field, source, remote, null);
        } catch (Exception ex) { return new Result("ERROR", null, source, remote, ex.getMessage()); }
    }
}
