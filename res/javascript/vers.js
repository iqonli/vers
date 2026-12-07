/* libiqonlivers: browser + Node.js, no dependencies. */
(function (root, factory) {
    var api = factory();
    if (typeof module === "object" && module.exports) module.exports = api;
    if (root) root.Vers = api;
}(typeof globalThis !== "undefined" ? globalThis : this, function () {
    "use strict";

    var DEFAULT_SOURCES = [
        "https://iqonli.com/vers",
        "https://iqonlivers.onrender.com",
        "https://raw.githubusercontent.com/iqonli/vers/main",
        "https://cdn.jsdelivr.net/gh/iqonli/vers@main",
        "https://iqonli.github.io/vers"
    ];
    var SCHEMA_VERSION = 1;
    var APP_RE = /^[a-z0-9._~!$&'()+,;=@-]+$/;
    var RESERVED = /^(con|prn|aux|nul|conin\$|conout\$|com[1-9]|lpt[1-9])$/;
    var VERSION_RE = /^[0-9.+_-]*$/;

    function VersError(message) {
        this.name = "VersError";
        this.message = message;
        if (Error.captureStackTrace) Error.captureStackTrace(this, VersError);
    }
    VersError.prototype = Object.create(Error.prototype);
    VersError.prototype.constructor = VersError;

    function validApp(app) {
        if (typeof app !== "string" || !app || app === "." || app === ".." ||
            app.charAt(app.length - 1) === "." || !APP_RE.test(app)) return false;
        return !RESERVED.test(app.split(".")[0]);
    }

    function schemaOk(value) {
        return value && typeof value === "object" && !Array.isArray(value) &&
            Number.isSafeInteger(value.schemaVer) && value.schemaVer === SCHEMA_VERSION;
    }

    function validateApp(value, expected) {
        if (!schemaOk(value)) throw new VersError("unsupported or missing schemaVer");
        if (!validApp(value.app) || (expected !== undefined && value.app !== expected))
            throw new VersError("invalid or mismatched app");
        return value;
    }

    function validateAll(value) {
        if (!schemaOk(value) || !value.apps || typeof value.apps !== "object" || Array.isArray(value.apps))
            throw new VersError("invalid vers.json");
        Object.keys(value.apps).forEach(function (key) {
            var record = value.apps[key];
            if (!record || typeof record !== "object" || Array.isArray(record) ||
                !validApp(key) || record.app !== key) throw new VersError("invalid app entry in vers.json");
        });
        return value;
    }

    function decimalCompare(a, b) {
        a = a.replace(/^0+/, "") || "0";
        b = b.replace(/^0+/, "") || "0";
        if (a.length !== b.length) return a.length > b.length ? 1 : -1;
        return a === b ? 0 : a > b ? 1 : -1;
    }

    function separatorOrder(value) {
        var seen = Object.create(null), result = [];
        for (var i = 0; i < value.length; i++) {
            var ch = value.charAt(i);
            if (".+-_".indexOf(ch) >= 0 && !seen[ch]) {
                seen[ch] = true;
                result.push(ch);
            }
        }
        return result;
    }

    function unicodeCompare(a, b) {
        var aa = Array.from(a, function (c) { return c.codePointAt(0); });
        var bb = Array.from(b, function (c) { return c.codePointAt(0); });
        for (var i = 0; i < Math.min(aa.length, bb.length); i++) {
            if (aa[i] !== bb[i]) return aa[i] > bb[i] ? 1 : -1;
        }
        return aa.length === bb.length ? 0 : aa.length > bb.length ? 1 : -1;
    }

    function versionCompare(a, b) {
        if (typeof a !== "string" || typeof b !== "string") return null;
        if (!VERSION_RE.test(a) || !VERSION_RE.test(b)) return unicodeCompare(a, b);
        var oa = separatorOrder(a), ob = separatorOrder(b);
        var common = Object.create(null), pa = [], pb = [];
        oa.forEach(function (c) { if (ob.indexOf(c) >= 0) common[c] = true; });
        oa.forEach(function (c) { if (common[c]) pa.push(c); });
        ob.forEach(function (c) { if (common[c]) pb.push(c); });
        if (pa.join("") !== pb.join("")) return null;

        var aa = a.split(/[.+_-]/), bb = b.split(/[.+_-]/);
        for (var i = 0; i < Math.max(aa.length, bb.length); i++) {
            var result = decimalCompare(i < aa.length ? aa[i] : "0", i < bb.length ? bb[i] : "0");
            if (result) return result;
        }
        return 0;
    }

    function makeUtc(y, month, day, hour, minute, second) {
        if (month < 1 || month > 12 || day < 1 || hour > 23 || minute > 59 || second > 59) return null;
        var d = new Date(0);
        d.setUTCFullYear(y, month - 1, day);
        d.setUTCHours(hour, minute, second, 0);
        if (d.getUTCFullYear() !== y || d.getUTCMonth() !== month - 1 || d.getUTCDate() !== day) return null;
        return d.getTime();
    }

    function dateValue(value) {
        if (typeof value !== "string") return null;
        var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
        if (m) return makeUtc(+m[1], +m[2], +m[3], 0, 0, 0);
        m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(Z|([+-])(\d{2}):(\d{2}))$/.exec(value);
        if (!m) return null;
        var stamp = makeUtc(+m[1], +m[2], +m[3], +m[4], +m[5], +m[6]);
        if (stamp === null) return null;
        if (m[7] !== "Z") {
            var oh = +m[9], om = +m[10];
            if (oh > 23 || om > 59) return null;
            var offset = (oh * 60 + om) * 60000;
            stamp += m[8] === "+" ? -offset : offset;
        }
        return stamp;
    }

    function compareVersions(local, remote) {
        var fields = ["verCode", "verDate", "verName", "verFull"];
        for (var i = 0; i < fields.length; i++) {
            var field = fields[i], a = local[field], b = remote[field], result = null;
            if (field === "verCode") {
                if (Number.isSafeInteger(a) && a >= 0 && Number.isSafeInteger(b) && b >= 0)
                    result = b === a ? 0 : b > a ? 1 : -1;
            } else if (field === "verDate") {
                var da = dateValue(a), db = dateValue(b);
                if (da !== null && db !== null) result = db === da ? 0 : db > da ? 1 : -1;
            } else {
                var nameResult = versionCompare(a, b);
                result = nameResult === null ? null : -nameResult;
            }
            if (result !== null) return { value: result, field: field };
        }
        throw new VersError("no comparable version field");
    }

    function VersClient(options) {
        options = options || {};
        this.sources = (options.sources || DEFAULT_SOURCES).map(function (s) { return s.replace(/\/+$/, ""); });
        this.timeout = options.timeout || 5000;
    }

    VersClient.prototype._request = async function (url) {
        var controller = new AbortController();
        var timer = setTimeout(function () { controller.abort(); }, this.timeout);
        try {
            var response = await fetch(url, {
                method: "GET", cache: "no-store",
                headers: { "Accept": "application/json, text/plain, */*", "Cache-Control": "no-cache" },
                signal: controller.signal
            });
            if (!response.ok) throw new VersError("HTTP " + response.status);
            return await response.text();
        } finally {
            clearTimeout(timer);
        }
    };

    VersClient.prototype._fetch = async function (path, validator) {
        var errors = [];
        for (var i = 0; i < this.sources.length; i++) {
            var source = this.sources[i];
            try {
                var raw = await this._request(source + "/" + path.replace(/^\/+/, ""));
                return { raw: raw, value: validator(raw), source: source };
            } catch (e) {
                errors.push(source + ": " + (e && e.message ? e.message : String(e)));
            }
        }
        throw new VersError("all data sources failed: " + errors.join(" | "));
    };

    VersClient.prototype._fetchApp = function (app, field) {
        if (!validApp(app)) return Promise.reject(new VersError("invalid app identifier"));
        return this._fetch(app + ".json", function (raw) {
            var value = validateApp(JSON.parse(raw), app);
            if (field !== undefined && !Object.prototype.hasOwnProperty.call(value, field))
                throw new VersError("field not found");
            return value;
        });
    };

    VersClient.prototype.getRawApp = async function (app) { return (await this._fetchApp(app)).raw; };
    VersClient.prototype.getApp = async function (app) { return (await this._fetchApp(app)).value; };
    VersClient.prototype.getField = async function (app, field) { return (await this._fetchApp(app, field)).value[field]; };

    VersClient.prototype.getFieldText = async function (app, field) {
        if (!validApp(app) || typeof field !== "string" || !field || /[\/\\]/.test(field))
            throw new VersError("invalid app or field name");
        return (await this._fetch(app + "/" + encodeURIComponent(field) + ".txt", function (raw) { return raw; })).value;
    };

    VersClient.prototype.getRawAll = async function () {
        return (await this._fetch("vers.json", function (raw) { return validateAll(JSON.parse(raw)); })).raw;
    };
    VersClient.prototype.getAll = async function () {
        return (await this._fetch("vers.json", function (raw) { return validateAll(JSON.parse(raw)); })).value;
    };

    VersClient.prototype.check = async function (localJson) {
        var source = null, remote = null;
        try {
            var local = typeof localJson === "string" ? JSON.parse(localJson) : localJson;
            validateApp(local);
            var fetched = await this._fetchApp(local.app);
            source = fetched.source;
            remote = fetched.value;
            var compared = compareVersions(local, remote);
            return {
                status: compared.value > 0 ? "UPDATE" : compared.value < 0 ? "OLDER" : "SAME",
                comparedBy: compared.field, source: source, remote: remote, error: null
            };
        } catch (e) {
            return { status: "ERROR", comparedBy: null, source: source, remote: remote,
                error: e && e.message ? e.message : String(e) };
        }
    };

    return {
        VersClient: VersClient,
        VersError: VersError,
        DEFAULT_SOURCES: DEFAULT_SOURCES.slice(),
        validApp: validApp,
        compareVersions: compareVersions
    };
}));
