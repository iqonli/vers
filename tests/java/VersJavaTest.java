import iqonli.vers.VersClient;
import com.google.gson.*;
import java.util.Arrays;

public final class VersJavaTest {
    public static void main(String[] args) throws Exception {
        String base = "http://127.0.0.1:8765";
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
