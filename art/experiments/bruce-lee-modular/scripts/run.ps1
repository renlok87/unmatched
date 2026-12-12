# Example from this directory: .\run.ps1 -From 4 -Through 7
[CmdletBinding()]
param(
    [ValidateRange(0, 7)][int]$From = 0,
    [ValidateRange(0, 7)][int]$Through = 7,
    [ValidateSet('rebuild', 'materials', 'recapture')][string]$Mode = 'rebuild',
    [string]$Unreal = "$env:ProgramFiles\Epic Games\UE_5.9\Engine\Binaries\Win64",
    [string]$Blender = "$env:ProgramFiles\Blender Foundation\Blender 5.2\blender.exe"
)
$ErrorActionPreference = 'Stop'
if ($From -gt $Through) { throw 'The starting stage must precede the final stage' }
$root = Split-Path -Parent $PSScriptRoot
$repo = (Resolve-Path -LiteralPath "$root\..\..\..").Path
$game = Join-Path $repo 'unreal\Unmatched\Unmatched.uproject'
$work = Join-Path $root 'work'
$scratch = Join-Path $root 'scratch'
$null = New-Item -ItemType Directory -Force -Path $work, $scratch

function Test-BruceInputs {
    # Stop before the isolated export if a later stage lacks one of its local inputs.
    $inputs = @()
    if ($From -le 3 -and $Through -ge 1) {
        $inputs += $Blender, "$repo\tools\art\modular-swarm\core\env_bootstrap.py", "$repo\tools\art\modular-swarm\core\gpu_lock.py"
    }
    if ($From -le 2 -and $Through -ge 2) {
        $downloads = if ($env:BRUCE_FAB_DIR) { $env:BRUCE_FAB_DIR } else { Join-Path $HOME 'Downloads' }
        $body = Get-Content -LiteralPath "$root\contract\character_breakdown.json" -Raw -Encoding UTF8 | ConvertFrom-Json
        foreach ($file in $body.animation_library.archives) { $inputs += Join-Path $downloads $file }
    }
    if ($From -le 3 -and $Through -ge 3) {
        $look = Get-Content -LiteralPath "$root\contract\lookdev_bible.json" -Raw -Encoding UTF8 | ConvertFrom-Json
        $library = Join-Path $repo $look.cc0_root
        foreach ($entry in $look.surfaces.PSObject.Properties) {
            $name = $entry.Value[0]
            $channels = @('Color', 'NormalDX', 'Roughness')
            if ($entry.Name -ne 'twill') { $channels += 'Displacement' }
            foreach ($ch in $channels) { $inputs += "$library\$name\$($name)_2K-JPG_$ch.jpg" }
        }
    }
    $missing = @($inputs | Where-Object { -not (Test-Path -LiteralPath $_ -PathType Leaf) })
    if ($missing.Count) { throw ('Missing Bruce Lee build inputs. ' + ($missing -join ', ')) }
}
Test-BruceInputs

function Wait-BruceProcessSlot([bool]$ForBlender) {
    do {
        if ($ForBlender) {
            $active = @(Get-CimInstance Win32_Process -Filter "Name='blender.exe'" |
                Where-Object { $_.CommandLine -match '--background| -b ' })
            $busy = $active.Count -ge 2
        } else {
            $busy = @(Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'").Count -ge 3
        }
        if ($busy) { Start-Sleep -Seconds 5 }
    } while ($busy)
}

function Invoke-BruceStage([int]$Index) {
    $id = '{0:00}' -f $Index
    $file = @(Get-ChildItem -LiteralPath $PSScriptRoot -Filter "$($id)_*.py" -File)
    if ($file.Count -ne 1) { throw "Missing or ambiguous step $id" }
    $scriptFile = $file[0].FullName
    $quoted = '"' + $scriptFile + '"'
    if ($Index -in @(0, 6)) {
        & python $scriptFile
        if ($LASTEXITCODE -ne 0) { throw "Preparation failed for $id" }
        if ($Index -eq 6) { return }
    }
    $forBlender = $Index -in @(1, 2, 3)
    Wait-BruceProcessSlot $forBlender
    if ($forBlender) {
        $exe = $Blender
        $arguments = @('--background', '--factory-startup', '--python-exit-code', '1', '--python', $quoted)
    } else {
        $exe = Join-Path $Unreal $(if ($Index -in @(0, 7)) { 'UnrealEditor-Cmd.exe' } else { 'UnrealEditor.exe' })
        $project = if ($Index -eq 0) { "$env:TEMP\TempBruceLeeMH\TempBruceLeeMH.uproject" } else { $game }
        $arguments = @(
            ('"' + $project + '"'), '-unattended', '-nop4', '-nosplash', '-NoSound', '-NoLiveCoding',
            '-NoAssetRegistryCacheWrite', '-NoAutoSave', '-stdout', '-FullStdOutLogOutput',
            ('-abslog="' + "$work\$id.log" + '"'), '-NoRestoreOpenAssets', '-NoLoadingScreen',
            '-NoXGE', '-NoXGEShaderCompile', '-DisablePlugins=ModelContextProtocol,AIAssistant',
            '-RenderOffScreen', ('-ExecutePythonScript=' + $quoted)
        )
        if ($Index -eq 7) {
            $arguments += '-NullRHI'
        } else {
            $arguments += @('-ForceRes', '-ResX=2048', '-ResY=1920', '"-ExecCmds=t.MaxFPS 30,r.ScreenPercentage 100"')
        }
    }
    $begin = [DateTime]::UtcNow
    $job = Start-Process -FilePath $exe -ArgumentList $arguments -WorkingDirectory $repo -PassThru -WindowStyle Hidden -RedirectStandardOutput "$work\$id.out" -RedirectStandardError "$work\$id.err"
    Write-Output "BruceLee $id PID $($job.Id)"
    $job.WaitForExit()
    if ($job.ExitCode -ne 0) { throw "Step $id exited with $($job.ExitCode). See $work\$id.out" }
    $reports = @(
        "$root\contract\metahuman_export\metahuman_export_report.json",
        "$root\contract\mannequin_canonical.blend", "$work\bruce_body_animated.blend",
        "$work\blend_qa_audit.json", "$work\ue5_import_audit.json",
        "$work\marmoreal_board_audit.json", $null, "$work\ue5_qa_audit.json"
    )
    $result = Get-Item -LiteralPath $reports[$Index]
    if ($result.LastWriteTimeUtc -lt $begin -or $result.Length -eq 0) { throw "No new output at $($result.FullName)" }
    if ($Index -in @(3, 4, 5, 7)) {
        $report = Get-Content -LiteralPath $result.FullName -Encoding UTF8 -Raw | ConvertFrom-Json
        $ok = if ($Index -in @(3, 7)) { $report.status -eq 'PASS' -and $report.p0 -eq 0 } else { $report.status -eq 'OK' }
        if (-not $ok) { throw "Step $id failed. See $($result.FullName)" }
    }
    if ($Index -eq 3) {
        & python "$repo\tools\art\acceptance\metahuman_budget.py" $root
        if ($LASTEXITCODE -ne 0) { throw 'One or more outfits exceeded the MetaHuman budget' }
    }
}

$previousSdk = $env:UE_SKIP_UBT_SDK_SETUP
$previousMode = $env:BRUCE_UE_MODE
try {
    # This installed editor needs no compilation. Do not compete with an active UBT for SDK validation.
    $env:UE_SKIP_UBT_SDK_SETUP = '1'
    $env:BRUCE_UE_MODE = $Mode
    foreach ($index in $From..$Through) { Invoke-BruceStage $index }
    if ($Through -eq 7) {
        & python "$PSScriptRoot\inspect_plates.py"
        if ($LASTEXITCODE -ne 0) { throw 'Failed to prepare inspection crops' }
    }
} finally {
    $env:UE_SKIP_UBT_SDK_SETUP = $previousSdk
    $env:BRUCE_UE_MODE = $previousMode
}
