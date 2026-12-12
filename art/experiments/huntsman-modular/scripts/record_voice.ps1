# Record the test sequence from a packaged Development client, without touching an existing output folder.
param(
  [Parameter(Mandatory=$true)][ValidateSet('en','ru')][string]$Language,
  [Parameter(Mandatory=$true)][string]$OutputDir,
  [string]$Stage = '',
  [ValidateSet('Marmoreal','Sarpedon')][string]$Board = 'Marmoreal'
)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path "$PSScriptRoot/../../../..").Path
$project = Join-Path $repo 'unreal/Unmatched'
if (!$Stage) { $Stage = Join-Path $project 'Saved/StagedBuilds/Windows' }
$exe = (Resolve-Path -LiteralPath "$Stage/Unmatched/Binaries/Win64/Unmatched.exe").Path
$fixture = (Resolve-Path -LiteralPath "$project/Config/Bench/S08Bench$Board-Huntsman.json").Path.Replace('\','/')
$stamp = Get-Content -LiteralPath "$Stage/BuildStamp.json" -Raw | ConvertFrom-Json
if ($stamp.config -ne 'Development') { throw 'Voice automation requires a Development build' }
$dir = (New-Item -ItemType Directory -Path $OutputDir).FullName.Replace('\','/')
$options = @(
  '/Game/S08/S08Arena?game=/Script/Unmatched.S08FlowGameMode',
  '-windowed', '-resx=1920', '-resy=1080', '-ForceRes', '-RenderOffScreen', '-unattended',
  '-nop4', '-nosplash', '-NoLiveCoding', '-Multiprocess', '-AudioMixer',
  '-ArtPreview', '-ArtPreviewDiorama', '-ArtPreviewHeroesV2', '-S08ModularNextLevel',
  '-Bench', ('-BenchFixture="' + $fixture + '"'), '-BenchFocusFighter=f-1-sk0',
  '-BenchViews=K1', '-BenchWarmup=180', '-BenchSettle=6', '-BenchMeasure=3',
  '-BenchNoProfileGPU', '-BenchFps=60', '-S08RenderPreset=High',
  ('-BenchOut="' + $dir + '"'), ('-S08Trace="' + $dir + '/trace.log"'),
  '-S08HuntsmanVoQA', ('-S08AudioRecord="' + $dir + '/mix.wav"'),
  "-culture=$Language", "-S08Lang=$Language",
  '-ExecCmds="Automation RunTests Unmatched.S08.Playtest.HuntsmanVoice; Quit"',
  '-TestExit="Automation Test Queue Empty"',
  ('-ReportExportPath="' + $dir + '/report"'), ('-abslog="' + $dir + '/engine.log"'),
  '-stdout', '-FullStdOutLogOutput'
)
$job = Start-Process -FilePath $exe -ArgumentList $options -WorkingDirectory $repo -WindowStyle Hidden -PassThru `
  -RedirectStandardOutput "$dir/stdout.out" -RedirectStandardError "$dir/stderr.err"
$job.WaitForExit()
if ($job.ExitCode -ne 0) { throw "Client exited with $($job.ExitCode). See $dir/engine.log" }
$report = Get-Content -LiteralPath "$dir/report/index.json" -Raw -Encoding utf8 | ConvertFrom-Json
if ($report.succeeded -ne 1 -or $report.failed -ne 0 -or
    $report.tests[0].fullTestPath -ne 'Unmatched.S08.Playtest.HuntsmanVoice' -or
    !(Test-Path -LiteralPath "$dir/mix.wav")) { throw "Recording failed. See $dir/engine.log" }
Write-Output "Recorded $Language on $Board in $dir/mix.wav"
