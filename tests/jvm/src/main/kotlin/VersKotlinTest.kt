import iqonli.vers.VersClient
import iqonli.vers.VersKotlinClient

fun main() {
    val base = "http://127.0.0.1:8765"
    val sources = listOf("$base/bad", base)
    check(VersClient.validApp("demo.app_1"))
    listOf("", ".", "..", "Demo", "demo/", "con", "com1", "name.").forEach {
        check(!VersClient.validApp(it)) { "accepted invalid app: $it" }
    }

    val javaClient = VersClient(sources, 2000)
    val raw = javaClient.getRawApp("demo")
    check(raw.contains("\"schemaVer\":1"))
    check(javaClient.getApp("demo").get("name").asString == "Demo App")
    check(javaClient.getField("demo", "note").asString == "from-json")
    check(javaClient.getFieldText("demo", "note") == "plain text; not JSON\n")
    check(javaClient.getFieldText("demo", "empty").isEmpty())
    check(javaClient.getAll().getAsJsonObject("apps").getAsJsonObject("demo").get("app").asString == "demo")
    check(javaClient.getRawAll().contains("\"apps\""))

    var result = javaClient.check("""{"schemaVer":1,"app":"demo","verCode":1,"verDate":"1900-01-01","verFull":"0"}""")
    check(result.status == "UPDATE" && result.comparedBy == "verCode") { "priority/direction: \${result.status} \${result.comparedBy}" }
    result = javaClient.check("""{"schemaVer":1,"app":"demo","verCode":3}""")
    check(result.status == "OLDER")
    result = javaClient.check("""{"schemaVer":1,"app":"demo","verCode":-1,"verDate":"invalid","verName":"1.2+3-4_5","verFull":"1.9.0_1"}""")
    check(result.status == "UPDATE" && result.comparedBy == "verFull") { "fallback: \${result.status} \${result.comparedBy}" }
    result = javaClient.check("""{"schemaVer":1,"app":"demo","verCode":-1,"verDate":"2026-12-07T01:00:00+01:00"}""")
    check(result.status == "SAME" && result.comparedBy == "verDate")

    val kotlinClient = VersKotlinClient(sources, 2000)
    check(kotlinClient.getApp("demo").get("app").asString == "demo")
    check(kotlinClient.getFieldText("demo", "note") == "plain text; not JSON\n")
    val kotlinResult = kotlinClient.check("""{"schemaVer":1,"app":"demo","verCode":1}""")
    check(kotlinResult.status == "UPDATE")
    println("Java + Kotlin clients: PASS")
}
