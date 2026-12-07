#!/bin/sh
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

set -eu
. ./lib/shell/vers.sh
base=http://127.0.0.1:8765
VERS_SOURCES="$base/bad $base"
export VERS_SOURCES
assert() { [ "$1" = "$2" ] || { echo "ASSERT failed: $3 (got '$1', expected '$2')" >&2; exit 1; }; }

vers_valid_app demo.app_1
if vers_valid_app ../demo; then echo "accepted traversal app" >&2; exit 1; fi
raw=$(vers_get_raw_app demo)
case "$raw" in *'"schemaVer":1'*) ;; *) echo "raw app failed" >&2; exit 1 ;; esac
name=$(vers_get_field demo name | jq -r .)
assert "$name" "Demo App" "getField"
note=$(vers_get_field_text demo note)
assert "$note" "plain text; not JSON" "plain TXT"
empty=$(vers_get_field_text demo empty)
assert "$empty" "" "empty TXT"
all=$(vers_get_all | jq -r '.apps.demo.app')
assert "$all" "demo" "getAll"
raw_all=$(vers_get_raw_all)
case "$raw_all" in *'"apps"'*) ;; *) echo "raw all failed" >&2; exit 1 ;; esac

result=$(vers_check '{"schemaVer":1,"app":"demo","verCode":1,"verDate":"1900-01-01","verFull":"0"}')
assert "$(printf '%s' "$result" | jq -r .status)" "UPDATE" "verCode direction"
assert "$(printf '%s' "$result" | jq -r .comparedBy)" "verCode" "verCode priority"
result=$(vers_check '{"schemaVer":1,"app":"demo","verCode":3}')
assert "$(printf '%s' "$result" | jq -r .status)" "OLDER" "older"
result=$(vers_check '{"schemaVer":1,"app":"demo","verCode":-1,"verDate":"invalid","verName":"1.2+3-4_5","verFull":"1.9.0_1"}')
assert "$(printf '%s' "$result" | jq -r .status)" "UPDATE" "version direction"
assert "$(printf '%s' "$result" | jq -r .comparedBy)" "verFull" "separator fallback"
result=$(vers_check '{"schemaVer":1,"app":"demo","verCode":-1,"verDate":"2026-12-07T01:00:00+01:00"}')
assert "$(printf '%s' "$result" | jq -r .status)" "SAME" "date offset"
echo "POSIX Shell client: PASS"

# Read one JSON object per line; no shell interpolation of fixture data.
jq -c 'to_entries[]' tests/conformance.json | while IFS= read -r entry; do
    i=$(printf '%s' "$entry" | jq -r .key)
    c=$(printf '%s' "$entry" | jq -c .value)
    VERS_SOURCES="$base/case/$i $base"
    local_record=$(printf '%s' "$c" | jq -c .local)
    got=$(vers_check "$local_record") || true
    expected=$(printf '%s' "$c" | jq -c '[.status,.field]')
    actual=$(printf '%s' "$got" | jq -c '[.status,.comparedBy]')
    assert "$actual" "$expected" "shared case $i: $(printf '%s' "$c" | jq -r .name)"
    assert "$(printf '%s' "$got" | jq -r .source)" "$base/case/$i" "source retention"
done
VERS_SOURCES="$base/fields/missing $base/fields/good"
assert "$(vers_get_field demo '' | jq -r .)" "empty-key" "empty key fallback"
assert "$(vers_get_field demo flag)" "false" "false field"
assert "$(vers_get_field demo nil)" "null" "null field"
echo "POSIX Shell conformance: PASS"

jq -c 'to_entries[]' tests/transport.json | while IFS= read -r entry; do
    i=$(printf '%s' "$entry" | jq -r .key)
    VERS_SOURCES="$base/transport/$i $base"
    assert "$(vers_get_app demo | jq -r .verCode)" "2" "app transport $i"
    assert "$(vers_get_all | jq -r .apps.demo.verCode)" "2" "all transport $i"
done
echo "POSIX Shell transport: PASS"

jq -c 'to_entries[] | .key as $kind | .value[] | {kind:$kind,value:.}' tests/identifiers.json | while IFS= read -r row; do
    kind=$(printf '%s' "$row" | jq -r .kind)
    value=$(printf '%s' "$row" | jq -j .value; printf '.')
    value=${value%.}
    if vers_valid_app "$value"; then got=valid; else got=invalid; fi
    assert "$got" "$kind" "identifier $row"
done
echo "POSIX Shell identifiers: PASS"

vers_set_sources
assert "$VERS_SOURCES" "" "empty sources"
result=$(vers_check '{"schemaVer":1,"app":"demo","verCode":1}') || true
assert "$(printf '%s' "$result" | jq -r .status)" ERROR "empty check"
vers_set_sources "$base/bad/"
vers_add_sources "$base/"
vers_add_sources
assert "$VERS_SOURCES" "$base/bad $base" "append order"
assert "$(vers_get_app demo | jq -r .verCode)" 2 "append/fallback"
vers_set_sources
if vers_get_app demo >/dev/null 2>&1; then echo 'empty configuration succeeded' >&2; exit 1; fi
echo "POSIX Shell source configuration: PASS"
