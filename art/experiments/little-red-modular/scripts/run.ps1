[CmdletBinding(DefaultParameterSetName="Build")]
param(
    [Parameter(Mandatory=$true, ParameterSetName="Build")][ValidateRange(0,8)][int]$Step,
    [Parameter(Mandatory=$true, ParameterSetName="Preview")][switch]$Motion
)
$JobIndex = if ($PSCmdlet.ParameterSetName -eq "Preview") {
    if (!$Motion) { throw "Expected -Motion" }
    9
} else {
    $Step
}
$ErrorActionPreference = 'Continue'
$Base = Split-Path -Parent $PSScriptRoot
$Repo = (Resolve-Path "$Base\..\..\..").Path
$Project = "$Repo\unreal\Unmatched\Unmatched.uproject"
$UE = 'C:\Program Files\Epic Games\UE_5.9\Engine\Binaries\Win64'
$Blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
$Script = if ($Motion) {
    (Resolve-Path -LiteralPath "$PSScriptRoot\red_motion.py").Path
} else {
    (Get-ChildItem -Path "$PSScriptRoot\0$($JobIndex)_*.py").FullName
}
if (!$Script -or $Script.Count -ne 1) { throw "No unique script for step $JobIndex" }
foreach ($dir in 'work','scratch','renders','textures','export\fbx','contract\metahuman_export') {
    New-Item -ItemType Directory -Force -Path "$Base\$dir" | Out-Null
}
$Log = "$Base\work\step$JobIndex"
if ($JobIndex -in 0,4,5,7,8,9) {
    $Protected = Get-Content -LiteralPath "$Base\work\protected_before.json" -Raw | ConvertFrom-Json
    foreach ($entry in $Protected.PSObject.Properties) {
        $current = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $Repo $entry.Name)).Hash
        if ($current -ne $entry.Value) { throw "Review changed protected input before running step $($JobIndex) - $($entry.Name)" }
    }
}
# Replace atomically. Indexers sometimes hold mappings for a few milliseconds.
function Set-PendingAudit([string]$Path) {
    $temporary = "$Path.$PID.tmp"
    try {
        [IO.File]::WriteAllText($temporary, $Pending + [char]10, [Text.Encoding]::ASCII)
        for ($attempt = 0; ; $attempt++) {
            try {
                if ([IO.File]::Exists($Path)) { [IO.File]::Replace($temporary, $Path, [System.Management.Automation.Language.NullString]::Value) }
                else { [IO.File]::Move($temporary, $Path) }
                break
            } catch {
                if ($attempt -ge 20) { throw }
                Start-Sleep -Milliseconds 125
            }
        }
    } finally {
        if ([IO.File]::Exists($temporary)) { [IO.File]::Delete($temporary) }
    }
}
# Never display yesterday's green status while a new build is running or failed.
$Pending = '{"status":"PENDING","p0_failures":["Unverified build"]}'
if ($JobIndex -le 3) {
    Set-PendingAudit "$Base/work/interframe_qa.json"
    Set-PendingAudit "$Base\work\blend_qa_audit.json"
}
if ($JobIndex -le 4 -and $env:LITTLERED_CAPTURE_ONLY -ne '1') {
    Set-PendingAudit "$Base\work\ue5_import_audit.json"
}
if ($JobIndex -le 5) {
    Set-PendingAudit "$Base\work\marmoreal_board_audit.json"
}
if ($Motion) {
    Set-PendingAudit "$Base\export\little_red_motion.json"
} else {
    Set-PendingAudit "$Base\work\ue5_qa_audit.json"
}
if ($JobIndex -eq 6) {
    python -X utf8 $Script
    if ($LASTEXITCODE -ne 0) { throw "Registry error" }
    return
}
if ($JobIndex -eq 8) {
    Set-PendingAudit "$Base/work/performance_import.json"
}
if ($JobIndex -eq 8 -or ($JobIndex -eq 4 -and $env:LITTLERED_CAPTURE_ONLY -ne '1')) {
    python -B -X utf8 "$PSScriptRoot/red_audio.py"
    if ($LASTEXITCODE -ne 0) { throw 'Foley mastering failed' }
    python -B -X utf8 -c "import sys; sys.path.insert(0,sys.argv[1]); import red_audio_check; red_audio_check.masters()" $PSScriptRoot
    if ($LASTEXITCODE -ne 0) { throw 'Sound or voice preflight failed' }
}
if ($Motion) {
    python -B -X utf8 "$PSScriptRoot/red_mix.py" mix
    if ($LASTEXITCODE -ne 0) { throw 'Foley mix failed' }
}
if ($JobIndex -eq 7) {
    python -X utf8 "$PSScriptRoot/red_panels.py" crops
    if ($LASTEXITCODE -ne 0) { throw "Invalid live sheets" }
}
if ($JobIndex -in 1,2,3) {
    while (@(Get-CimInstance Win32_Process -Filter "Name='blender.exe'" | Where-Object { $_.CommandLine -match '(--background|\s-b\s)' }).Count -ge 2) { Start-Sleep -Seconds 4 }
    $Exe = $Blender
    $Arguments = "--background --factory-startup --python-exit-code 1 --python ""$Script"""
} else {
    while (@(Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'").Count -ge 3) { Start-Sleep -Seconds 4 }
    if ($JobIndex -eq 0) {
        $Target = Join-Path $env:TEMP 'TempLittleRedMH'
        $Project = "$Target\TempLittleRedMH.uproject"
        if ((Test-Path -LiteralPath $Target) -and !(Test-Path -LiteralPath "$Target\LittleRed.pipeline")) {throw "Unowned temp directory"}
        if (!(Test-Path -LiteralPath $Target)) {
            New-Item -ItemType Directory -Path "$Target\Content" -Force | Out-Null
            New-Item -ItemType File -Path "$Target\LittleRed.pipeline" | Out-Null
        }
        '{"FileVersion":3,"EngineAssociation":"5.9","Plugins":[{"Name":"PythonScriptPlugin","Enabled":true},{"Name":"EditorScriptingUtilities","Enabled":true},{"Name":"MetaHumanCharacter","Enabled":true}]}' | Set-Content -Encoding Ascii -LiteralPath $Project
    }
    $Arguments = """$Project"" -unattended -nop4 -nosplash -nosound -NoAutoSave -NoLiveCoding -NoRestoreOpenAssets -DisablePlugins=ModelContextProtocol -NoAssetRegistryCacheWrite -stdout -FullStdOutLogOutput -abslog=""$Log.ue.log"""
    if ($JobIndex -in 7,8) {
        $Exe = "$UE\UnrealEditor-Cmd.exe"
        $Arguments += " -ExecutePythonScript=""$Script"" -NullRHI"
    } else {
        $Exe = if ($JobIndex -eq 0) { "$UE\UnrealEditor-Cmd.exe" } else { "$UE\UnrealEditor.exe" }
        $Arguments += " -RenderOffscreen -ExecutePythonScript=""$Script"" -NoLoadingScreen -ExecCmds=""t.MaxFPS 30,r.ScreenPercentage 100"""
    }
}
$p = Start-Process -PassThru -FilePath $Exe -ArgumentList $Arguments -WindowStyle Hidden -WorkingDirectory $Repo -RedirectStandardOutput "$Log.out" -RedirectStandardError "$Log.err"
$p.Id | Set-Content -Encoding Ascii -LiteralPath "$Log.pid"
Write-Output "LittleRed step $JobIndex pid=$($p.Id)"
$p.WaitForExit()
Get-Content -LiteralPath "$Log.out" -Tail 10
Get-Content -LiteralPath "$Log.err" -Tail 6
if ($JobIndex -in 0,4,5,7,8,9) {
    foreach ($entry in $Protected.PSObject.Properties) {
        if ((Get-FileHash -LiteralPath (Join-Path $Repo $entry.Name)).Hash -ne $entry.Value) {throw "Protected input changed $($entry.Name)"}
    }
}
if ($p.ExitCode -ne 0) { throw "Step $JobIndex exit $($p.ExitCode)" }
if ($JobIndex -in 0,4,5,7,8,9 -and (Select-String -LiteralPath "$Log.out" -Pattern 'LogPython: Error:|Traceback \(most recent call last\)' -Quiet)) { throw "UE Python error in $Log.out" }
if ($Motion) {
    $meta = Get-Content -LiteralPath "$Base\export\little_red_motion.json" -Raw | ConvertFrom-Json
    $video = Get-FileHash -Algorithm SHA256 -LiteralPath "$Base\export\little_red_motion.mp4"
    if ($meta.status -ne 'OK' -or !$meta.level_unchanged -or $meta.mp4_sha256 -ne $video.Hash) {
        throw 'Could not verify the motion proof'
    }
    python -B -X utf8 "$PSScriptRoot/red_mix.py" verify
    if ($LASTEXITCODE -ne 0) { throw "Decoded video or Foley sync failed" }
    Write-Output "Verified $($meta.frames) frames at $($meta.fps) fps"
    return
}
$Outputs = @{
    3 = @('blend_qa_audit.json', 'PASS')
    4 = @('ue5_import_audit.json', 'OK')
    5 = @('marmoreal_board_audit.json', 'OK')
    7 = @('ue5_qa_audit.json', 'PASS')
    8 = @('performance_import.json', 'PASS')
}
if ($JobIndex -eq 3 -and $env:LITTLERED_FITTING -eq '1') {
    if (!(Test-Path -LiteralPath "$Base\work\little_red_dressed_master.blend")) { throw 'Missing fitting master' }
    Write-Output 'Fitting only. Full QA pending.'
    return
}
if ($JobIndex -eq 3) {
    while (@(Get-CimInstance Win32_Process -Filter "Name='blender.exe'" | Where-Object { $_.CommandLine -match '(--background|\s-b\s)' }).Count -ge 2) { Start-Sleep -Seconds 4 }
    python -B -X utf8 "$Repo/tools/art/acceptance/metahuman_budget.py" $Base
    if ($LASTEXITCODE -ne 0) { throw 'Failed active MetaHuman LOD0 profile' }
    $arg = "--background --factory-startup --python-exit-code 1 --python ""$PSScriptRoot/red_sweep.py"""
    $sweep = Start-Process -FilePath $Blender -ArgumentList $arg -WorkingDirectory $Repo -PassThru -WindowStyle Hidden -RedirectStandardOutput "$Log.sweep.out" -RedirectStandardError "$Log.sweep.err"
    $sweep.WaitForExit()
    if ($sweep.ExitCode -ne 0 -or (Get-Content "$Base/work/interframe_qa.json" -Raw | ConvertFrom-Json).status -ne 'PASS') { throw "Subframe scan failed. See $Log.sweep.out" }
}
if ($Outputs.ContainsKey($JobIndex)) {
    $report, $expected = $Outputs[$JobIndex]
    $audit = Get-Content -LiteralPath "$Base\work\$report" -Raw | ConvertFrom-Json
    if ($audit.status -ne $expected) { throw "Incomplete step $JobIndex. See $report" }
}
