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

$ErrorActionPreference = "Stop"
$base = "http://127.0.0.1:8765"
. "$PSScriptRoot/../../lib/powershell/vers.ps1" -Sources @("$base/bad", $base) -Timeout 2

function Assert([bool]$Condition, [string]$Message) {
    if (-not $Condition) { throw "ASSERT: $Message" }
}

Assert (Test-VersApp "demo.app_1") "valid app"
foreach ($bad in @("", ".", "..", "Demo", "demo/", "con", "com1", "name.")) {
    Assert (-not (Test-VersApp $bad)) "reject $bad"
}
$raw = Get-VersRawApp "demo"
Assert ($raw.Contains('"schemaVer":1')) "raw app"
$app = Get-VersApp "demo"
Assert ($app -is [System.Collections.IDictionary] -and $app.name -eq "Demo App") "parsed app object"
Assert ((Get-VersField "demo" "note") -eq "from-json") "JSON field"
Assert ((Get-VersFieldText "demo" "note") -eq ("plain text; not JSON" + [char]10)) "plain TXT"
Assert ((Get-VersFieldText "demo" "empty") -eq "") "empty TXT"
Assert ((Get-VersAll).apps.demo.app -eq "demo") "all apps"
Assert ((Get-VersRawAll).Contains('"apps"')) "raw all"

$result = Test-VersUpdate '{"schemaVer":1,"app":"demo","verCode":1,"verDate":"1900-01-01","verFull":"0"}'
Assert ($result.Status -eq "UPDATE" -and $result.ComparedBy -eq "verCode") "verCode direction/priority"
$result = Test-VersUpdate '{"schemaVer":1,"app":"demo","verCode":3}'
Assert ($result.Status -eq "OLDER") "older"
$result = Test-VersUpdate '{"schemaVer":1,"app":"demo","verCode":-1,"verDate":"invalid","verName":"1.2+3-4_5","verFull":"1.9.0_1"}'
Assert ($result.Status -eq "UPDATE" -and $result.ComparedBy -eq "verFull") "separator fallback"
$result = Test-VersUpdate '{"schemaVer":1,"app":"demo","verCode":-1,"verDate":"2026-12-07T01:00:00+01:00"}'
Assert ($result.Status -eq "SAME" -and $result.ComparedBy -eq "verDate") "date offset"
$result = Test-VersUpdate '{"schemaVer":1,"app":"demo"}'
Assert ($result.Status -eq "ERROR" -and $result.Source -eq $base) "incomparable result"
Assert ((Compare-VersName "a" "b") -eq 1) "Unicode version comparison direction"
Assert ((Compare-VersName "1.999999999999999999" "1.1000000000000000000") -eq 1) "large version segments"
Write-Host "PowerShell client: PASS"

$manifestOptions = @{}
if ((Get-Command ConvertFrom-Json).Parameters.ContainsKey('DateKind')) { $manifestOptions.DateKind = 'String' }
$cases = Get-VersFieldText "demo" "cases" | ConvertFrom-Json @manifestOptions
for ($i = 0; $i -lt $cases.Count; $i++) {
    $c = $cases[$i]
    $source = "$base/case/$i"
    $script:VersSources = @($source, $base)
    $got = Test-VersUpdate ($c.local | ConvertTo-Json -Depth 100 -Compress)
    Assert ($got.Status -ceq $c.status -and $got.ComparedBy -ceq $c.field -and $got.Source -ceq $source) ($c.name + ": " + $got.Status + "/" + $got.ComparedBy + " " + $got.Error)
}
$script:VersSources = @("$base/fields/missing", "$base/fields/good")
Assert ((Get-VersField "demo" "") -ceq "empty-key") "empty key fallback"
Assert ((Get-VersField "demo" "flag") -is [bool]) "false type"
Assert ($null -eq (Get-VersField "demo" "nil")) "null type"
Assert ((Get-VersField "demo" "list").Count -eq 3) "array shape"
Write-Host "PowerShell conformance: PASS ($($cases.Count) cases)"

$script:VersSources = @($base)
$transport = Get-VersFieldText "demo" "transport" | ConvertFrom-Json
for ($i = 0; $i -lt $transport.Count; $i++) {
    $script:VersSources = @("$base/transport/$i", $base)
    Assert ((Get-VersApp "demo").verCode -eq 2) ("app fallback: " + $transport[$i].name)
    Assert ((Get-VersAll).apps.demo.verCode -eq 2) ("all fallback: " + $transport[$i].name)
}

$script:VersSources = @($base)
$ids = Get-VersFieldText "demo" "ids" | ConvertFrom-Json
foreach ($id in $ids.valid) { Assert (Test-VersApp $id) ("valid id " + $id) }
foreach ($id in $ids.invalid) { Assert (-not (Test-VersApp $id)) ("invalid id " + $id) }

Set-VersSources -Values @()
Assert ($script:VersSources.Count -eq 0) "empty sources"
Assert ((Test-VersUpdate '{"schemaVer":1,"app":"demo","verCode":1}').Status -eq 'ERROR') "empty check"
$values = @("$base/bad/")
Set-VersSources -Values $values
$values[0] = 'modified'
Add-VersSources -Values @("$base/")
Add-VersSources -Values @()
Assert (($script:VersSources -join ' ') -eq "$base/bad $base") "ordered copied sources"
Assert ((Get-VersApp 'demo').verCode -eq 2) "append/fallback"
Set-VersSources -Values @()
$failed = $false
try { Get-VersApp 'demo' | Out-Null } catch { $failed = $_.Exception.Message -eq 'no data sources configured' }
Assert $failed 'clear sources'
