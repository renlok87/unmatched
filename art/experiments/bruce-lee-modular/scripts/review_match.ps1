# Tests run from the same checkout as the engine binary or packaged client.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('Editor','Regression','Mixer','Voice','Board')][string]$Suite,
    [ValidateSet('en','ru')][string]$Language='ru',
    [Parameter(Mandatory)][string]$Output,
    [ValidateSet('classic','enter_the_dragon','fist_of_fury')][string]$Skin='classic',
    [ValidateSet('Marmoreal','Sarpedon')][string]$Map='Marmoreal',
    [string]$Stage,
    [string]$Engine="$env:ProgramFiles\Epic Games\UE_5.9\Engine\Binaries\Win64"
)
$ErrorActionPreference='Stop'
$repo=(Resolve-Path -LiteralPath "$PSScriptRoot\..\..\..\..").Path
$project="$repo\unreal\Unmatched"
$editorOnly=$Suite -in @('Editor','Regression')
if ($Stage -and $editorOnly) {throw 'The selected suite needs an editor build'}
if (Test-Path -LiteralPath $Output){throw "Choose a new output directory. Exists at $Output"}
$dir=(New-Item -Path $Output -ItemType Directory).FullName
$run=@()
if($Stage){
    $exe=(Resolve-Path -LiteralPath "$Stage\Unmatched\Binaries\Win64\Unmatched.exe").Path
    $stamp=Get-Content -Raw -Encoding UTF8 -LiteralPath "$Stage\BuildStamp.json" | ConvertFrom-Json
    if ($stamp.config -ne 'Development'){throw 'A Development package is required'}
    . "$repo\tools\s08\staged-build-stamp.ps1"
    if ((Get-UnmatchedSourceHash $repo).hash -ne $stamp.sourceHash){throw 'Project source or configuration drift'}
    [ordered]@{
        source=$stamp.sourceHash
        executable=(Get-FileHash -LiteralPath $exe).Hash
        container=(Get-FileHash -LiteralPath "$Stage\Unmatched\Content\Paks\Unmatched-Windows.utoc").Hash
    } | ConvertTo-Json | Set-Content -LiteralPath "$dir\build.json" -Encoding UTF8
} else {
    $exe=Join-Path $Engine $(if($editorOnly){'UnrealEditor-Cmd.exe'}else{'UnrealEditor.exe'})
    $run+=('"' + "$project\Unmatched.uproject" + '"')
}
if(!$editorOnly){$run+=@('/Game/S08/S08Arena?game=/Script/Unmatched.S08FlowGameMode','-game')}
$run+=@('-unattended','-nop4','-nosplash','-NoLiveCoding','-NoAutoSave','-NoAssetRegistryCacheWrite',
    '-NoRestoreOpenAssets','-NoLoadingScreen','-DisablePlugins=ModelContextProtocol,AIAssistant',
    ('-abslog="' + $dir + '\client.log"'),('-UserDir="' + $dir + '\User"'))
$test=$null
if ($editorOnly) {
    $run+=@('-nullrhi','-nosound','-NoWebBrowser','-NoCEF','-stdout','-FullStdOutLogOutput',
        ('-S08Fixtures="'+$repo+'\docs\game-design\evidence\S08\fixtures"'),('-S09Fixtures="'+$repo+'\docs\game-design\evidence\S09\fixtures"'))
    $test=if($Suite -eq 'Editor'){'Unmatched.S08.Audio.BruceLee'}else{'Unmatched.S08.Audio+Unmatched.S08.Modular+Unmatched.S08.HeroesV2+Unmatched.S08.CueSound+Unmatched.S09.CombatStage+Unmatched.S08.CueDispatcher+Unmatched.S08.RefactorArch'}
} else {
    $fixture="$project\Config\Bench\S08Bench$Map-BruceLee.json"
    if(!(Test-Path -LiteralPath $fixture)){throw 'Missing board fixture'}
    $run+=@('-RenderOffScreen','-windowed','-resx=1920','-resy=1080','-ForceRes','-ArtPreview','-ArtPreviewHeroesV2',
        '-ArtPreviewDiorama','-S08RenderPreset=High','-S08ModularNextLevel','-Bench','-BenchFps=60',
        '-BenchShotDelay=0','-BenchNoProfileGPU',('-BenchOut="'+$dir+'"'),('-S08Trace="'+$dir+'\bench.trace.log"'),
        ('-BenchFixture="'+$fixture+'"'),('-BenchModularSkin=BruceLee:'+$Skin))
    if ($Suite -in @('Mixer','Voice')){
        $run+=@('-BenchViews=K1','-BenchMeasure=0.2','-BenchSettle=1','-AudioMixer',
               ('-S08AudioRecord="'+$dir+'\bruce-mix.wav"'))
        if ($Suite -eq 'Voice'){$run+=@('-BruceLeeVoiceQA','-BenchWarmup=220',('-culture='+$Language))}
        else {$run+=@('-BruceLeeMixerQA','-BenchWarmup=70')}
        $test='Unmatched.S08.Audio.BruceLee.Mixer'
    } else {
        $run+=@('-BenchViews=K2x5+K1','-BenchWarmup=6','-BenchMeasure=1.2','-BenchSettle=0.6','-nosound',
               '-BenchClipPoseFighter=BruceLee','-BenchClipPose="Idle@15;Walk@6;LungeAttack@7;HitReact@4;DefenseBlock@10;DeathSettle@29;Victory@25"')
    }
}
if ($test) {
    $run+=@(('-ReportExportPath="'+$dir+'\report"'),('-ExecCmds="Automation RunTests '+$test+'; Quit"'))
}
if(!(Test-Path -LiteralPath $exe)){throw "Missing binary $exe"}
$env:UE_SKIP_UBT_SDK_SETUP='1'
function Get-BruceReviewBusy {
    $clients=@(Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe' OR Name='Unmatched.exe'" |
        Where-Object {$_.Name -ne 'Unmatched.exe' -or $_.ExecutablePath -like '*\Binaries\Win64\Unmatched.exe'})
    return $clients.Count -ge 3
}
$token=$null
$gpu=if($env:UNMATCHED_GPU_LOCK){$env:UNMATCHED_GPU_LOCK}else{'C:\tmp\unmatched-gpu.lock'}
$owner="BRUCE-REVIEW pid=$PID suite=$Suite output=$dir"
try {
    while(Get-BruceReviewBusy){Start-Sleep -Seconds 5}
    if (!$editorOnly){
        $null=New-Item -ItemType Directory -Path (Split-Path $gpu -Parent) -Force
        while(!$token){
            try {
                $token=[IO.File]::Open($gpu,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::Read)
            } catch [IO.IOException] {
                if (!(Test-Path -LiteralPath $gpu)) {throw}
                Start-Sleep -Seconds 5
            }
        }
        $bytes=[Text.Encoding]::UTF8.GetBytes($owner)
        $token.Write($bytes,0,$bytes.Length)
        $token.Flush()
    }
    $job=Start-Process -FilePath $exe -WorkingDirectory (Split-Path $exe -Parent) -WindowStyle Hidden -PassThru -ArgumentList $run -RedirectStandardOutput "$dir\stdout.txt" -RedirectStandardError "$dir\stderr.txt"
    "$Suite $Map $Skin PID $($job.Id)"
    $job.WaitForExit()
    if($job.ExitCode -ne 0){throw "Exit $($job.ExitCode) in $dir"}
} finally {
    if ($token){
        $token.Dispose()
        if([IO.File]::ReadAllText($gpu) -eq $owner){Remove-Item -LiteralPath $gpu}
    }
}
if ($test) {
    $data=Get-Content -LiteralPath "$dir\report\index.json" -Raw -Encoding UTF8|ConvertFrom-Json
    $data | Select-Object succeeded,succeededWithWarnings,failed,notRun,totalDuration |Format-List
    if($data.failed -or $data.notRun -or ($data.succeeded+$data.succeededWithWarnings) -lt 1){throw "Failed tests in $dir"}
}
if ($Suite -eq 'Board') {
    if (@(Get-ChildItem -LiteralPath $dir -Filter 'bench-*.png' -File).Count -ne 14){throw 'Unexpected board capture count'}
    if (!(Select-String -Quiet -LiteralPath "$dir\bench.trace.log" -Pattern "modular=1 skin=$Skin parts=8 props=0 .*clips=7/7")){throw 'Game did not render the requested modular outfit'}
}
if ($Suite -in @('Mixer','Voice') -and !(Test-Path -LiteralPath "$dir\bruce-mix.wav")){throw 'Missing in-game recording'}
