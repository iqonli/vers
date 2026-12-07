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

#pragma once
// libiqonlivers - C++11 single-header client.
// Dependencies: libcurl and nlohmann/json.

#include <curl/curl.h>
#include <nlohmann/json.hpp>
#include <algorithm>
#include <cstdint>
#include <ctime>
#include <functional>
#include <map>
#include <regex>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace iqonli { namespace vers {

using json = nlohmann::json;

static const int schema_version = 1;
static const std::vector<std::string> default_sources = {};

struct Result {
    std::string status;
    std::string comparedBy;
    std::string source;
    json remote;
    std::string error;
};

inline bool valid_app(const std::string& app) {
    const std::string allowed = "abcdefghijklmnopqrstuvwxyz0123456789-._~!$&'()+,;=@";
    if (app.empty() || app == "." || app == ".." || app == "all" || app.back() == '.') return false;
    for (char c : app) if (allowed.find(c) == std::string::npos) return false;
    std::string base = app.substr(0, app.find('.'));
    if (base == "con" || base == "prn" || base == "aux" || base == "nul" ||
        base == "conin$" || base == "conout$") return false;
    if (base.size() == 4 && (base.substr(0, 3) == "com" || base.substr(0, 3) == "lpt") &&
        base[3] >= '1' && base[3] <= '9') return false;
    return true;
}

inline bool schema_ok(const json& value) {
    return value.is_object() && value.contains("schemaVer") &&
           value["schemaVer"].is_number_integer() && value["schemaVer"] == schema_version;
}

inline void validate_app(const json& value, const std::string& expected = "") {
    if (!schema_ok(value)) throw std::runtime_error("unsupported or missing schemaVer");
    if (!value.contains("app") || !value["app"].is_string() ||
        !valid_app(value["app"].get<std::string>()) ||
        (!expected.empty() && value["app"].get<std::string>() != expected))
        throw std::runtime_error("invalid or mismatched app");
}

inline void validate_all(const json& value) {
    if (!schema_ok(value) || !value.contains("apps") || !value["apps"].is_object())
        throw std::runtime_error("invalid all.json");
    for (json::const_iterator it = value["apps"].begin(); it != value["apps"].end(); ++it) {
        if (!valid_app(it.key()) || !it.value().is_object() || !it.value().contains("app") ||
            !it.value()["app"].is_string() || it.value()["app"].get<std::string>() != it.key())
            throw std::runtime_error("invalid app entry in all.json");
    }
}

inline size_t curl_write(char* data, size_t size, size_t count, void* user) {
    std::string* out = static_cast<std::string*>(user);
    out->append(data, size * count);
    return size * count;
}

inline std::string url_escape(const std::string& value) {
    CURL* curl = curl_easy_init();
    if (!curl) throw std::runtime_error("curl initialization failed");
    char* encoded = curl_easy_escape(curl, value.c_str(), static_cast<int>(value.size()));
    if (!encoded) { curl_easy_cleanup(curl); throw std::runtime_error("URL encoding failed"); }
    std::string result(encoded);
    curl_free(encoded);
    curl_easy_cleanup(curl);
    return result;
}

class Client {
public:
    explicit Client(const std::vector<std::string>& sources = default_sources, long timeout_ms = 5000)
        : timeout_ms_(timeout_ms > 0 ? timeout_ms : 5000) {
        static const int initialized = curl_global_init(CURL_GLOBAL_DEFAULT);
        if (initialized != CURLE_OK) throw std::runtime_error("curl global initialization failed");
        setSources(sources);
    }

    void setSources(const std::vector<std::string>& sources) {
        sources_ = sources;
        for (std::string& source : sources_) while (!source.empty() && source.back() == '/') source.pop_back();
    }

    void addSources(const std::vector<std::string>& sources) {
        std::vector<std::string> combined = sources_;
        combined.insert(combined.end(), sources.begin(), sources.end());
        setSources(combined);
    }

    std::string getRawApp(const std::string& app) const {
        return fetch_app(app, NULL).raw;
    }

    json getApp(const std::string& app) const {
        return fetch_app(app, NULL).value;
    }

    json getField(const std::string& app, const std::string& field) const {
        return fetch_app(app, &field).value.at(field);
    }

    std::string getFieldText(const std::string& app, const std::string& field) const {
        if (!valid_app(app) || field.empty() || field.find('/') != std::string::npos ||
            field.find('\\') != std::string::npos) throw std::runtime_error("invalid app or field name");
        return fetch(app + "/" + url_escape(field) + ".txt",
            [](const std::string&) { return json(); }).raw;
    }

    std::string getRawAll() const {
        return fetch("all.json", [](const std::string& raw) {
            json value = json::parse(raw);
            validate_all(value);
            return value;
        }).raw;
    }

    json getAll() const {
        return fetch("all.json", [](const std::string& raw) {
            json value = json::parse(raw);
            validate_all(value);
            return value;
        }).value;
    }

    Result check(const std::string& local_raw) const {
        try { return check(json::parse(local_raw)); }
        catch (const std::exception& e) { return Result{"ERROR", "", "", json(), e.what()}; }
    }

    Result check(const char* local_raw) const {
        return check(std::string(local_raw ? local_raw : ""));
    }

    Result check(const json& local) const {
        std::string source;
        json remote;
        try {
            validate_app(local);
            FetchResult fetched = fetch_app(local.at("app").get<std::string>(), NULL);
            source = fetched.source;
            remote = fetched.value;
            std::string field;
            int cmp = compare_versions(local, remote, field);
            return Result{cmp > 0 ? "UPDATE" : cmp < 0 ? "OLDER" : "SAME", field, source, remote, ""};
        } catch (const std::exception& e) {
            return Result{"ERROR", "", source, remote, e.what()};
        }
    }

private:
    struct FetchResult { std::string raw; json value; std::string source; };

    std::vector<std::string> sources_;
    long timeout_ms_;

    std::string request(const std::string& url) const {
        CURL* curl = curl_easy_init();
        if (!curl) throw std::runtime_error("curl initialization failed");
        std::string body;
        struct curl_slist* headers = NULL;
        headers = curl_slist_append(headers, "Accept: application/json, text/plain, */*");
        headers = curl_slist_append(headers, "Cache-Control: no-cache");
        curl_easy_setopt(curl, CURLOPT_URL, url.c_str());
        curl_easy_setopt(curl, CURLOPT_WRITEFUNCTION, curl_write);
        curl_easy_setopt(curl, CURLOPT_WRITEDATA, &body);
        curl_easy_setopt(curl, CURLOPT_HTTPHEADER, headers);
        curl_easy_setopt(curl, CURLOPT_FOLLOWLOCATION, 1L);
        curl_easy_setopt(curl, CURLOPT_CONNECTTIMEOUT_MS, timeout_ms_);
        curl_easy_setopt(curl, CURLOPT_TIMEOUT_MS, timeout_ms_);
        curl_easy_setopt(curl, CURLOPT_USERAGENT, "libiqonlivers/1");
        CURLcode code = curl_easy_perform(curl);
        long status = 0;
        curl_easy_getinfo(curl, CURLINFO_RESPONSE_CODE, &status);
        curl_slist_free_all(headers);
        curl_easy_cleanup(curl);
        if (code != CURLE_OK) throw std::runtime_error(curl_easy_strerror(code));
        if (status < 200 || status >= 300) throw std::runtime_error("HTTP " + std::to_string(status));
        return body;
    }

    template<class Validator>
    FetchResult fetch(const std::string& path, Validator validator) const {
        if (sources_.empty()) throw std::runtime_error("no data sources configured");
        std::ostringstream errors;
        for (const std::string& source : sources_) {
            try {
                std::string raw = request(source + "/" + path);
                json value = validator(raw);
                return FetchResult{raw, value, source};
            } catch (const std::exception& e) {
                errors << source << ": " << e.what() << " | ";
            }
        }
        throw std::runtime_error("all data sources failed: " + errors.str());
    }

    FetchResult fetch_app(const std::string& app, const std::string* required_field) const {
        if (!valid_app(app)) throw std::runtime_error("invalid app identifier");
        return fetch(app + ".json", [&](const std::string& raw) {
            json value = json::parse(raw);
            validate_app(value, app);
            if (required_field && !value.contains(*required_field))
                throw std::runtime_error("field not found");
            return value;
        });
    }

    static int decimal_compare(std::string a, std::string b) {
        size_t pa = a.find_first_not_of('0'), pb = b.find_first_not_of('0');
        a = pa == std::string::npos ? "0" : a.substr(pa);
        b = pb == std::string::npos ? "0" : b.substr(pb);
        if (a.size() != b.size()) return a.size() > b.size() ? 1 : -1;
        return a == b ? 0 : a > b ? 1 : -1;
    }

    static std::vector<char> separator_order(const std::string& s) {
        std::vector<char> out;
        const std::string separators = ".+-_";
        for (char c : s) if (separators.find(c) != std::string::npos &&
            std::find(out.begin(), out.end(), c) == out.end()) out.push_back(c);
        return out;
    }

    static std::vector<std::string> split_version(const std::string& s) {
        std::vector<std::string> out;
        size_t start = 0;
        for (size_t i = 0; i < s.size(); ++i) {
            if (std::string(".+-_").find(s[i]) != std::string::npos) {
                out.push_back(s.substr(start, i - start));
                start = i + 1;
            }
        }
        out.push_back(s.substr(start));
        return out;
    }

    static std::vector<uint32_t> utf8_points(const std::string& s) {
        std::vector<uint32_t> out;
        for (size_t i = 0; i < s.size();) {
            unsigned char c = static_cast<unsigned char>(s[i]);
            uint32_t cp = 0; size_t n = 0;
            if (c < 0x80) { cp = c; n = 1; }
            else if ((c & 0xE0) == 0xC0) { cp = c & 0x1F; n = 2; }
            else if ((c & 0xF0) == 0xE0) { cp = c & 0x0F; n = 3; }
            else { cp = c & 0x07; n = 4; }
            for (size_t j = 1; j < n; ++j) cp = (cp << 6) | (static_cast<unsigned char>(s[i + j]) & 0x3F);
            out.push_back(cp); i += n;
        }
        return out;
    }

    static int unicode_compare(const std::string& a, const std::string& b) {
        std::vector<uint32_t> aa = utf8_points(a), bb = utf8_points(b);
        size_t n = std::min(aa.size(), bb.size());
        for (size_t i = 0; i < n; ++i) if (aa[i] != bb[i]) return aa[i] > bb[i] ? 1 : -1;
        return aa.size() == bb.size() ? 0 : aa.size() > bb.size() ? 1 : -1;
    }

    static int version_compare(const std::string& a, const std::string& b, bool& comparable) {
        const std::string allowed = "0123456789.+-_";
        if (a.find_first_not_of(allowed) != std::string::npos ||
            b.find_first_not_of(allowed) != std::string::npos) {
            comparable = true; return unicode_compare(a, b);
        }
        std::vector<char> oa = separator_order(a), ob = separator_order(b);
        std::string pa, pb;
        for (char c : oa) if (std::find(ob.begin(), ob.end(), c) != ob.end()) pa += c;
        for (char c : ob) if (std::find(oa.begin(), oa.end(), c) != oa.end()) pb += c;
        if (pa != pb) { comparable = false; return 0; }
        std::vector<std::string> aa = split_version(a), bb = split_version(b);
        size_t n = std::max(aa.size(), bb.size());
        for (size_t i = 0; i < n; ++i) {
            std::string x = i < aa.size() && !aa[i].empty() ? aa[i] : "0";
            std::string y = i < bb.size() && !bb[i].empty() ? bb[i] : "0";
            int c = decimal_compare(x, y);
            if (c) { comparable = true; return c; }
        }
        comparable = true; return 0;
    }

    static bool date_value(const json& value, int64_t& seconds) {
        if (!value.is_string()) return false;
        std::string s = value.get<std::string>();
        static const std::regex date_re("^(\\d{4})-(\\d{2})-(\\d{2})$");
        static const std::regex time_re("^(\\d{4})-(\\d{2})-(\\d{2})T(\\d{2}):(\\d{2}):(\\d{2})(Z|([+-])(\\d{2}):(\\d{2}))$");
        std::smatch m;
        int y, mo, d, h = 0, mi = 0, se = 0, offset = 0;
        if (std::regex_match(s, m, date_re)) {
            y = std::stoi(m[1]); mo = std::stoi(m[2]); d = std::stoi(m[3]);
        } else if (std::regex_match(s, m, time_re)) {
            y = std::stoi(m[1]); mo = std::stoi(m[2]); d = std::stoi(m[3]);
            h = std::stoi(m[4]); mi = std::stoi(m[5]); se = std::stoi(m[6]);
            if (h > 23 || mi > 59 || se > 59) return false;
            if (m[7] != "Z") {
                int oh = std::stoi(m[9]), om = std::stoi(m[10]);
                if (oh > 23 || om > 59) return false;
                offset = (oh * 60 + om) * 60;
                if (m[8] == "-") offset = -offset;
            }
        } else return false;
        static const int mdays[] = {31,28,31,30,31,30,31,31,30,31,30,31};
        if (mo < 1 || mo > 12 || d < 1) return false;
        bool leap = (y % 4 == 0 && y % 100 != 0) || y % 400 == 0;
        int maxday = mdays[mo - 1] + (mo == 2 && leap ? 1 : 0);
        if (d > maxday) return false;
        int yy = y - (mo <= 2);
        int era = (yy >= 0 ? yy : yy - 399) / 400;
        unsigned yoe = static_cast<unsigned>(yy - era * 400);
        unsigned mp = static_cast<unsigned>(mo + (mo > 2 ? -3 : 9));
        unsigned doy = (153 * mp + 2) / 5 + static_cast<unsigned>(d) - 1;
        unsigned doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
        int64_t days = static_cast<int64_t>(era) * 146097 + static_cast<int64_t>(doe) - 719468;
        seconds = days * 86400 + h * 3600 + mi * 60 + se - offset;
        return true;
    }

    static bool integer_value(const json& value, uint64_t& out) {
        if (!value.is_number_integer()) return false;
        if (value.is_number_unsigned()) { out = value.get<uint64_t>(); return true; }
        int64_t n = value.get<int64_t>();
        if (n < 0) return false;
        out = static_cast<uint64_t>(n); return true;
    }

    static int compare_versions(const json& local, const json& remote, std::string& field) {
        const char* fields[] = {"verCode", "verDate", "verName", "verFull"};
        for (const char* name : fields) {
            if (!local.contains(name) || !remote.contains(name)) continue;
            if (std::string(name) == "verCode") {
                uint64_t a, b;
                if (integer_value(local[name], a) && integer_value(remote[name], b)) {
                    field = name; return b > a ? 1 : b < a ? -1 : 0;
                }
            } else if (std::string(name) == "verDate") {
                int64_t a, b;
                if (date_value(local[name], a) && date_value(remote[name], b)) {
                    field = name; return b > a ? 1 : b < a ? -1 : 0;
                }
            } else if (local[name].is_string() && remote[name].is_string()) {
                bool comparable = false;
                int result = version_compare(local[name].get<std::string>(), remote[name].get<std::string>(), comparable);
                if (comparable) { field = name; return -result; }
            }
        }
        throw std::runtime_error("no comparable version field");
    }
};

}} // namespace iqonli::vers
