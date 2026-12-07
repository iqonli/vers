#!/bin/sh
# libiqonlivers POSIX Shell client. Requires curl, jq, awk and GNU date.
# Source this file to use the vers_* functions.

if [ -z "$(printenv VERS_SOURCES 2>/dev/null || true)" ]; then
    VERS_SOURCES="https://iqonli.com/vers https://iqonlivers.onrender.com https://raw.githubusercontent.com/iqonli/vers/main https://cdn.jsdelivr.net/gh/iqonli/vers@main https://iqonli.github.io/vers"
fi
if [ -z "$(printenv VERS_TIMEOUT 2>/dev/null || true)" ]; then VERS_TIMEOUT=5; fi

vers_valid_app() {
    awk -v app="$1" 'BEGIN {
        allowed="abcdefghijklmnopqrstuvwxyz0123456789-._~!$&\047()+,;=@"
        if (app == "" || app == "." || app == ".." || substr(app,length(app),1) == ".") exit 1
        for (i=1; i<=length(app); i++) if (index(allowed,substr(app,i,1)) == 0) exit 1
        split(app, parts, "."); base=parts[1]
        if (base == "con" || base == "prn" || base == "aux" || base == "nul" ||
            base == "conin$" || base == "conout$" ||
            base ~ /^com[1-9]$/ || base ~ /^lpt[1-9]$/) exit 1
        exit 0
    }'
}

vers_validate_app_file() {
    jq -e --arg app "$2" '
        type == "object" and
        (.schemaVer | type == "number") and .schemaVer == 1 and
        (.app | type == "string") and .app == $app
    ' "$1" >/dev/null
}

vers_validate_all_file() {
    jq -e '
        def validapp:
            type == "string" and
            test("^[a-z0-9._~!$&\u0027()+,;=@-]+$") and
            . != "." and . != ".." and (endswith(".") | not) and
            (split(".")[0] as $b |
                (["con","prn","aux","nul","conin$","conout$"] + [range(1;10)|"com"+tostring] + [range(1;10)|"lpt"+tostring] | index($b) == null));
        type == "object" and
        (.schemaVer | type == "number") and .schemaVer == 1 and
        (.apps | type == "object") and
        (.apps | to_entries | all(.[]; (.key | validapp) and (.value | type == "object") and (.value.app | type == "string") and .value.app == .key))
    ' "$1" >/dev/null
}

vers_accept_file() { test -f "$1"; }

vers_fetch() {
    path=$1
    validator=$2
    shift 2
    errors=
    for source in $VERS_SOURCES; do
        vers_fetch_tmp=$(mktemp) || return 1
        if curl -fsSL --connect-timeout "$VERS_TIMEOUT" --max-time "$VERS_TIMEOUT" \
            -H 'Cache-Control: no-cache' -H 'Accept: application/json, text/plain, */*' \
            "$source/$path" -o "$vers_fetch_tmp" 2>/dev/null && "$validator" "$vers_fetch_tmp" "$@"; then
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

vers_get_raw_app() {
    vers_valid_app "$1" || { echo "invalid app identifier" >&2; return 1; }
    vers_fetch "$1.json" vers_validate_app_file "$1"
}

vers_get_app() {
    vers_get_raw_app "$1" | jq .
}

vers_get_field() {
    app=$1
    field=$2
    vers_valid_app "$app" || return 1
    [ -n "$field" ] || { echo "invalid field name" >&2; return 1; }
    vers_get_raw_app "$app" | jq -e --arg field "$field" '
        if has($field) then .[$field] else error("field not found") end
    '
}

vers_get_field_text() {
    app=$1
    field=$2
    vers_valid_app "$app" || return 1
    case "$field" in ""|*/*|*\\*) echo "invalid app or field name" >&2; return 1 ;; esac
    encoded=$(jq -nr --arg value "$field" '$value | @uri') || return 1
    vers_fetch "$app/$encoded.txt" vers_accept_file
}

vers_get_raw_all() {
    vers_fetch "vers.json" vers_validate_all_file
}

vers_get_all() {
    vers_get_raw_all | jq .
}

vers_decimal_compare() {
    awk -v a="$1" -v b="$2" 'BEGIN {
        sub(/^0+/, "", a); sub(/^0+/, "", b)
        if (a == "") a="0"; if (b == "") b="0"
        if (length(b) > length(a)) print 1
        else if (length(b) < length(a)) print -1
        else if (b == a) print 0
        else print (b > a ? 1 : -1)
    }'
}

vers_version_compare() {
    a=$1
    b=$2
    if ! printf '%s' "$a$b" | LC_ALL=C grep -Eq '^[0-9.+_-]*$'; then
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
            if (y!=x) { print (y>x?1:-1); exit }
        }
        print 0
    }'
}

vers_date_epoch() {
    value=$1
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
                av=$(printf '%s' "$a" | jq -r 'if type=="string" then . else empty end')
                bv=$(printf '%s' "$b" | jq -r 'if type=="string" then . else empty end')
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
                av=$(printf '%s' "$a" | jq -r 'if type=="string" then . else empty end')
                bv=$(printf '%s' "$b" | jq -r 'if type=="string" then . else empty end')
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

vers_check() {
    local_json=$1
    if ! printf '%s' "$local_json" | jq -e '
        type == "object" and (.schemaVer | type == "number") and .schemaVer == 1 and
        (.app | type == "string")
    ' >/dev/null; then
        printf '%s\n' '{"status":"ERROR","error":"invalid local app or schema"}'
        return 1
    fi
    app=$(printf '%s' "$local_json" | jq -er '.app | select(type=="string")') || {
        printf '%s\n' '{"status":"ERROR","error":"invalid local app"}'
        return 1
    }
    vers_valid_app "$app" || {
        printf '%s\n' '{"status":"ERROR","error":"invalid local app"}'
        return 1
    }
    vers_check_tmp=$(mktemp) || return 1
    if ! vers_fetch "$app.json" vers_validate_app_file "$app" >"$vers_check_tmp"; then
        rm -f "$vers_check_tmp"
        printf '%s\n' '{"status":"ERROR","error":"all data sources failed"}'
        return 1
    fi
    remote=$(cat "$vers_check_tmp")
    rm -f "$vers_check_tmp"
    compared=$(vers_compare_records "$local_json" "$remote") || {
        printf '%s\n' '{"status":"ERROR","error":"no comparable version field"}'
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
}
