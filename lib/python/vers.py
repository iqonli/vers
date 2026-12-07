# MIT License
#
# Copyright (c) 2026 IQ Online Studio
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
# by IQ Online Studio, github.com/iqonli/vers

"""libiqonlivers: dependency-free Python client."""
import datetime as _dt
import json as _json
import re as _re
import urllib.parse as _up
import urllib.request as _ur

DEFAULT_SOURCES = ()
SCHEMA_VERSION = 1
_ALLOWED_APP = set("abcdefghijklmnopqrstuvwxyz0123456789-._~!$&'()+,;=@")
_RESERVED = {"con", "prn", "aux", "nul", "conin$", "conout$"}
_RESERVED.update("com" + str(i) for i in range(1, 10))
_RESERVED.update("lpt" + str(i) for i in range(1, 10))
_VERSION_CHARS = set("0123456789.+-_")
_DATE_ONLY = _re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
_DATE_TIME = _re.compile(r"^([0-9]{4}-[0-9]{2}-[0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})(Z|[+-][0-9]{2}:[0-9]{2})$")


class VersError(Exception):
    pass


def valid_app(app):
    if not isinstance(app, str) or not app or app in (".", "..", "all") or app.endswith("."):
        return False
    if any(ch not in _ALLOWED_APP for ch in app):
        return False
    return app.split(".", 1)[0] not in _RESERVED


def _invalid_constant(value):
    raise ValueError("invalid JSON constant: " + value)


def _parse(raw):
    return _json.loads(raw, parse_constant=_invalid_constant)


def _schema_ok(value):
    return isinstance(value, dict) and type(value.get("schemaVer")) is int and value["schemaVer"] == SCHEMA_VERSION


def _validate_app(value, expected=None):
    if not _schema_ok(value):
        raise VersError("unsupported or missing schemaVer")
    app = value.get("app")
    if not valid_app(app) or (expected is not None and app != expected):
        raise VersError("invalid or mismatched app")
    return value


def _validate_all(value):
    if not _schema_ok(value) or not isinstance(value.get("apps"), dict):
        raise VersError("invalid all.json")
    for key, record in value["apps"].items():
        if not isinstance(record, dict) or not valid_app(key) or record.get("app") != key:
            raise VersError("invalid app entry in all.json")
    return value


def _decimal_cmp(a, b):
    a = a.lstrip("0") or "0"
    b = b.lstrip("0") or "0"
    if len(a) != len(b):
        return 1 if len(a) > len(b) else -1
    return (a > b) - (a < b)


def _separator_order(value):
    seen, result = set(), []
    for ch in value:
        if ch in ".+-_" and ch not in seen:
            seen.add(ch)
            result.append(ch)
    return result


def _version_cmp(a, b):
    if not isinstance(a, str) or not isinstance(b, str):
        return None
    if any(ch not in _VERSION_CHARS for ch in a + b):
        return (a > b) - (a < b)
    order_a, order_b = _separator_order(a), _separator_order(b)
    common = set(order_a) & set(order_b)
    if [c for c in order_a if c in common] != [c for c in order_b if c in common]:
        return None
    parts_a = _re.split(r"[.+_-]", a)
    parts_b = _re.split(r"[.+_-]", b)
    for i in range(max(len(parts_a), len(parts_b))):
        x = parts_a[i] if i < len(parts_a) else "0"
        y = parts_b[i] if i < len(parts_b) else "0"
        result = _decimal_cmp(x or "0", y or "0")
        if result:
            return result
    return 0


def _date_value(value):
    if not isinstance(value, str):
        return None
    try:
        if _DATE_ONLY.fullmatch(value):
            return _dt.datetime.strptime(value, "%Y-%m-%d").replace(tzinfo=_dt.timezone.utc)
        match = _DATE_TIME.fullmatch(value)
        if not match:
            return None
        date_part, hh, mm, ss, zone = match.groups()
        hour, minute, second = int(hh), int(mm), int(ss)
        if hour > 23 or minute > 59 or second > 59:
            return None
        base = _dt.datetime.strptime(date_part, "%Y-%m-%d").replace(
            hour=hour, minute=minute, second=second, tzinfo=_dt.timezone.utc
        )
        if zone == "Z":
            return base
        zh, zm = int(zone[1:3]), int(zone[4:6])
        if zh > 23 or zm > 59:
            return None
        offset = _dt.timedelta(minutes=zh * 60 + zm)
        if zone[0] == "-":
            offset = -offset
        return base.replace(tzinfo=_dt.timezone(offset)).astimezone(_dt.timezone.utc)
    except (ValueError, OverflowError):
        return None


def compare_versions(local, remote):
    """Return (remote_minus_local, field); raise VersError if incomparable."""
    for field in ("verCode", "verDate", "verName", "verFull"):
        a, b = local.get(field), remote.get(field)
        if field == "verCode":
            if type(a) is int and type(b) is int and a >= 0 and b >= 0:
                return (b > a) - (b < a), field
        elif field == "verDate":
            da, db = _date_value(a), _date_value(b)
            if da is not None and db is not None:
                return (db > da) - (db < da), field
        else:
            result = _version_cmp(a, b)
            if result is not None:
                return -result, field
    raise VersError("no comparable version field")


class VersClient:
    def __init__(self, sources=None, timeout=5):
        self.set_sources(DEFAULT_SOURCES if sources is None else sources)
        self.timeout = timeout

    def set_sources(self, sources):
        self.sources = tuple(s.rstrip("/") for s in sources)

    def add_sources(self, sources):
        self.set_sources(self.sources + tuple(sources))

    def _request(self, url):
        request = _ur.Request(url, headers={
            "Accept": "application/json, text/plain, */*",
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
            "User-Agent": "libiqonlivers/1",
        })
        with _ur.urlopen(request, timeout=self.timeout) as response:
            if not 200 <= response.status < 300:
                raise VersError("HTTP " + str(response.status))
            return response.read().decode("utf-8")

    def _fetch(self, path, validator):
        if not self.sources:
            raise VersError("no data sources configured")
        errors = []
        for source in self.sources:
            try:
                raw = self._request(source + "/" + path.lstrip("/"))
                value = validator(raw)
                return raw, value, source
            except Exception as exc:
                errors.append(source + ": " + str(exc))
        raise VersError("all data sources failed: " + " | ".join(errors))

    def _fetch_app(self, app, require_field=None):
        if not valid_app(app):
            raise VersError("invalid app identifier")

        def validate(raw):
            value = _validate_app(_parse(raw), app)
            if require_field is not None and require_field not in value:
                raise VersError("field not found")
            return value

        return self._fetch(app + ".json", validate)

    def get_raw_app(self, app):
        return self._fetch_app(app)[0]

    def get_app(self, app):
        return self._fetch_app(app)[1]

    def get_field(self, app, field):
        if not isinstance(field, str):
            raise VersError("invalid field name")
        return self._fetch_app(app, field)[1][field]

    def get_field_text(self, app, field):
        if not valid_app(app) or not isinstance(field, str) or not field or "/" in field or "\\" in field:
            raise VersError("invalid app or field name")
        encoded = _up.quote(field, safe="-._~!$&'()+,;=@")
        return self._fetch(app + "/" + encoded + ".txt", lambda raw: raw)[1]

    def get_raw_all(self):
        return self._fetch("all.json", lambda raw: _validate_all(_parse(raw)))[0]

    def get_all(self):
        return self._fetch("all.json", lambda raw: _validate_all(_parse(raw)))[1]

    def check(self, local_json):
        source = None
        remote = None
        try:
            local = _parse(local_json) if isinstance(local_json, str) else local_json
            _validate_app(local)
            _, remote, source = self._fetch_app(local["app"])
            result, field = compare_versions(local, remote)
            status = "UPDATE" if result > 0 else "OLDER" if result < 0 else "SAME"
            return {"status": status, "comparedBy": field, "source": source, "remote": remote, "error": None}
        except Exception as exc:
            return {"status": "ERROR", "comparedBy": None, "source": source, "remote": remote, "error": str(exc)}


__all__ = ["VersClient", "VersError", "DEFAULT_SOURCES", "valid_app", "compare_versions"]
