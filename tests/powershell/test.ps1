$ErrorActionPreference = "Stop"
$base = "http://127.0.0.1:8765"
. "$PSScriptRoot/../../res/powershell/vers.ps1" -Sources @("$base/bad", $base) -Timeout 2

function Assert([bool]$Condition, [string]$Message) {
    if (-not $Condition) { throw "ASSERT: $Message" }
}

Assert (Test-VersApp "demo.app_1") "valid app"
foreach ($bad in @("", ".", "..", "Demo", "demo/", "con", "com1", "name.")) {
    Assert (-not (Test-VersApp $bad)) "reject $bad"
}
$raw = Get-VersRawApp "demo"
$direct = ConvertFrom-Json -InputObject $raw
Write-Host ("Direct parse type: " + $direct.GetType().FullName)
Assert ($raw.Contains('"schemaVer":1')) "raw app"
$fetchedDebug = Get-VersAppInternal "demo"
Write-Host ("FETCHED_TYPE=" + $fetchedDebug.GetType().FullName + " RAW_TYPE=" + $fetchedDebug.Raw.GetType().FullName)
$parsedDebug = ConvertFrom-Json -InputObject ([string]$fetchedDebug.Raw)
Write-Host ("PARSED_TYPE=" + $parsedDebug.GetType().FullName + " PARSED_NAME=[" + $parsedDebug.name + "]")
Write-Host ("COMMAND_TYPE=" + (Get-Command Get-VersApp).CommandType + " COMMAND_SOURCE=" + (Get-Command Get-VersApp).Source)
Write-Host ("COMMAND_DEFINITION=" + ((Get-Command Get-VersApp).Definition -replace "\s+"," "))
$app = Get-VersApp "demo"
Write-Host ("APP_TYPE=" + $app.GetType().FullName + " PROPS=" + ($app.PSObject.Properties.Name -join ",") + " NAME=[" + $app.name + "]")
Assert ($app.name -eq "Demo App") "parsed app"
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
Assert ((Compare-VersName "1.999999999999999999" "1.1000000000000000000") -eq -1) "large version segments"
Write-Host "PowerShell client: PASS"
