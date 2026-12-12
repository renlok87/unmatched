# Full local rebuild. Does not change the catalog or create review results.
param(
    [switch]$CheckOnly,
    [switch]$Motion,
    [ValidateRange(0,8)][int]$From = 0
)
$ErrorActionPreference = 'Stop'
$Base = Split-Path -Parent $PSScriptRoot
$Repo = (Resolve-Path -LiteralPath "$Base\..\..\..").Path
$Tools = @('python', 'pwsh','ffmpeg')
if ($Motion) { $Tools += @('ffprobe') }
foreach ($tool in $Tools) { Get-Command -Name $tool -CommandType Application | Out-Null }
foreach ($file in @(
    'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe',
    'C:\Program Files\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe',
    'C:\Program Files\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor-Cmd.exe',
    "$Repo\unreal\Unmatched\Unmatched.uproject",
    "$Repo\tools\art\modular-swarm\core\env_bootstrap.py",
    "$Repo\.agents\skills\character-model-polish\scripts\modular_common_blender.py",
    "$Repo\.agents\skills\character-model-polish\scripts\modular_common_ue5.py"
)) {
    if (!(Test-Path -LiteralPath $file -PathType Leaf)) { throw "Missing dependency: $file" }
}
if ($env:THEGENIE_ARENA -or $env:THEGENIE_CAPTURE_ONLY -or $env:THEGENIE_KEEP_SURFACES -or $env:THEGENIE_CLIP_DIR) {
    throw 'Unset the TheGenie preview overrides before a full build.'
}
python -B -c "import PIL"
if ($LASTEXITCODE -ne 0) { throw 'Pillow is missing from the command-line Python environment.' }
$Embedded = 'C:\Program Files\Blender Foundation\Blender 5.2\5.2\python\bin\python.exe'
& $Embedded -B -I -c "import sys; sys.path.insert(0,sys.argv[1]); from core.env_bootstrap import bootstrap; bootstrap(); import PIL, scipy.ndimage, numpy" "$Repo\tools\art\modular-swarm"
if ($LASTEXITCODE -ne 0) { throw 'Blender Python needs Pillow, SciPy and NumPy.' }
python -B "$PSScriptRoot\check_evidence.py" --sources-only
if ($LASTEXITCODE -ne 0) { throw 'Check the reference, Fab and CC0 libraries.' }
python -B "$PSScriptRoot\test_registry.py"
if ($LASTEXITCODE -ne 0) { throw 'Registration tests failed.' }
if ($CheckOnly) { return }

function Wait-TheGenieCapacity([int]$Number) {
    if ($Number -in 1,2,3,8) {
        while (@(Get-CimInstance Win32_Process -Filter "Name='blender.exe'" |
            Where-Object { $_.CommandLine -match '(--background| -b )' }).Count -ge 2) {
            Start-Sleep -Seconds 6
        }
    } elseif ($Number -ne 6) {
        while (@(Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'" |
            Where-Object { $_.CommandLine -match 'Unmatched\.uproject|TempTheGenieMH\.uproject' }).Count -ge 3) {
            Start-Sleep -Seconds 6
        }
    }
}
# Read the studio back before deriving the independent game assets. Switch
# the registry only after reading their saved packages in another UE process.
$Steps = @(0,1,2,3,4,5,7,8,9,10,11,12) | Where-Object { $_ -ge $From }
foreach ($n in @($Steps) + @(6)) {
    Wait-TheGenieCapacity $n
    pwsh -NoProfile -File "$PSScriptRoot\run.ps1" -Step $n
    if ($LASTEXITCODE -ne 0) { throw "TheGenie step $n failed. See $Base\work\step$n.out" }
    if ($n -eq 11) {
        try {
            Wait-TheGenieCapacity 11
            $env:THEGENIE_ARENA = '1'
            pwsh -NoProfile -File "$PSScriptRoot\run.ps1" -Step 11
            if ($LASTEXITCODE -ne 0) { throw 'Game arena readback failed' }
        } finally {
            Remove-Item Env:THEGENIE_ARENA -ErrorAction SilentlyContinue
        }
    }
    if ($n -eq 12) {
        python -B "$PSScriptRoot\voice_levels.py"
        if ($LASTEXITCODE -ne 0) { throw 'Voice level check failed.' }
    }
}
python -B "$PSScriptRoot\board_check.py" --local
if ($LASTEXITCODE -ne 0) { throw 'Board or VO verification failed.' }
python -B "$PSScriptRoot\macro_qa.py"
if ($LASTEXITCODE -ne 0) { throw 'Could not prepare 200% crops.' }
$options = @('--local')
if ($Motion) {
    Wait-TheGenieCapacity 4
    python -B "$PSScriptRoot\preview_motion.py"
    if ($LASTEXITCODE -ne 0) { throw 'UE motion preview failed.' }
    $options += '--preview'
}
python -B "$PSScriptRoot\check_evidence.py" @options
if ($LASTEXITCODE -ne 0) { throw 'TheGenie evidence failed.' }
Write-Output 'Technical checks passed. Check the six renders against the recorded blind reviews before using the approval.'
