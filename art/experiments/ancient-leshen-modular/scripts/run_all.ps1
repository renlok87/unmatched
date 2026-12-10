param(
    [switch]$SkipBlender,
    [switch]$SkipAutomation,
    [switch]$SkipBench
)

$ErrorActionPreference = "Stop"
$ExpRoot = Split-Path -Parent $PSScriptRoot
$RepoRoot = (Resolve-Path (Join-Path $ExpRoot "..\..\..")).Path
$UProject = Join-Path $RepoRoot "unreal\Unmatched\Unmatched.uproject"
$BlenderExe = if ($env:BLENDER_EXE) { $env:BLENDER_EXE } else { "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" }
$UERoot = if ($env:UE_ROOT) { $env:UE_ROOT } else { "C:\Program Files\Epic Games\UE_5.9" }
$UEEditorExe = Join-Path $UERoot "Engine\Binaries\Win64\UnrealEditor.exe"
$UECmdExe = Join-Path $UERoot "Engine\Binaries\Win64\UnrealEditor-Cmd.exe"
$BenchFixture = Join-Path $RepoRoot "unreal\Unmatched\Config\Bench\S08BenchMarmoreal-AncientLeshen.json"
$WorkDir = Join-Path $ExpRoot "work"
$BenchOutDir = Join-Path $WorkDir "live_bench_verify"
$BenchFxDir = Join-Path $WorkDir "live_bench_fx_verify"
New-Item -ItemType Directory -Force -Path $WorkDir | Out-Null
New-Item -ItemType Directory -Force -Path $BenchOutDir | Out-Null
New-Item -ItemType Directory -Force -Path $BenchFxDir | Out-Null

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
    Write-Host "=== [1/6 Blender] Starting ==="
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $p = Start-Process -FilePath $BlenderExe `
        -ArgumentList @("--background", "--python-exit-code", "1", "--python", "`"$bScript`"") `
        -RedirectStandardOutput $bLog -RedirectStandardError $bErr `
        -Wait -PassThru -NoNewWindow
    $rc = $p.ExitCode
    $sw.Stop()
    Write-Host "=== [1/6 Blender] EXIT=$rc in $([math]::Round($sw.Elapsed.TotalSeconds, 2))s ==="
    if ($rc -ne 0) { throw "Blender build failed ($rc). See $bLog and $bErr" }
}

$ue2Log = Join-Path $WorkDir "ue2_studio.log"
$ue2Script = Join-Path $PSScriptRoot "02_ue5_import_and_render.py"
Invoke-Checked -FilePath $UEEditorExe -ArgumentList @(
    "`"$UProject`"", "-unattended", "-nopause", "-nosplash", "-NullRHI=0",
    "-ExecutePythonScript=`"$ue2Script`"", "-abslog=`"$ue2Log`""
) -Label "2/6 UE5 Import & 5 Studio Sheets"

$ue3Log = Join-Path $WorkDir "ue3_marmoreal.log"
$ue3Script = Join-Path $PSScriptRoot "03_ue5_marmoreal_board_capture.py"
Invoke-Checked -FilePath $UEEditorExe -ArgumentList @(
    "`"$UProject`"", "-unattended", "-nopause", "-nosplash", "-NullRHI=0",
    "-ExecutePythonScript=`"$ue3Script`"", "-abslog=`"$ue3Log`""
) -Label "3/6 UE5 Marmoreal 55-deg Capture (READ-ONLY)"

python (Join-Path $PSScriptRoot "sync_s08_heroes_v2.py")
if ($LASTEXITCODE -ne 0) { throw "sync_s08_heroes_v2.py failed" }

if (-not $SkipBench) {
    # F2 FIX: Clear prior trace logs and PNGs so 04_verify ALWAYS inspects the newest single session!
    Remove-Item -Force "$BenchOutDir\bench.trace.log","$BenchOutDir\bench-*.png" -ErrorAction SilentlyContinue
    Remove-Item -Force "$BenchFxDir\bench.trace.log","$BenchFxDir\bench-*.png" -ErrorAction SilentlyContinue

    $benchLog = Join-Path $BenchOutDir "client.log"
    $benchTrace = Join-Path $BenchOutDir "bench.trace.log"
    Invoke-Checked -FilePath $UEEditorExe -ArgumentList @(
        "`"$UProject`"", "/Game/S08/S08Arena?game=/Script/Unmatched.S08FlowGameMode",
        "-game", "-windowed", "-resx=1920", "-resy=1080", "-ForceRes", "-RenderOffScreen",
        "-nosplash", "-unattended", "-NoSound",
        "-ArtPreview", "-ArtPreviewDiorama", "-ArtPreviewHeroesV2",
        "-Bench", "-BenchFixture=`"$BenchFixture`"",
        "-BenchWarmup=3", "-BenchSettle=1", "-BenchMeasure=0.5",
        "-BenchOut=`"$BenchOutDir`"", "-BenchViews=K2x3.5",
        "-S08Trace=`"$benchTrace`"", "-BenchNoProfileGPU", "-BenchFps=60",
        "-S08RenderPreset=High", "-abslog=`"$benchLog`"",
        "-ExecCmds=DisableAllScreenMessages", "-S08ModularNextLevel",
        "-BenchClipPose=Idle@0;Walk@6;LungeAttack@8;DefenseBlock@10;HitReact@5;Victory@18;DeathSettle@30",
        "-BenchClipPoseFighter=AncientLeshen"
    ) -Label "4a/6 Live AS08FighterActor Marmoreal Bench (All 7 Combat Clips)"

    $fxLog = Join-Path $BenchFxDir "client.log"
    $fxTrace = Join-Path $BenchFxDir "bench.trace.log"
    Invoke-Checked -FilePath $UEEditorExe -ArgumentList @(
        "`"$UProject`"", "/Game/S08/S08Arena?game=/Script/Unmatched.S08FlowGameMode",
        "-game", "-windowed", "-resx=1920", "-resy=1080", "-ForceRes", "-RenderOffScreen",
        "-nosplash", "-unattended", "-NoSound",
        "-ArtPreview", "-ArtPreviewDiorama", "-ArtPreviewHeroesV2",
        "-Bench", "-BenchFixture=`"$BenchFixture`"",
        "-BenchWarmup=3", "-BenchSettle=1", "-BenchMeasure=0.5",
        "-BenchOut=`"$BenchFxDir`"", "-BenchViews=K2x3.5",
        "-S08Trace=`"$fxTrace`"", "-BenchNoProfileGPU", "-BenchFps=60",
        "-S08RenderPreset=High", "-abslog=`"$fxLog`"",
        "-ExecCmds=DisableAllScreenMessages", "-S08ModularNextLevel",
        "-BenchFocusFighter=f-1-hero", "-BenchDissolve=0.108"
    ) -Label "4b/6 Live AS08FighterActor AshDissolve Bench (-BenchDissolve=0.108)"
}

$ue4Log = Join-Path $WorkDir "ue4_live_verify.log"
$ue4Script = Join-Path $PSScriptRoot "04_verify_ancient_leshen_live_ue5.py"
Invoke-Checked -FilePath $UECmdExe -ArgumentList @(
    "`"$UProject`"", "-unattended", "-nopause", "-nosplash", "-nullrhi",
    "-ExecutePythonScript=`"$ue4Script`"", "-abslog=`"$ue4Log`""
) -Label "5/6 UE5 Zero-Fallback Live Asset, Graph CPD & Runtime Verify"

if (-not $SkipAutomation) {
    $autoLog = Join-Path $WorkDir "ue5_auto_tests.log"
    Invoke-Checked -FilePath $UECmdExe -ArgumentList @(
        "`"$UProject`"", "-unattended", "-nopause", "-nosplash", "-nullrhi",
        "-ExecCmds=`"Automation RunTests Unmatched.S08.Modular.Registry+Unmatched.S08.Modular.CombatLifecycle+Unmatched.S08.HeroesV2.Registry+Unmatched.S08.HeroesV2.Assets+Unmatched.S08.HeroesV2.Actor;Quit`"",
        "-TestExit=`"Automation Test Queue Empty`"",
        "-abslog=`"$autoLog`""
    ) -Label "6/6 UE5 Automation Tests (Modular + TabletopMetal Fallback)"
}

# Hygiene: prune timestamped UE backup logs, default PNGs, and Blender .blend1 backups in work/
Get-ChildItem -Path $WorkDir -Recurse -Filter "*-backup-*.log" -ErrorAction SilentlyContinue | Remove-Item -Force -ErrorAction SilentlyContinue
Get-ChildItem -Path $WorkDir -Filter "_ue_default_*.png" -ErrorAction SilentlyContinue | Remove-Item -Force -ErrorAction SilentlyContinue
Get-ChildItem -Path $WorkDir -Filter "*.blend1" -ErrorAction SilentlyContinue | Remove-Item -Force -ErrorAction SilentlyContinue

Write-Host "=== ALL ANCIENT LESHEN MODULAR PIPELINE STEPS PASSED ==="
