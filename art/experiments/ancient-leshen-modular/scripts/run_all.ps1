param(
    [switch]$SkipBlender,
    [switch]$SkipAutomation
)

$ErrorActionPreference = "Stop"
$ExpRoot = Split-Path -Parent $PSScriptRoot
$RepoRoot = (Resolve-Path (Join-Path $ExpRoot "..\..\..")).Path
$UProject = Join-Path $RepoRoot "unreal\Unmatched\Unmatched.uproject"
$BlenderExe = "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"
$UEEditorExe = "C:\Program Files\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe"
$UECmdExe = "C:\Program Files\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor-Cmd.exe"
$WorkDir = Join-Path $ExpRoot "work"
New-Item -ItemType Directory -Force -Path $WorkDir | Out-Null

function Invoke-Checked {
    param([string]$FilePath, [string[]]$ArgumentList, [string]$Label)
    Write-Host "=== [$Label] Starting ==="
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $p = Start-Process -FilePath $FilePath -ArgumentList $ArgumentList -Wait -PassThru -NoNewWindow
    $sw.Stop()
    Write-Host "=== [$Label] EXIT=$($p.ExitCode) in $([math]::Round($sw.Elapsed.TotalSeconds, 2))s ==="
    if ($p.ExitCode -ne 0) {
        throw "$Label failed with exit code $($p.ExitCode)"
    }
}

if (-not $SkipBlender) {
    $bLog = Join-Path $WorkDir "blender_run_all.log"
    $bErr = Join-Path $WorkDir "blender_run_all.err.log"
    $bScript = Join-Path $PSScriptRoot "01_build_ancient_leshen_blender.py"
    Write-Host "=== [1/5 Blender] Starting ==="
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $p = Start-Process -FilePath $BlenderExe `
        -ArgumentList @("--background", "--python-exit-code", "1", "--python", "`"$bScript`"") `
        -RedirectStandardOutput $bLog -RedirectStandardError $bErr `
        -Wait -PassThru -NoNewWindow
    $rc = $p.ExitCode
    $sw.Stop()
    Write-Host "=== [1/5 Blender] EXIT=$rc in $([math]::Round($sw.Elapsed.TotalSeconds, 2))s ==="
    if ($rc -ne 0) { throw "Blender build failed ($rc). See $bLog and $bErr" }
}

$ue2Log = Join-Path $WorkDir "ue2_studio.log"
$ue2Script = Join-Path $PSScriptRoot "02_ue5_import_and_render.py"
Invoke-Checked -FilePath $UEEditorExe -ArgumentList @(
    "`"$UProject`"", "-unattended", "-nopause", "-nosplash", "-NullRHI=0",
    "-ExecutePythonScript=`"$ue2Script`"", "-abslog=`"$ue2Log`""
) -Label "2/5 UE5 Import & 5 Studio Sheets"

$ue3Log = Join-Path $WorkDir "ue3_marmoreal.log"
$ue3Script = Join-Path $PSScriptRoot "03_ue5_marmoreal_board_capture.py"
Invoke-Checked -FilePath $UEEditorExe -ArgumentList @(
    "`"$UProject`"", "-unattended", "-nopause", "-nosplash", "-NullRHI=0",
    "-ExecutePythonScript=`"$ue3Script`"", "-abslog=`"$ue3Log`""
) -Label "3/5 UE5 Marmoreal 55-deg Capture (READ-ONLY)"

python (Join-Path $PSScriptRoot "sync_s08_heroes_v2.py")
if ($LASTEXITCODE -ne 0) { throw "sync_s08_heroes_v2.py failed" }

$ue4Log = Join-Path $WorkDir "ue4_live_verify.log"
$ue4Script = Join-Path $PSScriptRoot "04_verify_ancient_leshen_live_ue5.py"
Invoke-Checked -FilePath $UECmdExe -ArgumentList @(
    "`"$UProject`"", "-unattended", "-nopause", "-nosplash", "-nullrhi",
    "-ExecutePythonScript=`"$ue4Script`"", "-abslog=`"$ue4Log`""
) -Label "4/5 UE5 Live Asset Verify"

if (-not $SkipAutomation) {
    $autoLog = Join-Path $WorkDir "ue5_auto_tests.log"
    Invoke-Checked -FilePath $UECmdExe -ArgumentList @(
        "`"$UProject`"", "-unattended", "-nopause", "-nosplash", "-nullrhi",
        "-ExecCmds=`"Automation RunTests Unmatched.S08.Modular.Registry+Unmatched.S08.Modular.CombatLifecycle;Quit`"",
        "-TestExit=`"Automation Test Queue Empty`"",
        "-abslog=`"$autoLog`""
    ) -Label "5/5 UE5 Automation Tests"
}
Write-Host "=== ALL ANCIENT LESHEN MODULAR PIPELINE STEPS PASSED ==="
