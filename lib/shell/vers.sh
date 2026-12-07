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

# libiqonlivers POSIX Shell client. Requires curl, jq, awk and GNU date.
# Source this file to use the vers_* functions.

: "${VERS_SOURCES:=}"

vers_clean_sources() (
    separator=
    for url in "$@"; do
        while [ "${url%/}" != "$url" ]; do url=${url%/}; done
        printf '%s%s' "$separator" "$url"
        separator=' '
    done
)

vers_set_sources() { VERS_SOURCES=$(vers_clean_sources "$@"); }

vers_add_sources() {
    vers_new_sources=$(vers_clean_sources "$@")
    if [ -n "$vers_new_sources" ]; then VERS_SOURCES="${VERS_SOURCES:+$VERS_SOURCES }$vers_new_sources"; fi
}

if [ -z "${VERS_TIMEOUT:-}" ]; then VERS_TIMEOUT=5; fi

vers_valid_app() {
    VERS_APP_VALUE=$1 awk 'BEGIN {
        app=ENVIRON["VERS_APP_VALUE"]
        allowed="abcdefghijklmnopqrstuvwxyz0123456789-._~!$&\047()+,;=@"
        if (app == "" || app == "." || app == ".." || app == "all" || substr(app,length(app),1) == ".") exit 1
        for (i=1; i<=length(app); i++) if (index(allowed,substr(app,i,1)) == 0) exit 1
        split(app, parts, "."); base=parts[1]
        if (base == "con" || base == "prn" || base == "aux" || base == "nul" ||
            base == "conin$" || base == "conout$" ||
            base ~ /^com[1-9]$/ || base ~ /^lpt[1-9]$/) exit 1
        exit 0
    }'
}

vers_validate_app_file() {
    jq -se --arg app "$2" '
        length == 1 and (.[0] | type == "object" and
        (.schemaVer | type == "number") and .schemaVer == 1 and
        (.app | type == "string") and .app == $app)
    ' "$1" >/dev/null
}

vers_validate_all_file() {
    jq -se '
        def validapp:
            type == "string" and
            (test("[^a-z0-9._~!$&\u0027()+,;=@-]") | not) and length > 0 and
            . != "." and . != ".." and . != "all" and (endswith(".") | not) and
            (split(".")[0] as $b |
                (["con","prn","aux","nul","conin$","conout$"] + [range(1;10)|"com"+tostring] + [range(1;10)|"lpt"+tostring] | index($b) == null));
        length == 1 and (.[0] | type == "object" and
        (.schemaVer | type == "number") and .schemaVer == 1 and
        (.apps | type == "object") and
        (.apps | to_entries | all(.[]; (.key | validapp) and (.value | type == "object") and (.value.app | type == "string") and .value.app == .key)))
    ' "$1" >/dev/null
}

vers_accept_file() { test -f "$1"; }

vers_fetch() {
    [ -n "$VERS_SOURCES" ] || {
        errors='no data sources configured'
        echo "$errors" >&2
        return 1
    }
    path=$1
    validator=$2
    shift 2
    errors=
    for source in $VERS_SOURCES; do
        while [ "${source%/}" != "$source" ]; do source=${source%/}; done
        vers_fetch_tmp=$(mktemp) || return 1
        if vers_http_status=$(curl -sSL --write-out '%{http_code}' --connect-timeout "$VERS_TIMEOUT" --max-time "$VERS_TIMEOUT" \
            -H 'Cache-Control: no-cache' -H 'Accept: application/json, text/plain, */*' \
            "$source/$path" -o "$vers_fetch_tmp" 2>/dev/null) &&
            [ "$vers_http_status" -ge 200 ] && [ "$vers_http_status" -lt 300 ] && "$validator" "$vers_fetch_tmp" "$@" 2>/dev/null; then
            VERS_SOURCE=$source
            cat "$vers_fetch_tmp"
            rm -f "$vers_fetch_tmp"
            return 0
        fi
        errors="$errors$source: request or validation failed; "
        rm -f "$vers_fetch_tmp"
    done
    printf 'all data sources failed: %s\n' "$errors" >&2
    return 1
}

vers_get_raw_app() (
    vers_valid_app "$1" || { echo "invalid app identifier" >&2; return 1; }
    vers_fetch "$1.json" vers_validate_app_file "$1"
)

vers_get_app() (
    vers_parsed_raw=$(vers_get_raw_app "$1") || return 1
    printf '%s' "$vers_parsed_raw" | jq .
)

vers_validate_field_file() {
    vers_validate_app_file "$1" "$2" && jq -e --arg field "$3" 'has($field)' "$1" >/dev/null
}

vers_get_field() (
    vers_valid_app "$1" || return 1
    vers_field_raw=$(vers_fetch "$1.json" vers_validate_field_file "$1" "$2") || return 1
    printf '%s' "$vers_field_raw" | jq --arg field "$2" '.[$field]'
)

vers_get_field_text() (
    app=$1
    field=$2
    vers_valid_app "$app" || return 1
    case "$field" in ""|*/*|*\\*) echo "invalid app or field name" >&2; return 1 ;; esac
    encoded=$(jq -nr --arg value "$field" '$value | @uri') || return 1
    vers_fetch "$app/$encoded.txt" vers_accept_file
)

vers_get_raw_all() (
    vers_fetch "all.json" vers_validate_all_file
)

vers_get_all() (
    vers_parsed_raw=$(vers_get_raw_all) || return 1
    printf '%s' "$vers_parsed_raw" | jq .
)

vers_decimal_compare() {
    awk -v a="$1" -v b="$2" 'BEGIN {
        sub(/^0+/, "", a); sub(/^0+/, "", b)
        if (a == "") a="0"; if (b == "") b="0"
        if (length(b) > length(a)) print 1
        else if (length(b) < length(a)) print -1
        else if (("x" b) == ("x" a)) print 0
        else print (("x" b) > ("x" a) ? 1 : -1)
    }'
}

vers_version_compare() {
    a=$1
    b=$2
    if ! jq -en --arg a "$a" --arg b "$b" '($a + $b | test("[^0-9.+_-]") | not)' >/dev/null; then
        jq -nr --arg a "$a" --arg b "$b" '
            ($a | explode) as $aa | ($b | explode) as $bb |
            if $aa == $bb then 0 elif $aa > $bb then -1 else 1 end
        '
        return $?
    fi
    awk -v a="$a" -v b="$b" 'BEGIN {
        oa=""; ob=""
        for (i=1; i<=length(a); i++) {
            c=substr(a,i,1)
            if (index(".+-_",c) && index(oa,c)==0) oa=oa c
        }
        for (i=1; i<=length(b); i++) {
            c=substr(b,i,1)
            if (index(".+-_",c) && index(ob,c)==0) ob=ob c
        }
        pa=""; pb=""
        for (i=1; i<=length(oa); i++) {
            c=substr(oa,i,1)
            if (index(ob,c)) pa=pa c
        }
        for (i=1; i<=length(ob); i++) {
            c=substr(ob,i,1)
            if (index(oa,c)) pb=pb c
        }
        if (pa != pb) exit 2
        na=split(a,A,/[.+_-]/); nb=split(b,B,/[.+_-]/)
        n=(na>nb?na:nb)
        for (i=1; i<=n; i++) {
            x=(i<=na && A[i]!=""?A[i]:"0")
            y=(i<=nb && B[i]!=""?B[i]:"0")
            sub(/^0+/,"",x); sub(/^0+/,"",y)
            if (x=="") x="0"; if (y=="") y="0"
            if (length(y)>length(x)) { print 1; exit }
            if (length(y)<length(x)) { print -1; exit }
            if (("x" y)!=("x" x)) { print (("x" y)>("x" x)?1:-1); exit }
        }
        print 0
    }'
}

vers_date_epoch() {
    value=$1
    case "$value" in *'
'*) return 1 ;; esac
    case "$value" in
        ????-??-??)
            printf '%s' "$value" | LC_ALL=C grep -Eq '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' || return 1
            datepart=$value
            ;;
        *)
            printf '%s' "$value" | LC_ALL=C grep -Eq '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(Z|[+-][0-9]{2}:[0-9]{2})$' || return 1
            datepart=$(printf '%s' "$value" | cut -c1-10)
            timepart=$(printf '%s' "$value" | cut -c12-19)
            printf '%s' "$timepart" | awk -F: '$1<24 && $2<60 && $3<60 {ok=1} END {exit !ok}' || return 1
            case "$value" in
                *Z) ;;
                *)
                    offset=$(printf '%s' "$value" | sed 's/.*[+-]//')
                    printf '%s' "$offset" | awk -F: '$1<24 && $2<60 {ok=1} END {exit !ok}' || return 1
                    ;;
            esac
            ;;
    esac
    parsed_date=$(date -u -d "$datepart" +%F 2>/dev/null) || return 1
    [ "$parsed_date" = "$datepart" ] || return 1
    if [ "$value" = "$datepart" ]; then
        date -u -d "$datepart 00:00:00 UTC" +%s 2>/dev/null
    else
        date -u -d "$value" +%s 2>/dev/null
    fi
}

vers_compare_records() {
    local_json=$1
    remote_json=$2
    for field in verCode verDate verName verFull; do
        a=$(printf '%s' "$local_json" | jq -c --arg f "$field" 'if has($f) then .[$f] else empty end') || return 1
        b=$(printf '%s' "$remote_json" | jq -c --arg f "$field" 'if has($f) then .[$f] else empty end') || return 1
        [ -n "$a" ] && [ -n "$b" ] || continue
        case "$field" in
            verCode)
                av=$(printf '%s' "$a" | jq -r 'if type=="number" and floor==. and .>=0 and .<=9007199254740991 then tostring else empty end')
                bv=$(printf '%s' "$b" | jq -r 'if type=="number" and floor==. and .>=0 and .<=9007199254740991 then tostring else empty end')
                if [ -n "$av" ] && [ -n "$bv" ]; then
                    cmp=$(vers_decimal_compare "$av" "$bv")
                    printf '%s %s\n' "$cmp" "$field"
                    return 0
                fi
                ;;
            verDate)
                av=$(printf '%s' "$a" | jq -j 'if type=="string" then . else empty end'; printf '.')
                av=${av%.}
                bv=$(printf '%s' "$b" | jq -j 'if type=="string" then . else empty end'; printf '.')
                bv=${bv%.}
                if [ -n "$av" ] && [ -n "$bv" ]; then
                    da=$(vers_date_epoch "$av") || da=
                    db=$(vers_date_epoch "$bv") || db=
                    if [ -n "$da" ] && [ -n "$db" ]; then
                        if [ "$db" -gt "$da" ]; then cmp=1
                        elif [ "$db" -lt "$da" ]; then cmp=-1
                        else cmp=0
                        fi
                        printf '%s %s\n' "$cmp" "$field"
                        return 0
                    fi
                fi
                ;;
            *)
                av=$(printf '%s' "$a" | jq -j 'if type=="string" then . else empty end'; printf '.')
                av=${av%.}
                bv=$(printf '%s' "$b" | jq -j 'if type=="string" then . else empty end'; printf '.')
                bv=${bv%.}
                if [ -n "$av" ] || [ "$a" = '""' ]; then
                    if [ -n "$bv" ] || [ "$b" = '""' ]; then
                        cmp=$(vers_version_compare "$av" "$bv") || continue
                        printf '%s %s\n' "$cmp" "$field"
                        return 0
                    fi
                fi
                ;;
        esac
    done
    return 1
}

vers_error() {
    jq -n --arg error "$1" '{status:"ERROR",comparedBy:null,source:null,remote:null,error:$error}'
}

vers_check() (
    local_json=$1
    if ! printf '%s' "$local_json" | jq -se '
        length == 1 and (.[0] | type == "object" and (.schemaVer | type == "number") and .schemaVer == 1 and
        (.app | type == "string"))
    ' >/dev/null; then
        vers_error "invalid local app or schema"
        return 1
    fi
    app=$(printf '%s' "$local_json" | jq -er '.app | select(type=="string")') || {
        vers_error "invalid local app"
        return 1
    }
    vers_valid_app "$app" || {
        vers_error "invalid local app"
        return 1
    }
    vers_check_tmp=$(mktemp) || return 1
    if ! vers_fetch "$app.json" vers_validate_app_file "$app" >"$vers_check_tmp"; then
        rm -f "$vers_check_tmp"
        vers_error "all data sources failed: $errors"
        return 1
    fi
    remote=$(cat "$vers_check_tmp")
    rm -f "$vers_check_tmp"
    compared=$(vers_compare_records "$local_json" "$remote") || {
        jq -n --arg source "$VERS_SOURCE" --argjson remote "$remote" '{status:"ERROR",comparedBy:null,source:$source,remote:$remote,error:"no comparable version field"}'
        return 1
    }
    set -- $compared
    cmp=$1
    field=$2
    if [ "$cmp" -gt 0 ]; then status=UPDATE
    elif [ "$cmp" -lt 0 ]; then status=OLDER
    else status=SAME
    fi
    jq -n --arg status "$status" --arg field "$field" --arg source "$VERS_SOURCE" \
        --argjson remote "$remote" '{status:$status,comparedBy:$field,source:$source,remote:$remote,error:null}'
)
