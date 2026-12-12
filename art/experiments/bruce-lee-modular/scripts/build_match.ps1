# Run from any directory. Regenerating a mesh invalidates its previous game captures.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('Geometry','Foley','References')][string]$Task,
    [string]$Unreal="$env:ProgramFiles\Epic Games\UE_5.9\Engine\Binaries\Win64",
    [string]$Blender="$env:ProgramFiles\Blender Foundation\Blender 5.2\blender.exe",
    [string]$Output
)
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$repo=(Resolve-Path "$root\..\..\..").Path
$dir=Join-Path $root 'scratch\board-opt'
$null=New-Item -Path $dir -ItemType Directory -Force
$game=Join-Path $repo 'unreal\Unmatched\Unmatched.uproject'
$arena=Join-Path $repo 'unreal\Unmatched\Content\S08\S08Arena.umap'
$protected=Get-FileHash -LiteralPath @($game,$arena)

function Invoke-BrucePython([string]$Name){
    & python -B "$PSScriptRoot\$Name.py"
    if ($LASTEXITCODE){throw "$Name failed"}
}

function Invoke-BruceTool([string]$Name,[string]$Run,[string]$Mode){
    $scriptFile='"'+(Resolve-Path "$PSScriptRoot\$Name.py").Path+'"'
    if ($Mode -eq 'blender'){
        while(@(Get-CimInstance Win32_Process -Filter "Name='blender.exe'" |
            Where-Object {$_.CommandLine -match '--background| -b '}).Count -ge 2){Start-Sleep -Seconds 5}
        $exe=$Blender
        $flags=@('--background','--factory-startup','--python-exit-code','1','--python',$scriptFile)
    }else{
        while(@(Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'").Count -ge 3){Start-Sleep -Seconds 5}
        $env:BRUCE_BOARD_MODE=$Mode
        $exe=Join-Path $Unreal 'UnrealEditor-Cmd.exe'
        $flags=@(('"'+$game+'"'),'-unattended','-nosound','-nop4','-NullRHI','-nosplash','-NoLiveCoding',
            '-NoAssetRegistryCacheWrite','-NoAutoSave','-NoRestoreOpenAssets','-stdout','-FullStdOutLogOutput',
            '-Multiprocess','-NoXGE','-NoXGEShaderCompile','-DisablePlugins=ModelContextProtocol,AIAssistant',
            ('-abslog="'+$dir+'\'+$Run+'.log"'),('-ExecutePythonScript='+$scriptFile))
    }
    $job=Start-Process -FilePath $exe -ArgumentList $flags -WindowStyle Hidden -PassThru -WorkingDirectory $repo -RedirectStandardOutput "$dir\$Run.out" -RedirectStandardError "$dir\$Run.err"
    $job.WaitForExit()
    if ($job.ExitCode -or (Select-String -Quiet -LiteralPath "$dir\$Run.out" -Pattern 'LogPython: Error:|^Traceback |Fatal error:')){
        throw "Check $dir\$Run.out and $dir\$Run.err"
    }
    Write-Output "$Run finished"
}

$prior=$env:BRUCE_BOARD_MODE,$env:BRUCE_MIX_REFERENCES,$env:UE_SKIP_UBT_SDK_SETUP
try{
    $env:UE_SKIP_UBT_SDK_SETUP='1'
    switch($Task){
        'Geometry' {
            if (!(Test-Path "$root\work\bruce_lee_dressed.blend")){throw 'Missing the approved studio blend'}
            Invoke-BrucePython 'prepare_simplifier'
            Invoke-BruceTool '08_build_board' 'blender_board' 'blender'
            Invoke-BruceTool '09_board_ue5' 'ue_board_import' 'import'
            Invoke-BruceTool '09_board_ue5' 'ue_board_check' 'check'
            Invoke-BrucePython '06_sync_s08_heroes_v2'
            Invoke-BrucePython 'bench_runtime'
            Invoke-BrucePython 'game_sheets'
        }
        'Foley' {
            Invoke-BrucePython 'bruce_foley'
            Invoke-BruceTool '10_foley_ue5' 'ue_audio_import' 'import'
            Invoke-BruceTool '10_foley_ue5' 'ue_audio_check' 'check'
        }
        'References' {
            $env:BRUCE_MIX_REFERENCES=if($Output){[IO.Path]::GetFullPath($Output)}else{"$root\scratch\mix-references"}
            if(Test-Path -LiteralPath $env:BRUCE_MIX_REFERENCES){throw 'Choose a new directory for the reference PCM'}
            Invoke-BruceTool 'reference_audio_ue5' 'ue_audio_reference' 'check'
            if (!(Test-Path -LiteralPath "$env:BRUCE_MIX_REFERENCES\reference.json")){throw 'No reference export'}
        }
    }
}finally{
    $env:BRUCE_BOARD_MODE,$env:BRUCE_MIX_REFERENCES,$env:UE_SKIP_UBT_SDK_SETUP=$prior
    foreach ($file in $protected) {
        if ((Get-FileHash -LiteralPath $file.Path).Hash -ne $file.Hash) {throw "Protected file changed $($file.Path)"}
    }
}
