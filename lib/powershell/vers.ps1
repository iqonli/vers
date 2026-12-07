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

param(
    [ValidateSet("raw-app","app","field","field-text","raw-all","all","check")]
    [string]$Command,
    [Alias("App")]
    [string]$AppId,
    [string]$Field,
    [string]$LocalJson,
    [string[]]$Sources,
    [string[]]$AddSources,
    [int]$Timeout = 5
)

$script:VersSchema = 1
function Set-VersSources([string[]]$Values) {
    $script:VersSources = @($Values | ForEach-Object { $_.TrimEnd('/') })
}

function Add-VersSources([string[]]$Values) {
    Set-VersSources -Values (@($script:VersSources) + @($Values))
}

Set-VersSources -Values $Sources
if ($AddSources) { Add-VersSources -Values $AddSources }
if ($Timeout -le 0) { $Timeout = 5 }

function Test-VersApp([string]$Value) {
    if ([string]::IsNullOrEmpty($Value) -or $Value -in @(".", "..", "all") -or $Value.EndsWith(".")) { return $false }
    if ($Value -cnotmatch "^[a-z0-9._~!$&'()+,;=@-]+\z") { return $false }
    $base = $Value.Split('.')[0]
    if ($base -in @("con","prn","aux","nul","conin$","conout$")) { return $false }
    for ($i = 1; $i -le 9; $i++) {
        if ($base -eq "com$i" -or $base -eq "lpt$i") { return $false }
    }
    return $true
}

function ConvertFrom-VersObject([string]$Raw) {
    $parameters = (Get-Command ConvertFrom-Json).Parameters
    if ($parameters.ContainsKey('AsHashtable')) {
        $parseOptions = @{ InputObject = $Raw; AsHashtable = $true; ErrorAction = 'Stop' }
        if ($parameters.ContainsKey('DateKind')) { $parseOptions.DateKind = 'String' }
        $value = ConvertFrom-Json @parseOptions
    } else {
        Add-Type -AssemblyName System.Web.Extensions
        $parser = New-Object System.Web.Script.Serialization.JavaScriptSerializer
        $parser.MaxJsonLength = [int]::MaxValue
        $value = $parser.DeserializeObject($Raw)
    }
    if ($value -isnot [System.Collections.IDictionary]) { throw "JSON root must be an object" }
    return ,$value
}

function Test-VersSchema($Value) {
    if ($null -eq $Value["schemaVer"] -or $Value["schemaVer"] -is [bool]) { return $false }
    if ($Value["schemaVer"] -isnot [byte] -and $Value["schemaVer"] -isnot [int16] -and
        $Value["schemaVer"] -isnot [int32] -and $Value["schemaVer"] -isnot [int64] -and
        $Value["schemaVer"] -isnot [uint16] -and $Value["schemaVer"] -isnot [uint32] -and
        $Value["schemaVer"] -isnot [uint64]) { return $false }
    return ([string]$Value["schemaVer"] -ceq "1")
}

function Assert-VersApp($Value, [string]$Expected = $null) {
    if (-not (Test-VersSchema $Value)) { throw "unsupported or missing schemaVer" }
    if ($Value["app"] -isnot [string] -or -not (Test-VersApp $Value["app"]) -or
        (-not [string]::IsNullOrEmpty($Expected) -and $Value["app"] -cne $Expected)) {
        throw "invalid or mismatched app"
    }
    return $Value
}

function Assert-VersAll([string]$Raw) {
    $value = ConvertFrom-VersObject $Raw
    if (-not (Test-VersSchema $value) -or $null -eq $value["apps"] -or $value["apps"] -isnot [System.Collections.IDictionary]) {
        throw "invalid all.json"
    }
    foreach ($property in $value["apps"].GetEnumerator()) {
        if (-not (Test-VersApp $property.Key) -or $property.Value -isnot [System.Collections.IDictionary] -or
            $property.Value["app"] -isnot [string] -or $property.Value["app"] -cne $property.Key) {
            throw "invalid app entry in all.json"
        }
    }
    return $value
}

function Invoke-VersRequest([string]$Url) {
    $response = Invoke-WebRequest -Uri $Url -Method Get -TimeoutSec $Timeout -UseBasicParsing -Headers @{ "Accept" = "application/json, text/plain, */*"; "Cache-Control" = "no-cache" } -ErrorAction Stop
    if ($response.StatusCode -lt 200 -or $response.StatusCode -ge 300) { throw "HTTP $($response.StatusCode)" }
    return [string]$response.Content
}

function Invoke-VersFetch([string]$Path, [scriptblock]$Validator, [object[]]$ValidatorArguments = @()) {
    if ($script:VersSources.Count -eq 0) { throw "no data sources configured" }
    $errors = New-Object System.Collections.Generic.List[string]
    foreach ($source in $script:VersSources) {
        try {
            $raw = Invoke-VersRequest ($source + "/" + $Path.TrimStart('/'))
            $value = & $Validator $raw @ValidatorArguments
            return [pscustomobject]@{ Raw = $raw; Value = $value; Source = $source }
        } catch {
            $errors.Add($source + ": " + $_.Exception.Message)
        }
    }
    throw ("all data sources failed: " + [string]::Join(" | ", $errors))
}

function Get-VersAppInternal([string]$Id, [string]$RequiredField = $null, [bool]$RequireField = $false) {
    if (-not (Test-VersApp $Id)) { throw "invalid app identifier" }
    return Invoke-VersFetch -Path ($Id + ".json") -Validator {
        param($raw, $expectedId, $requiredField, $requireField)
        $value = ConvertFrom-VersObject $raw
        Assert-VersApp $value $expectedId | Out-Null
        if ($requireField -and -not $value.ContainsKey($requiredField)) {
            throw "field not found: $requiredField"
        }
        return $value
    } -ValidatorArguments @($Id, $RequiredField, $RequireField)
}

function Get-VersRawApp([string]$Id) {
    $fetched = Get-VersAppInternal $Id
    return $fetched.Raw
}
function Get-VersApp([string]$Id) {
    return ,(Get-VersAppInternal $Id).Value
}

function Get-VersField([string]$Id, [string]$Name) {
    $fetched = Get-VersAppInternal $Id $Name $true
    return ,$fetched.Value[$Name]
}

function Get-VersFieldText([string]$Id, [string]$Name) {
    if (-not (Test-VersApp $Id) -or [string]::IsNullOrEmpty($Name) -or $Name.Contains("/") -or $Name.Contains("\")) {
        throw "invalid app or field name"
    }
    $encoded = [uri]::EscapeDataString($Name)
    return (Invoke-VersFetch ($Id + "/" + $encoded + ".txt") { param($raw) return $raw }).Raw
}

function Get-VersRawAll() {
    return (Invoke-VersFetch "all.json" { param($raw) Assert-VersAll $raw | Out-Null; return $raw }).Raw
}
function Get-VersAll() {
    $fetched = Invoke-VersFetch "all.json" { param($raw) Assert-VersAll $raw | Out-Null; return $raw }
    return ,(ConvertFrom-VersObject ([string]$fetched.Raw))
}

function Get-VersDecimalCompare([string]$A, [string]$B) {
    $xText = $A.TrimStart('0'); $yText = $B.TrimStart('0')
    if ($xText.Length -eq 0) { $xText = "0" }; if ($yText.Length -eq 0) { $yText = "0" }
    $x = [System.Numerics.BigInteger]::Parse($xText)
    $y = [System.Numerics.BigInteger]::Parse($yText)
    return $y.CompareTo($x)
}

function Get-VersSeparatorOrder([string]$Value) {
    $result = New-Object System.Collections.Generic.List[char]
    foreach ($c in $Value.ToCharArray()) {
        if (".+-_".Contains($c) -and -not $result.Contains($c)) { $result.Add($c) }
    }
    return ,$result
}

function Compare-VersUnicode([string]$A, [string]$B) {
    $aa = New-Object System.Collections.Generic.List[int]
    $bb = New-Object System.Collections.Generic.List[int]
    for ($i = 0; $i -lt $A.Length; $i++) {
        if ([char]::IsHighSurrogate($A[$i]) -and $i + 1 -lt $A.Length -and [char]::IsLowSurrogate($A[$i + 1])) {
            $i++; $aa.Add([char]::ConvertToUtf32($A[$i - 1], $A[$i]))
        } else { $aa.Add([int]$A[$i]) }
    }
    for ($i = 0; $i -lt $B.Length; $i++) {
        if ([char]::IsHighSurrogate($B[$i]) -and $i + 1 -lt $B.Length -and [char]::IsLowSurrogate($B[$i + 1])) {
            $i++; $bb.Add([char]::ConvertToUtf32($B[$i - 1], $B[$i]))
        } else { $bb.Add([int]$B[$i]) }
    }
    for ($i = 0; $i -lt [Math]::Min($aa.Count, $bb.Count); $i++) {
        if ($aa[$i] -ne $bb[$i]) { return [Math]::Sign($aa[$i] - $bb[$i]) }
    }
    return [Math]::Sign($aa.Count - $bb.Count)
}

function Compare-VersName([string]$A, [string]$B) {
    if ($A -cnotmatch "^[0-9.+_-]*\z" -or $B -cnotmatch "^[0-9.+_-]*\z") {
        $unicodeResult = Compare-VersUnicode $A $B
        return -$unicodeResult
    }
    $oa = Get-VersSeparatorOrder $A
    $ob = Get-VersSeparatorOrder $B
    $pa = -join @($oa | Where-Object { $ob.Contains($_) })
    $pb = -join @($ob | Where-Object { $oa.Contains($_) })
    if ($pa -cne $pb) { return $null }
    $aa = [regex]::Split($A, "[.+_-]")
    $bb = [regex]::Split($B, "[.+_-]")
    for ($i = 0; $i -lt [Math]::Max($aa.Length, $bb.Length); $i++) {
        $x = if ($i -lt $aa.Length) { $aa[$i] } else { "0" }
        $y = if ($i -lt $bb.Length) { $bb[$i] } else { "0" }
        if ($x.Length -eq 0) { $x = "0" }; if ($y.Length -eq 0) { $y = "0" }
        $cmp = Get-VersDecimalCompare $x $y
        if ($cmp -ne 0) { return $cmp }
    }
    return 0
}

function Get-VersDateValue($Value) {
    if ($Value -isnot [string]) { return $null }
    $m = [regex]::Match($Value, '^([0-9]{4})-([0-9]{2})-([0-9]{2})\z')
    if ($m.Success) {
        try { return [datetime]::SpecifyKind([datetime]::ParseExact($Value, "yyyy-MM-dd", [Globalization.CultureInfo]::InvariantCulture), [DateTimeKind]::Utc).Ticks }
        catch { return $null }
    }
    $m = [regex]::Match($Value, '^([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})(Z|([+-])([0-9]{2}):([0-9]{2}))\z')
    if (-not $m.Success) { return $null }
    try {
        $h = [int]$m.Groups[4].Value; $mi = [int]$m.Groups[5].Value; $sec = [int]$m.Groups[6].Value
        if ($h -gt 23 -or $mi -gt 59 -or $sec -gt 59) { return $null }
        $dateText = $m.Groups[1].Value + "-" + $m.Groups[2].Value + "-" + $m.Groups[3].Value
        $base = [datetime]::ParseExact($dateText, "yyyy-MM-dd", [Globalization.CultureInfo]::InvariantCulture)
        $local = $base.AddHours($h).AddMinutes($mi).AddSeconds($sec)
        $offset = 0
        if ($m.Groups[7].Value -ne "Z") {
            $oh = [int]$m.Groups[9].Value; $om = [int]$m.Groups[10].Value
            if ($oh -gt 23 -or $om -gt 59) { return $null }
            $offset = ($oh * 60 + $om) * 60
            if ($m.Groups[8].Value -eq "-") { $offset = -$offset }
        }
        return [datetime]::SpecifyKind($local.AddSeconds(-$offset), [DateTimeKind]::Utc).Ticks
    } catch { return $null }
}

function Get-VersInteger($Value) {
    if ($null -eq $Value -or $Value -is [bool] -or $Value -is [double] -or $Value -is [single]) { return $null }
    if ($Value -isnot [byte] -and $Value -isnot [int16] -and $Value -isnot [int32] -and
        $Value -isnot [int64] -and $Value -isnot [uint16] -and $Value -isnot [uint32] -and
        $Value -isnot [uint64] -and $Value -isnot [decimal] -and $Value -isnot [System.Numerics.BigInteger]) { return $null }
    try {
        $n = [System.Numerics.BigInteger]::Parse([string]$Value, [Globalization.CultureInfo]::InvariantCulture)
        if ($n.Sign -lt 0) { return $null }
        return $n
    } catch { return $null }
}

function Compare-VersRecords($Local, $Remote) {
    foreach ($field in @("verCode", "verDate", "verName", "verFull")) {
        if (-not $Local.ContainsKey($field) -or -not $Remote.ContainsKey($field)) { continue }
        $lp = $Local[$field]; $rp = $Remote[$field]
        if ($field -eq "verCode") {
            $a = Get-VersInteger $lp; $b = Get-VersInteger $rp
            if ($null -ne $a -and $null -ne $b) { return [pscustomobject]@{ Value = $b.CompareTo($a); Field = $field } }
        } elseif ($field -eq "verDate") {
            $a = Get-VersDateValue $lp; $b = Get-VersDateValue $rp
            if ($null -ne $a -and $null -ne $b) { return [pscustomobject]@{ Value = [Math]::Sign($b - $a); Field = $field } }
        } elseif ($lp -is [string] -and $rp -is [string]) {
            $cmp = Compare-VersName $lp $rp
            if ($null -ne $cmp) { return [pscustomobject]@{ Value = $cmp; Field = $field } }
        }
    }
    throw "no comparable version field"
}

function Test-VersUpdate([string]$Json) {
    $source = $null; $remote = $null
    try {
        $local = ConvertFrom-VersObject $Json
        Assert-VersApp $local | Out-Null
        $fetched = Get-VersAppInternal ([string]$local["app"])
        $source = $fetched.Source; $remote = ConvertFrom-VersObject ([string]$fetched.Raw)
        $cmp = Compare-VersRecords $local $remote
        $status = if ($cmp.Value -gt 0) { "UPDATE" } elseif ($cmp.Value -lt 0) { "OLDER" } else { "SAME" }
        return [pscustomobject]@{ Status = $status; ComparedBy = $cmp.Field; Source = $source; Remote = $remote; Error = $null }
    } catch {
        return [pscustomobject]@{ Status = "ERROR"; ComparedBy = $null; Source = $source; Remote = $remote; Error = $_.Exception.Message }
    }
}

if ($Command) {
    [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
    switch ($Command) {
        "raw-app" { [Console]::Out.Write((Get-VersRawApp $AppId)) }
        "app" { Get-VersApp $AppId | ConvertTo-Json -Depth 100 }
        "field" { ConvertTo-Json -InputObject (Get-VersField $AppId $Field) -Depth 100 }
        "field-text" { [Console]::Out.Write((Get-VersFieldText $AppId $Field)) }
        "raw-all" { [Console]::Out.Write((Get-VersRawAll)) }
        "all" { Get-VersAll | ConvertTo-Json -Depth 100 }
        "check" {
            if (-not $LocalJson) { throw "check requires -LocalJson" }
            $jsonText = if (Test-Path -LiteralPath $LocalJson) { Get-Content -LiteralPath $LocalJson -Raw } else { $LocalJson }
            Test-VersUpdate $jsonText | ConvertTo-Json -Depth 100
        }
    }
}
