param(
    [Parameter(Mandatory)] [string]$WorkDir,
    [Parameter(Mandatory)] [string]$PreviousContactInputs
)
$ErrorActionPreference = 'Stop'
$blender = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
$fbx = (Resolve-Path -LiteralPath "$WorkDir/AM_TheJackalope_DraftMotionProbe_refined.fbx").Path
$digest = (Get-FileHash -LiteralPath $fbx).Hash.ToLowerInvariant()
$pedestal = (Resolve-Path -LiteralPath "$PreviousContactInputs/SM_TheJackalope_DraftMotionBase.fbx").Path
if ((Get-FileHash -LiteralPath $pedestal).Hash.ToLowerInvariant() -ne 'a8e03a26b32e92b700ea81e2ddf71565b9f97fb771fcc17702d49ebcc1f6ce39') {
    throw 'Unexpected reference pedestal'
}
$exitCodes = [ordered]@{}
foreach ($name in 'authored', 'overpinned') {
    $negative = $name -eq 'overpinned'
    $suffix = if ($negative) { '-negative' } else { '' }
    $spec = Get-Content -LiteralPath "$PreviousContactInputs/clip-contact-spec$suffix.json" -Raw | ConvertFrom-Json
    $spec.target.sk_fbx = $fbx
    $spec.target.base_fbx = $pedestal
    $spec.target.sha256 = $digest
    $specPath = "$WorkDir/spec-$name.json"
    $reportPath = "$WorkDir/contacts-$name.json"
    $spec | ConvertTo-Json -Depth 16 | Set-Content -LiteralPath $specPath -Encoding utf8NoBOM
    & $blender --background --factory-startup --threads 4 --python tools/tripo-pipeline/anim/clip_contact_check.py -- $fbx "--spec=$specPath" --clip=DraftMotionProbe "--out=$reportPath"
    $exitCodes[$name] = $LASTEXITCODE
    if ($exitCodes[$name] -ne [int]$negative) { throw "Unexpected $name exit $($exitCodes[$name])" }
    $report = Get-Content -LiteralPath $reportPath -Raw | ConvertFrom-Json
    if (@($report.checks | Where-Object status -eq 'warn').Count -ne 0) { throw "Warning in $name" }
    if ($negative -and ($report.fails.Count -ne 1 -or $report.fails[0] -ne 'support_slide_fore_paw.L')) {
        throw 'Wrong negative control'
    }
}
$contract = 'docs/art-pipeline/rig/tabletop-creature-contract-r3-review/overlay-rig-contract.json'
& $blender --background --factory-startup --threads 4 --python tools/tripo-pipeline/anim/validate_clip.py -- $fbx "--contract=$contract" --skeleton=UM_TABLETOP_QUADRUPED_18_DRAFT_v1 --character=TheJackalope --kind=clip --clip-role=oneshot --expect-fps=30 --expect-duration=1.966667 --root-policy=in_place "--out=$WorkDir/clip-validation.json"
$exitCodes['clip'] = $LASTEXITCODE
$exitCodes | ConvertTo-Json -Compress | Set-Content -LiteralPath "$WorkDir/exit-codes.json" -Encoding utf8NoBOM
exit $exitCodes['clip']
