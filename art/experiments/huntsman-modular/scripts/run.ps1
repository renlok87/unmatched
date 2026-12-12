# Run one Huntsman stage in a dedicated background process. Windows PowerShell 5.1+.
param([ValidateSet('00','01','02','03','04','05','06','07','08','09','motion','master','clearance','scratch')][string]$Stage,
      [string]$Probe = 'probe', [string]$Engine = 'C:\Program Files\Epic Games\UE_5.9',
      [string]$Blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe')
$ErrorActionPreference = 'Continue'
$env:PYTHONUTF8 = '1'
$hero = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$repo = (Resolve-Path -LiteralPath (Join-Path $hero '..\..\..')).Path
$work = Join-Path $hero 'work'
$dirs = @('work','scratch')
if ($Stage -notin '08','09' -and !($Stage -eq 'motion' -and $env:H17_BOARD_REEL -eq '1')) {
    $dirs += @('renders','renders\showcase','textures','export\fbx')
}
foreach ($subdir in $dirs) {
    [void][IO.Directory]::CreateDirectory((Join-Path $hero $subdir))
}
$entry = (Get-ChildItem -LiteralPath $PSScriptRoot -Filter "$($Stage)_*.py").FullName
$tag = "step$Stage"
if ($Stage -eq 'master') {
    $entry = "$PSScriptRoot\wardrobe.py"
}
if ($Stage -eq 'clearance') {
    $entry = "$PSScriptRoot\prop_clearance.py"
}
if ($Stage -eq 'motion') {
    $entry = "$PSScriptRoot\motion_preview.py"
}
if ($Stage -eq 'scratch') {
    if ($Probe -notmatch '^[a-z0-9_]+$') { throw 'Invalid probe' }
    $entry = "$hero\scratch\$Probe.py"
    $tag = $Probe
}
if (!$entry -or !(Test-Path -LiteralPath $entry)) { throw 'Stage script missing' }
if ($Stage -eq '06') {
    & python $entry
    exit $LASTEXITCODE
}
if ($Stage -in '01','02','03','08','master','clearance','scratch') {
    $env:OPENBLAS_NUM_THREADS = '1'
    $exe = $Blender
    $argv = @('--background','--factory-startup','-t','10','--python-exit-code','1','-P',('"' + $entry + '"'))
} else {
    $proj = Join-Path $repo 'unreal\Unmatched\Unmatched.uproject'
    if ($Stage -eq '00') {
        $dir = Join-Path $env:TEMP 'TempHuntsmanMH'
        $proj = Join-Path $dir 'TempHuntsmanMH.uproject'
        if (!(Test-Path -LiteralPath $dir)) {
            [void][IO.Directory]::CreateDirectory("$dir\Content")
            $plugins = @('MetaHumanCharacter','PythonScriptPlugin','EditorScriptingUtilities') | ForEach-Object {
                @{Name=$_;Enabled=$true}
            }
            $descriptor = @{FileVersion=3;EngineAssociation='5.9';Description='Huntsman isolated export';Plugins=$plugins}
            [IO.File]::WriteAllText($proj,($descriptor | ConvertTo-Json -Depth 5))
        }
        if (!(Test-Path -LiteralPath $proj) -or ((Get-Content $proj -Raw | ConvertFrom-Json).Description -ne 'Huntsman isolated export')) {
            throw 'TempHuntsmanMH is already in use'
        }
    }
    $exe = "$Engine\Engine\Binaries\Win64\UnrealEditor.exe"
    $argv = @(('"' + $proj + '"'),'-unattended','-nop4','-nosplash','-nosound','-NoAutoSave','-NoLiveCoding',
        '-NoRestoreOpenAssets','-NoLoadingScreen','-NoCEF','-NoWebBrowser','-DisablePlugins=ModelContextProtocol','-stdout','-FullStdOutLogOutput',("-abslog=" + '"' + "$work\$tag.ue.log" + '"'))
    # The board worker uses the already-built editor and its own checkout while a client build can be active.
    if ($Stage -eq '09' -or ($Stage -eq 'motion' -and $env:H17_BOARD_REEL -eq '1')) {
        $argv += '-Multiprocess'
    }
    if ($Stage -in '00','07','09') {
        $exe = $exe.Replace('UnrealEditor.exe','UnrealEditor-Cmd.exe')
    }
    if ($Stage -in '07','09') {
        $argv += @('-NullRHI',('-ExecutePythonScript="' + $entry + '"'))
    } else {
        $argv += @('-RenderOffscreen',('-ExecutePythonScript="' + $entry + '"'),'-ExecCmds="t.MaxFPS 30,r.ScreenPercentage 100"')
    }
}
# Respect other background runs, including the follow-up readback processes.
# This script uses isolated command lines, no shared editor or MCP session.
if ($exe -eq $Blender) {
    while (@(Get-Process -Name blender -ErrorAction SilentlyContinue).Count -ge 2) {
        Start-Sleep -Milliseconds 850
    }
} elseif ($Stage -eq '09') {
    while (@(Get-Process -Name UnrealEditor,UnrealEditor-Cmd -ErrorAction SilentlyContinue).Count -ge 3) {
        Start-Sleep -Seconds 4
    }
} elseif ($Stage -notin '00','07') {
    while (@(Get-CimInstance -ClassName Win32_Process -Filter "Name='UnrealEditor.exe'" |
        Where-Object { $_.CommandLine -match '-RenderOffscreen' }).Count -ge 3) {
        Start-Sleep -Seconds 4
    }
}
$startTime = [DateTime]::UtcNow
$job = Start-Process -FilePath $exe -ArgumentList $argv -WorkingDirectory $repo -PassThru -WindowStyle Hidden `
    -RedirectStandardOutput "$work\$tag.out" -RedirectStandardError "$work\$tag.err"
if (!$job) { throw "Failed to launch $Stage" }
$job.WaitForExit()
Get-Content "$work\$tag.out" -Tail 15
if ($job.ExitCode -ne 0) {
    Get-Content "$work\$tag.err" -Tail 25
    exit $job.ExitCode
}
# A failed asynchronous SceneCapture can leave Unreal with a zero process exit code.
$outputs = @{
    '00' = 'contract\metahuman_export\metahuman_export_report.json'
    '01' = 'work\groom_metrics.json'
    '02' = 'work\animation_metrics.json'
    '03' = 'work\blend_qa_audit.json'
    '04' = 'work\ue5_import_audit.json'
    '05' = 'work\marmoreal_board_audit.json'
    '07' = 'work\ue5_qa_audit.json'
    '08' = 'work\board_build.json'
    '09' = 'work\board_unreal.json'
    'master' = 'work\master_readback.json'
    'motion' = 'scratch\motion_frames.json'
    'clearance' = 'work\prop_clearance.json'
}
if ($env:HUNTSMAN_ANATOMY_ONLY) { $outputs['01'] = 'contract\landmarks.json' }
if ($env:HUNTSMAN_UE -eq 'import') { $outputs['04'] = 'contract\ue_manifest.json' }
if ($Stage -eq '09' -and $env:H17_IMPORT_BOARD -eq '1') { $outputs['09'] = 'contract\board_manifest.json' }
if ($Stage -eq '09' -and !(Select-String -LiteralPath "$work\$tag.ue.log" -SimpleMatch '[H17_GAME] SUCCESS' -Quiet)) {
    throw "Game mesh stage failed, see $work\$tag.ue.log"
}
if ($Stage -eq 'motion' -and $env:H17_BOARD_REEL -eq '1') { $outputs['motion'] = 'scratch\board\motion_frames.json' }
if ($outputs.ContainsKey($Stage)) {
    $file = Get-Item -LiteralPath (Join-Path $hero $outputs[$Stage]) -ErrorAction Stop
    if ($file.LastWriteTimeUtc -lt $startTime) { throw "Stale stage result $file" }
    $result = Get-Content -LiteralPath $file.FullName -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($result.status -and $result.status -notin 'PASS','OK') { throw "Stage $Stage failed. See $file" }
}
if ($Stage -eq '03') {
    # Fit, export and save the three-scene master as one reproducible stage.
    & "$PSScriptRoot\run.ps1" -Stage master -Blender $Blender
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & "$PSScriptRoot\run.ps1" -Stage clearance -Blender $Blender
    exit $LASTEXITCODE
}
exit 0
