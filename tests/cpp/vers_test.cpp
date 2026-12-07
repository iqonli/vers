#include "../../res/cpp/vers.hpp"
#include <cassert>
#include <iostream>

int main() {
    using namespace iqonli::vers;
    assert(valid_app("demo.app_1"));
    assert(!valid_app("Demo"));
    assert(!valid_app("../demo"));

    const std::string base = "http://127.0.0.1:8765";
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
    std::cout << "C++ client: PASS\n";
}
