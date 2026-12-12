# Run from a Development build, after run.ps1 -Step 6. See ADVERSARIAL_REVIEW.md.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)]
    [ValidateSet('Focus','Reduced','Regression','Mix','VoiceRu','VoiceEn','RedRu','RedEn','Classic','Wolf','Village','Ash','Hover','ReducedArc','Hit','Travel')]
    [string]$Suite,
    [ValidatePattern('^[a-zA-Z0-9_-]{1,40}$')][string]$Label = '',
    [switch]$Packaged
)
$ErrorActionPreference = 'Stop'
$Base = Split-Path -Parent $PSScriptRoot
$Repo = (Resolve-Path "$Base\..\..\..").Path
$Proj = "$Repo\unreal\Unmatched"
$Game = "$Proj\Unmatched.uproject"
$Engine = 'C:\Program Files\Epic Games\UE_5.9\Engine\Binaries\Win64'
$Client = "$Base\export\board-client\Windows\Unmatched\Binaries\Win64\Unmatched.exe"
$Automation = $Suite -in 'Focus','Reduced','Regression'
if ($Automation -and $Packaged) { throw 'Editor context is required by these tests' }
if (!$Label) { $Label = "$Suite-$(Get-Date -Format 'yyyyMMdd-HHmmss')" }
$OutDir = "$Base\scratch\$Label"
if (Test-Path -LiteralPath $OutDir) { throw "Choose a fresh label. Folder exists at $OutDir" }
$Protected = Get-Content -LiteralPath "$Base\work\protected_before.json" -Raw | ConvertFrom-Json
function Assert-InputsUnchanged {
    foreach ($entry in $Protected.PSObject.Properties) {
        if ((Get-FileHash -Algorithm SHA256 -LiteralPath "$Repo\$($entry.Name)").Hash -ne $entry.Value) {
            throw "Protected input changed $($entry.Name)"
        }
    }
}
Assert-InputsUnchanged
$Exe = if ($Packaged) { $Client } elseif ($Automation) { "$Engine\UnrealEditor-Cmd.exe" } else { "$Engine\UnrealEditor.exe" }
if (!(Test-Path -LiteralPath $Exe)) { throw "Missing binary $Exe" }
$Prefix = if ($Packaged) { '' } else { '"'+$Game+'" ' }
$Common = ' -unattended -nop4 -nosplash -NoAssetRegistryCacheWrite -NoAutoSave -NoLiveCoding -NoRestoreOpenAssets -NoLoadingScreen -DisablePlugins=ModelContextProtocol'
$Flags = $Prefix
$Log = 'client'
$Test = ''
if ($Automation) {
    $Log = 'run'
    $Fx = "$Repo\docs\game-design\evidence"
    $Test = 'Unmatched.S08.Modular.LittleRed+Unmatched.S08.Audio.LittleRed'
    $Flags += $Common+' -nosound -nullrhi -NoCEF -NoWebBrowser -stdout -FullStdOutLogOutput -S08Fixtures="'+$Fx+'\S08\fixtures" -S09Fixtures="'+$Fx+'\S09\fixtures"'
    if ($Suite -eq 'Reduced') {
        $Test = 'Unmatched.S08.Modular.LittleRed'
        $Flags += ' -S08ReducedMotion'
    }
    if ($Suite -eq 'Regression') {
        $Test = 'Unmatched.S08.Modular+Unmatched.S08.HeroesV2+Unmatched.S08.Facing+Unmatched.S08.HeroLight+Unmatched.S09.DeathStage+Unmatched.S08.Audio+Unmatched.S08.CueSound+Unmatched.S08.Hud.Screens.Pause+Unmatched.S09.CombatStage+Unmatched.S08.MoveAnim+Unmatched.S08.CueDispatcher+Unmatched.S08.RefactorArch+Unmatched.S08.CombatFx'
    }
    $Report = "$OutDir\report"
} else {
    $Map = 'Marmoreal'
    $Skin = 'classic'
    $Views = 'K2x5'
    $Poses = 'Idle@15'
    $Warmup = 2
    $Extra = '-nosound'
    switch ($Suite) {
        'Mix' {
            $Warmup = 50
            $Views = 'K1'
            $Poses = ''
            $Extra = '-AudioMixer -S08AudioRecord="'+$OutDir+'\board-mix.wav"'
            $Report = "$OutDir\mixreport"
            $Test = 'Unmatched.S08.Audio.LittleRedMix'
        }
        { $_ -in 'VoiceRu','VoiceEn' } {
            $Warmup = 130
            $Views = 'K1'
            $Poses = ''
            $Lang = if ($Suite -eq 'VoiceRu') { 'ru' } else { 'en' }
            $Extra = '-AudioMixer -culture='+$Lang+' -S08Lang='+$Lang+' -S08HuntsmanVoQA -S08AudioRecord="'+$OutDir+'\dialogue.wav"'
            $Report = "$OutDir\voice"
            $Test = 'Unmatched.S08.Playtest.HuntsmanVoice'
        }
        { $_ -in 'RedRu','RedEn' } {
            $Warmup = 270
            $Views = 'K1'
            $Poses = ''
            $Lang = if ($Suite -eq 'RedRu') { 'ru' } else { 'en' }
            if ($Lang -eq 'en') { $Map = 'Sarpedon' }
            $Extra = '-AudioMixer -culture='+$Lang+' -S08Lang='+$Lang+' -S08LittleRedVoQA -S08AudioRecord="'+$OutDir+'\little-red.wav"'
            $Report = "$OutDir\voice"
            $Test = 'Unmatched.S08.Audio.LittleRedVoice'
        }
        'Classic' {
            $Views = 'K2x5+K1'
            $Poses = 'Idle@15;Walk@6;LungeAttack@7;HitReact@6;DefenseBlock@9;DeathSettle@25;Victory@29'
        }
        'Wolf' {
            $Map = 'Sarpedon'
            $Skin = 'wolf_hunter'
            $Poses = 'Idle@15;DefenseBlock@9;HitReact@7'
        }
        'Village' {
            $Skin = 'village_hoodless'
            $Poses = 'Idle@15;LungeAttack@7;DeathSettle@25'
        }
        'Ash' { $Extra += ' -BenchDissolve=0.5' }
        'Hover' { $Extra += ' -BenchFx=hover,f-1-hero' }
        'Hit' {
            $Extra += ' -BenchFx=hit,f-1-hero'
            $Poses = 'HitReact@6'
        }
        'Travel' {
            $Extra += ' -BenchMovePoseFighter=f-1-hero -BenchMovePose=420'
            $Poses = 'Walk@10'
        }
        'ReducedArc' {
            $Extra += ' -S08ReducedMotion'
            $Poses = 'LungeAttack@7'
        }
    }
    # This checked-in board fixture places Little Red on f-1-hero. Other figures are opponents or allies.
    $Fixture = "$Proj\Config\Bench\S08Bench$Map-Huntsman.json"
    if (!(Test-Path -LiteralPath $Fixture)) { throw "Missing fixture $Fixture" }
    $Flags += '/Game/S08/S08Arena?game=/Script/Unmatched.S08FlowGameMode -game'+$Common
    $Flags += ' -RenderOffScreen -windowed -resx=1920 -resy=1080 -ForceRes -ArtPreview -ArtPreviewHeroesV2 -ArtPreviewDiorama -S08RenderPreset=High -S08ModularNextLevel'
    $Flags += ' -Bench -BenchViews='+$Views+' -BenchFps=30 -BenchWarmup='+$Warmup+' -BenchMeasure=0.2 -BenchSettle=0.6 -BenchShotDelay=0 -BenchNoProfileGPU'
    $Flags += ' -BenchOut="'+$OutDir+'" -S08Trace="'+$OutDir+'\bench.trace.log" -BenchFixture="'+$Fixture+'" -BenchModularSkin=LittleRed:'+$Skin+' '+$Extra
    if ($Poses) { $Flags += ' -BenchClipPoseFighter=LittleRed -BenchClipPose="'+$Poses+'"' }
}
if ($Test) { $Flags += ' -ReportExportPath="'+$Report+'" -ExecCmds="Automation RunTests '+$Test+'; Quit"' }
$Flags += ' -abslog="'+$OutDir+'\'+$Log+'.log"'
New-Item -ItemType Directory -Path $OutDir | Out-Null
# A staged launcher spawns the actual process under Binaries/Win64.
function Get-ActiveInstances {
    Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe' OR Name='Unmatched.exe'" |
        Where-Object { $_.Name -ne 'Unmatched.exe' -or $_.ExecutablePath -like '*\Binaries\Win64\Unmatched.exe' }
}
while (@(Get-ActiveInstances).Count -ge 3) {
    Start-Sleep -Seconds 4
}
# Bind every clip, capture and live submix to the same staged binary and IoStore index.
function Get-LittleRedStagedFingerprint {
    $Stage = "$Base\export\board-client\Windows"
    [ordered]@{
        stamp_sha256 = (Get-FileHash -LiteralPath "$Stage\BuildStamp.json").Hash.ToLowerInvariant()
        container_sha256 = (Get-FileHash -LiteralPath "$Stage\Unmatched\Content\Paks\Unmatched-Windows.utoc").Hash.ToLowerInvariant()
        exe_sha256 = (Get-FileHash -LiteralPath $Client).Hash.ToLowerInvariant()
    } | ConvertTo-Json -Compress
}
if ($Packaged) { $InitialBuild = Get-LittleRedStagedFingerprint }
$Proc = Start-Process -FilePath $Exe -ArgumentList $Flags -PassThru -WindowStyle Hidden -WorkingDirectory $Repo -RedirectStandardOutput "$OutDir\$Log.out" -RedirectStandardError "$OutDir\$Log.err"
Write-Output "LittleRed $Suite $Label pid=$($Proc.Id)"
$Proc.WaitForExit()
Assert-InputsUnchanged
if ($Proc.ExitCode -ne 0) { throw "Process exit $($Proc.ExitCode). See $OutDir" }
if ($Packaged) {
    if ((Get-LittleRedStagedFingerprint) -cne $InitialBuild) { throw 'Staged build changed while playing' }
    $InitialBuild | Set-Content -LiteralPath "$OutDir\staged.json" -Encoding Ascii
}
if ($Test) {
    $Result = Get-Content -LiteralPath "$Report\index.json" -Encoding UTF8 -Raw | ConvertFrom-Json
    $Result | Select-Object succeeded,succeededWithWarnings,failed,notRun,totalDuration
    if ($Result.failed -gt 0 -or $Result.notRun -gt 0 -or ($Result.succeeded+$Result.succeededWithWarnings) -eq 0) { throw "Automation failure in $Report" }
}
if ($Suite -eq 'Mix') {
    python -B -X utf8 "$PSScriptRoot\red_live_mix.py" $OutDir
    if ($LASTEXITCODE -ne 0) { throw 'Foley playback check failed' }
} elseif ($Suite -in 'RedRu','RedEn') {
    $Trace = Get-Content "$OutDir\bench.trace.log" -Encoding UTF8 -Raw
    if (($Trace -split 'LITTLERED-VO take=').Count -ne 76 -or !(Test-Path "$OutDir\little-red.wav")) {
        throw 'Incomplete Little Red voice run'
    }
} elseif ($Suite -in 'VoiceRu','VoiceEn') {
    $Trace = Get-Content "$OutDir\bench.trace.log" -Encoding UTF8 -Raw
    if (($Trace -split 'HUNTSMAN-VO take=').Count -ne 26 -or !(Test-Path "$OutDir\dialogue.wav")) {
        throw 'Incomplete partner voice run'
    }
} elseif (!$Automation) {
    $Count = @(Get-ChildItem -LiteralPath $OutDir -Filter 'bench-*.png').Count
    $Expected = $Views.Split('+').Count * $Poses.Split(';').Count
    if ($Count -ne $Expected) { throw "Expected $Expected screenshots, got $Count" }
    if (!(Select-String -LiteralPath "$OutDir\bench.trace.log" -Pattern "ARTPREVIEW heroesV2 fighter=f-1-hero modular=1 skin=$Skin .*clips=7/7" -Quiet)) {
        throw 'Expected all modular clips on f-1-hero'
    }
    if ($Packaged -and $Suite -eq 'Classic') {
        $Toc = "$Base\export\board-client\Windows\Unmatched\Content\Paks\Unmatched-Windows.utoc"
        $ArgsList = 'IoStore -List="'+$Toc+'" -csv="'+$OutDir+'\container.csv" -unattended -stdout'
        $Listing = Start-Process -FilePath "$Engine\UnrealPak.exe" -ArgumentList $ArgsList -WindowStyle Hidden -PassThru -RedirectStandardOutput "$OutDir\list.out" -RedirectStandardError "$OutDir\list.err"
        $Listing.WaitForExit()
        if ($Listing.ExitCode -ne 0 -or !(Test-Path "$OutDir\container.csv")) { throw 'IoStore listing failed' }
    }
    Write-Output "$Count screenshots, $Skin. Inspect $OutDir"
}
