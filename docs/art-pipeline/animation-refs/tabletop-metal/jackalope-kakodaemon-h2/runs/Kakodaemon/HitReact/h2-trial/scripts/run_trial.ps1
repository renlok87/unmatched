param([ValidateSet('import','readback')][string]$Phase='import')
$ErrorActionPreference='Stop'
$root=$PSScriptRoot.Replace('\','/')
if((Split-Path $root -Leaf) -ne 'ue' -or (Split-Path (Split-Path $root -Parent) -Leaf) -ne 'kakodaemon-hitreact-flow-cue'){
    throw "Unexpected isolated root $root"
}
$editor='C:/Program Files/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$project="$root/CreatureMotionPreview.uproject"
if(Get-CimInstance Win32_Process -Filter "Name LIKE 'UnrealEditor%'" | Where-Object {$_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project)}){
    throw 'Trial process already running'
}
$phaseLog="$root/unreal-$Phase.log"
$receipt="$root/unreal-$Phase.json"
if(Test-Path -LiteralPath $receipt){throw "Receipt already exists $receipt"}
$env:TEMP=$env:TMP="$root/tmp"
$env:UE_SKIP_UBT_SDK_SETUP='1'
$env:UE_LocalDataCachePath="$root/ddc"
Set-Item Env:UE-LocalDataCachePath "$root/ddc"
$env:KAKODAEMON_HITREACT_PHASE=$Phase
& $editor $project '-run=pythonscript' "-script=$root/kakodaemon_hitreact_ue.py" '-DDC=(InstalledEnginePak,Local)' -NoSharedDDC -NullRHI -NoSplash -NoSound -Unattended -NoLiveCoding -NoCompile -NoAnalytics '-DisablePlugins=AllToolsets,ModelContextProtocol,AIAssistant,AnimationAssistantToolset' "-abslog=$phaseLog" *> "$root/unreal-$Phase-console.txt"
$childExit=$LASTEXITCODE
if($childExit -ne 0 -or !(Test-Path -LiteralPath $receipt)){
    Get-Content -LiteralPath $phaseLog -Tail 22
    throw "Unreal exited $childExit or did not write phase $Phase receipt"
}
$result=Get-Content -Raw -LiteralPath $receipt | ConvertFrom-Json
if($result.status -ne 'pass'){throw "Unreal validation failed for $Phase"}
$result | Select-Object phase,processId,status,rawSamples,durationSeconds,samplesChecked,packageSHA256
