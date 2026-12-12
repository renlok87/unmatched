param([Parameter(Mandatory=$true)][ValidateRange(0,12)][int]$Step)
$ErrorActionPreference = 'Continue'
$Base = Split-Path -Parent $PSScriptRoot
$Repo = (Resolve-Path "$Base\..\..\..").Path
$Project = "$Repo\unreal\Unmatched\Unmatched.uproject"
$UE = 'C:\Program Files\Epic Games\UE_5.9\Engine\Binaries\Win64'
$Blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
$Prefix = '{0:D2}' -f $Step
$Script = if ($Step -eq 12) { "$PSScriptRoot\verify_voice.py" } else {
    (Get-ChildItem -Path "$PSScriptRoot\${Prefix}_*.py").FullName
}
if (!$Script -or $Script.Count -ne 1) { throw "No unique script for step $Step" }
foreach ($dir in 'work','scratch','renders','textures','export\fbx','contract\metahuman_export') {
    New-Item -ItemType Directory -Force -Path "$Base\$dir" | Out-Null
}
$Log = "$Base\work\step$Step"
if ($Step -eq 0) {
    python -B "$PSScriptRoot\protected_inputs.py"
    if ($LASTEXITCODE -ne 0) { throw 'Review changed protected inputs before running step 0.' }
}
# Never display yesterday's green status while a new build is running or failed.
$Pending = '{"status":"PENDING","p0_failures":["Unverified build"]}'
if ($Step -le 3) {
    $Pending | Set-Content -LiteralPath "$Base\work\blend_qa_audit.json" -Encoding Ascii
}
if ($Step -le 4 -and $env:THEGENIE_CAPTURE_ONLY -ne '1') {
    $Pending | Set-Content -LiteralPath "$Base\work\ue5_import_audit.json" -Encoding Ascii
}
if ($Step -le 5) {
    $Pending | Set-Content -LiteralPath "$Base\work\marmoreal_board_audit.json" -Encoding Ascii
}
if ($Step -le 5 -or $Step -eq 7) {
    $Pending | Set-Content -LiteralPath "$Base\work\ue5_qa_audit.json" -Encoding Ascii
}
if ($Step -in 8,9,10) {
    $Pending | Set-Content -LiteralPath "$Base\work\board_unreal.json" -Encoding Ascii
}
if ($Step -eq 8) {
    $Pending | Set-Content -LiteralPath "$Base\work\board_build.json" -Encoding Ascii
    python -B "$PSScriptRoot\prepare_board_opt.py"
    if ($LASTEXITCODE -ne 0) { throw 'Meshoptimizer build failed.' }
}
if ($Step -eq 11) {
    $target = if ($env:THEGENIE_ARENA -eq '1') { 'board_marmoreal' } else { 'board_studio' }
    $Pending | Set-Content -LiteralPath "$Base\work\$target.json" -Encoding Ascii
}
if ($Step -eq 6) { python -X utf8 $Script; exit $LASTEXITCODE }
if ($Step -in 1,2,3,8) {
    $Exe = $Blender
    $Arguments = "--background --factory-startup --python-exit-code 1 --python ""$Script"""
} else {
    if ($Step -eq 0) {
        $Target = Join-Path $env:TEMP 'TempTheGenieMH'
        $Project = "$Target\TempTheGenieMH.uproject"
        if ((Test-Path -LiteralPath $Target) -and !(Test-Path -LiteralPath "$Target\TheGenie.pipeline")) {throw "Unowned temp directory"}
        if (!(Test-Path -LiteralPath $Target)) {
            New-Item -ItemType Directory -Path "$Target\Content" -Force | Out-Null
            New-Item -ItemType File -Path "$Target\TheGenie.pipeline" | Out-Null
        }
        '{"FileVersion":3,"EngineAssociation":"5.9","Plugins":[{"Name":"PythonScriptPlugin","Enabled":true},{"Name":"EditorScriptingUtilities","Enabled":true},{"Name":"MetaHumanCharacter","Enabled":true}]}' | Set-Content -Encoding Ascii -LiteralPath $Project
    }
    $Arguments = """$Project"" -unattended -DisablePlugins=AIAssistant,ModelContextProtocol -nop4 -nosplash -nosound -NoAutoSave -NoLiveCoding -NoRestoreOpenAssets -stdout -FullStdOutLogOutput -abslog=""$Log.ue.log"""
    # Use the installed editor in parallel with other asset jobs. The shared SDK
    # validation lock is only needed for the initial isolated project.
    if ($Step -ne 0) { $Arguments += " -Multiprocess" }
    if ($Step -in 7,9,10,12) {
        $Exe = "$UE\UnrealEditor-Cmd.exe"
        $Arguments += " -ExecutePythonScript=""$Script"" -NullRHI"
    } else {
        $Exe = if ($Step -eq 0) { "$UE\UnrealEditor-Cmd.exe" } else { "$UE\UnrealEditor.exe" }
        $Arguments += " -RenderOffscreen -ExecutePythonScript=""$Script"" -NoLoadingScreen -ExecCmds=""t.MaxFPS 30,r.ScreenPercentage 100"""
    }
}
$p = Start-Process -PassThru -FilePath $Exe -ArgumentList $Arguments -WindowStyle Hidden -WorkingDirectory $Repo -RedirectStandardOutput "$Log.out" -RedirectStandardError "$Log.err"
Write-Output "TheGenie step $Step pid=$($p.Id)"
$p.WaitForExit()
Get-Content -LiteralPath "$Log.out" -Tail 10
Get-Content -LiteralPath "$Log.err" -Tail 6
if ($p.ExitCode -ne 0) { throw "Step $Step exit $($p.ExitCode)" }
if ($Step -in 0,4,5,7,9,10,11,12 -and (Select-String -LiteralPath "$Log.out" -Pattern 'LogPython: Error:|Traceback \(most recent call last\)' -Quiet)) { throw "UE Python error in $Log.out" }
if ($Step -in 4,5,7,9,10,11 -and (Select-String -LiteralPath "$Log.out" -Pattern 'LogShaderCompilers: Error:|Failed to compile Material.+TheGenie|TheGenie.+Default Material will be used|LoadErrors:.+TheGenieModular' -Quiet)) {
    throw "Material or package error in $Log.out"
}
$Outputs = @{
    3 = @('blend_qa_audit.json', 'PASS')
    4 = @('ue5_import_audit.json', 'OK')
    5 = @('marmoreal_board_audit.json', 'OK')
    7 = @('ue5_qa_audit.json', 'PASS')
}
$Outputs[8] = @('board_build.json', 'PASS')
$Outputs[10] = @('board_unreal.json', 'PASS')
if ($Step -eq 11) { $Outputs[11] = @("$target.json", 'OK') }
$Outputs[12] = @('voice_readback.json','PASS')
if ($Outputs.ContainsKey($Step)) {
    $report, $expected = $Outputs[$Step]
    $audit = Get-Content -LiteralPath "$Base\work\$report" -Raw | ConvertFrom-Json
    if ($audit.status -ne $expected) { throw "Incomplete step $Step. See $report" }
}
