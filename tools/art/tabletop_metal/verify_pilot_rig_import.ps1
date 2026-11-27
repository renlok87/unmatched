param(
    [Parameter(Mandatory = $true)]
    [string]$Output,
    [string]$EngineRoot = 'C:/Program Files/Epic Games/UE_5.9'
)

$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$requested = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Output)
$parent = & python -X utf8 -c 'from pathlib import Path; import sys; repo, out = (Path(path).resolve() for path in sys.argv[1:]); sys.exit(2) if out == repo or repo in out.parents else print(out)' $repo $requested
if ($LASTEXITCODE -ne 0 -or -not $parent) {
    throw 'Use a fresh directory outside the project checkout.'
}
if (Test-Path -LiteralPath $parent) {
    throw "Probe output already exists at $parent"
}

$editor = Join-Path $EngineRoot 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
if (-not (Test-Path -LiteralPath $editor -PathType Leaf)) {
    throw "Unreal commandlet not found at $editor"
}
$canonical = 'Content/PipelineCandidates/Merlin/Rig/SK_Merlin_Skeleton.uasset'
$projectRig = Join-Path $parent (Split-Path -Parent $canonical)
$null = New-Item -ItemType Directory -Path $projectRig
Copy-Item -LiteralPath (Join-Path $repo "unreal/Unmatched/$canonical") -Destination (Join-Path $parent $canonical)

$plugins = @('PythonScriptPlugin', 'EditorScriptingUtilities', 'GeometryScripting',
             'Niagara', 'SequencerScripting', 'ACLPlugin')
$project = @{
    FileVersion = 3
    EngineAssociation = '5.9'
    DisableEnginePluginsByDefault = $true
    Plugins = @($plugins | ForEach-Object { @{ Name = $_; Enabled = $true } })
}
$descriptor = Join-Path $parent 'TabletopRigImportProbe.uproject'
$utf8 = [System.Text.UTF8Encoding]::new($false)
[System.IO.File]::WriteAllText($descriptor, ($project | ConvertTo-Json -Depth 5), $utf8)

$script = Join-Path $PSScriptRoot 'verify_pilot_rig_import_ue.py'
$previousRepo = $env:UM_TABLETOP_RIG_IMPORT_REPO
$previousPhase = $env:UM_TABLETOP_RIG_IMPORT_PHASE
$errorPrefix = '^(?:\[[^\]]+\]\[\s*\d+\])?\s*'
$rendererStartup = $errorPrefix + 'LogInit: Error: RendererSettings failed to find console variable fx\.GPUSimulationTextureSize([XY]) for GPUSimulationTextureSize\1\s*$'
$unrealError = $errorPrefix + 'Log[^:]+: Error:'
$receipts = @{}
$phases = [ordered]@{}

try {
    $env:UM_TABLETOP_RIG_IMPORT_REPO = $repo
    foreach ($phase in @('import', 'reopen')) {
        $env:UM_TABLETOP_RIG_IMPORT_PHASE = $phase
        $logPath = Join-Path $parent "$phase.log"
        $editorArgs = @($descriptor, '-run=pythonscript', "-script=$script", '-NullRHI',
                        '-Unattended', '-NoSound', '-NoSplash', '-DDC=NoShared',
                        '-ini:Engine:[ConsoleVariables]:Interchange.FeatureFlags.Import.FBX=False',
                        "-abslog=$logPath")
        & $editor @editorArgs | Out-Null
        $code = $LASTEXITCODE
        $receiptPath = Join-Path $parent "$phase-receipt.json"
        $log = Get-Content -LiteralPath $logPath -Raw -Encoding UTF8
        $lines = $log -split '\r?\n'
        $startupErrors = @($lines | Where-Object { $_ -match $rendererStartup })
        $otherErrors = @($lines | Where-Object {
            $_ -match $unrealError -and $_ -notmatch $rendererStartup
        })
        if ($otherErrors.Count -or ($code -ne 0 -and ($code -ne 1 -or $startupErrors.Count -ne 2)) -or
            $log -notmatch "LogPython: TABLETOP_RIG_IMPORT_PASS $phase" -or
            $log -notmatch 'Python script executed successfully' -or
            $log -match 'Python script executed with errors' -or -not (Test-Path -LiteralPath $receiptPath)) {
            throw "Unreal $phase did not complete its checks. Exit code $code. See $logPath"
        }
        $receipts[$phase] = Get-Content -LiteralPath $receiptPath -Raw -Encoding UTF8 | ConvertFrom-Json
        $phases[$phase] = [ordered]@{
            nativeExitCode = $code
            pythonVerification = 'pass'
            nullRhiRendererStartupDiagnostics = @($startupErrors | ForEach-Object { ($_ -split 'LogInit: Error: ', 2)[1].Trim() })
        }
    }
}
finally {
    $env:UM_TABLETOP_RIG_IMPORT_REPO = $previousRepo
    $env:UM_TABLETOP_RIG_IMPORT_PHASE = $previousPhase
}

if ($receipts.import.phase -ne 'import' -or $receipts.reopen.phase -ne 'reopen') {
    throw 'Import and reopen receipts are for the wrong phases.'
}
foreach ($result in $receipts.Values) {
    $result.PSObject.Properties.Remove('phase')
}
if (($receipts.import | ConvertTo-Json -Depth 20 -Compress) -cne ($receipts.reopen | ConvertTo-Json -Depth 20 -Compress)) {
    throw 'Reopened Unreal assets did not match their import readback.'
}
$combined = [ordered]@{
    mode = 'disposable_project_nullrhi'
    phases = $phases
    importEqualsReopen = $true
    readback = $receipts.reopen
}
$combinedPath = Join-Path $parent 'ue-rig-import.json'
[System.IO.File]::WriteAllText($combinedPath, (($combined | ConvertTo-Json -Depth 20) + [Environment]::NewLine), $utf8)
Write-Output $combinedPath
