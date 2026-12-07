#!/bin/sh
set -eu
. ./res/shell/vers.sh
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
