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

    val configured = VersKotlinClient()
    check(configured.check("""{"schemaVer":1,"app":"demo","verCode":1}""").status == "ERROR")
    val values = mutableListOf("$base/bad/")
    configured.setSources(values); values.clear()
    configured.addSources(listOf("$base/"))
    configured.addSources(emptyList())
    check(configured.getApp("demo").get("verCode").asInt == 2)
    configured.setSources(emptyList())
    check(runCatching { configured.getApp("demo") }.exceptionOrNull()?.message == "no data sources configured")
    val kotlinClient = VersKotlinClient(sources, 2000)
    check(kotlinClient.getApp("demo").get("app").asString == "demo")
    check(kotlinClient.getFieldText("demo", "note") == "plain text; not JSON\n")
    val kotlinResult = kotlinClient.check("""{"schemaVer":1,"app":"demo","verCode":1}""")
    check(kotlinResult.status == "UPDATE")
    val cases = com.google.gson.JsonParser.parseString(javaClient.getFieldText("demo", "cases")).asJsonArray
    cases.forEachIndexed { i, element ->
        val c = element.asJsonObject
        val source = "$base/case/$i"
        val expectedField = if (c["field"].isJsonNull) null else c["field"].asString
        for (got in listOf(VersClient(listOf(source, base), 2000).check(c["local"].toString()),
                           VersKotlinClient(listOf(source, base), 2000).check(c["local"].toString()))) {
            check(got.status == c["status"].asString && got.comparedBy == expectedField && got.source == source && got.remote == c["remote"]) {
                "${c["name"]}: ${got.status}/${got.comparedBy} ${got.error}"
            }
        }
    }
    val fields = VersClient(listOf("$base/fields/missing", "$base/fields/good"), 2000)
    check(fields.getField("demo", "").asString == "empty-key")
    check(!fields.getField("demo", "flag").asBoolean)
    check(fields.getField("demo", "nil").isJsonNull)
    println("Java + Kotlin clients: PASS (${cases.size()} shared cases each)")
}
