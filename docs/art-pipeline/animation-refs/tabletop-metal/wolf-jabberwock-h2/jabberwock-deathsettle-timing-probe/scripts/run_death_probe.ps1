param([ValidateSet('import','readback')][string]$Phase)
$ErrorActionPreference='Stop'
$root=$PSScriptRoot.Replace('\','/')
if((Split-Path $root -Leaf) -ne 'ue' -or (Split-Path (Split-Path $root -Parent) -Leaf) -ne 'jabberwock-deathset-h2-canonical'){throw "Unexpected root $root"}
$inUse=Get-CimInstance Win32_Process -Filter "Name = 'UnrealEditor-Cmd.exe'" | Where-Object { $_.CommandLine -match '-run=pythonscript' }
if($inUse){ $inUse | Format-List ProcessId,CommandLine; throw 'Another motion commandlet is active'}
$editor='C:/Program Files/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$project="$root/CreatureMotionPreview.uproject"
$log="$root/jabberwock-death-$Phase.log"
$receipt="$root/jabberwock-death-$Phase.json"
if(Test-Path $receipt) {throw "Existing $Phase receipt"}
$env:TEMP=$env:TMP="$root/tmp"
Set-Item Env:UE-LocalDataCachePath "$root/ddc"
$env:UE_LocalDataCachePath="$root/ddc"
$env:CREATURE_JABBERWOCK_DEATH_PASS=$Phase
& $editor $project '-run=pythonscript' "-script=$root/jabberwock_death_probe_ue.py" '-DDC=(InstalledEnginePak,Local)' -NoSharedDDC -NullRHI -NoSplash -NoSound -Unattended -NoLiveCoding -NoCompile -NoAnalytics '-DisablePlugins=AllToolsets,ModelContextProtocol,AIAssistant,AnimationAssistantToolset' "-abslog=$log" *> "$root/jabberwock-death-$Phase-console.log"
$childExit=$LASTEXITCODE
if($childExit -ne 0 -or !(Test-Path $receipt)) {
 Get-Content -LiteralPath $log -Tail 28
 throw "UE exit $childExit or missing receipt ($Phase)"
}
$r=Get-Content -LiteralPath $receipt -Raw | ConvertFrom-Json
if($r.status -ne 'pass'){throw 'UE receipt did not pass'}
$r | Select-Object phase,processId,status,intervals,readbackPoseSamples,clip,packageSHA256