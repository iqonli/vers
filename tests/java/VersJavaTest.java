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

import iqonli.vers.VersClient;
import com.google.gson.*;
import java.util.Arrays;

public final class VersJavaTest {
    public static void main(String[] args) throws Exception {
        String base = "http://127.0.0.1:8765";
        VersClient configured = new VersClient();
        if (!configured.check("{\"schemaVer\":1,\"app\":\"demo\",\"verCode\":1}").status.equals("ERROR"))
            throw new AssertionError("empty defaults");
        java.util.List<String> values = new java.util.ArrayList<String>(Arrays.asList(base+"/bad/"));
        configured.setSources(values); values.clear();
        configured.addSources(Arrays.asList(base+"/"));
        configured.addSources(java.util.Collections.<String>emptyList());
        if (configured.getApp("demo").get("verCode").getAsInt() != 2) throw new AssertionError("append/fallback");
        configured.setSources(java.util.Collections.<String>emptyList());
        boolean failed = false;
        try { configured.getApp("demo"); } catch (Exception e) { failed = e.getMessage().equals("no data sources configured"); }
        if (!failed) throw new AssertionError("clear sources");
        VersClient client = new VersClient(Arrays.asList(base + "/bad", base), 2000);
        JsonArray cases = JsonParser.parseString(client.getFieldText("demo", "cases")).getAsJsonArray();
        for (int i = 0; i < cases.size(); i++) {
            JsonObject c = cases.get(i).getAsJsonObject();
            String source = base + "/case/" + i;
            VersClient.Result got = new VersClient(Arrays.asList(source, base), 2000).check(c.get("local").toString());
            String field = c.get("field").isJsonNull() ? null : c.get("field").getAsString();
            if (!got.status.equals(c.get("status").getAsString()) ||
                !java.util.Objects.equals(got.comparedBy, field) || !source.equals(got.source) ||
                !got.remote.equals(c.get("remote")))
                throw new AssertionError(c.get("name") + ": " + got.status + "/" + got.comparedBy + " " + got.error);
        }
        JsonObject ids = JsonParser.parseString(client.getFieldText("demo", "ids")).getAsJsonObject();
        for (JsonElement id : ids.getAsJsonArray("valid"))
            if (!VersClient.validApp(id.getAsString())) throw new AssertionError("valid id " + id);
        for (JsonElement id : ids.getAsJsonArray("invalid"))
            if (VersClient.validApp(id.getAsString())) throw new AssertionError("invalid id " + id);
        JsonArray transport = JsonParser.parseString(client.getFieldText("demo", "transport")).getAsJsonArray();
        for (int i = 0; i < transport.size(); i++) {
            VersClient tested = new VersClient(Arrays.asList(base+"/transport/"+i, base), 2000);
            if (tested.getApp("demo").get("verCode").getAsInt() != 2 ||
                tested.getAll().getAsJsonObject("apps").getAsJsonObject("demo").get("verCode").getAsInt() != 2)
                throw new AssertionError("transport " + transport.get(i));
        }
        VersClient fields = new VersClient(Arrays.asList(base+"/fields/missing", base+"/fields/good"), 2000);
        if (!fields.getField("demo", "").getAsString().equals("empty-key") ||
            fields.getField("demo", "flag").getAsBoolean() || !fields.getField("demo", "nil").isJsonNull())
            throw new AssertionError("field preservation/fallback");
        System.out.println("Java: PASS (" + cases.size() + " shared cases)");
    }
}
