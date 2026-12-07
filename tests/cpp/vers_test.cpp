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

#include "../../lib/cpp/vers.hpp"
#include <cassert>
#include <iostream>

int main() {
    using namespace iqonli::vers;
    assert(valid_app("demo.app_1"));
    assert(!valid_app("Demo"));
    assert(!valid_app("../demo"));

    const std::string base = "http://127.0.0.1:8765";
    Client configured;
    assert(configured.check(R"({"schemaVer":1,"app":"demo","verCode":1})").status == "ERROR");
    std::vector<std::string> values = {base + "/bad/"};
    configured.setSources(values); values.clear();
    configured.addSources({base + "/"});
    configured.addSources({});
    assert(configured.getApp("demo")["verCode"] == 2);
    configured.setSources({});
    bool empty_failed = false;
    try { configured.getApp("demo"); } catch (const std::exception& e) { empty_failed = std::string(e.what()) == "no data sources configured"; }
    assert(empty_failed);
    Client client({base + "/bad", base}, 2000);
    const std::string raw = client.getRawApp("demo");
    assert(raw.find("\"schemaVer\":1") != std::string::npos);
    json app = client.getApp("demo");
    assert(app["name"] == "Demo App");
    assert(client.getField("demo", "note") == "from-json");
    assert(client.getFieldText("demo", "note") == "plain text; not JSON\n");
    assert(client.getFieldText("demo", "empty").empty());
    assert(client.getAll()["apps"]["demo"]["app"] == "demo");
    assert(client.getRawAll().find("\"apps\"") != std::string::npos);

    Result r = client.check(R"({"schemaVer":1,"app":"demo","verCode":1,"verDate":"1900-01-01","verFull":"0"})");
    assert(r.status == "UPDATE" && r.comparedBy == "verCode");
    r = client.check(R"({"schemaVer":1,"app":"demo","verCode":3})");
    assert(r.status == "OLDER");
    r = client.check(R"({"schemaVer":1,"app":"demo","verCode":-1,"verDate":"invalid","verName":"1.2+3-4_5","verFull":"1.9.0_1"})");
    assert(r.status == "UPDATE" && r.comparedBy == "verFull");
    r = client.check(R"({"schemaVer":1,"app":"demo","verCode":-1,"verDate":"2026-12-07T01:00:00+01:00"})");
    assert(r.status == "SAME" && r.comparedBy == "verDate");
    r = client.check(R"({"schemaVer":1,"app":"demo"})");
    assert(r.status == "ERROR" && r.source == base);
    bool rejected = false;
    try { client.getApp("../demo"); } catch (...) { rejected = true; }
    assert(rejected);
    json cases = json::parse(client.getFieldText("demo", "cases"));
    for (size_t i = 0; i < cases.size(); ++i) {
        const json& c = cases[i];
        std::string source = base + "/case/" + std::to_string(i);
        Result got = Client({source, base}).check(c["local"]);
        std::string field = c["field"].is_null() ? "" : c["field"].get<std::string>();
        if (got.status != c["status"] || got.comparedBy != field || got.source != source || got.remote != c["remote"]) {
            std::cerr << c["name"] << ": " << got.status << "/" << got.comparedBy << " " << got.error << "\n";
            return 1;
        }
    }
    json ids = json::parse(client.getFieldText("demo", "ids"));
    for (const json& id : ids["valid"]) assert(valid_app(id.get<std::string>()));
    for (const json& id : ids["invalid"]) assert(!valid_app(id.get<std::string>()));
    json transport = json::parse(client.getFieldText("demo", "transport"));
    for (size_t i = 0; i < transport.size(); ++i) {
        Client tested({base+"/transport/"+std::to_string(i), base});
        assert(tested.getApp("demo")["verCode"] == 2);
        assert(tested.getAll()["apps"]["demo"]["verCode"] == 2);
    }
    Client fields({base + "/fields/missing", base + "/fields/good"});
    assert(fields.getField("demo", "") == "empty-key");
    assert(fields.getField("demo", "flag") == false);
    assert(fields.getField("demo", "nil").is_null());
    assert(fields.getField("demo", "list").size() == 3);
    std::cout << "C++ client: PASS (" << cases.size() << " shared cases)\n";
}
