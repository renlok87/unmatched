param(
    [string]$WorkDir = $PSScriptRoot,
    [string]$Pedestal = 'C:/tmp/tabletop-wolf-stock-contact-audit/SM_Wolf_DraftMotionBase.fbx'
)
$ErrorActionPreference = 'Stop'
$scratch = $WorkDir
$blender = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
$out = "$scratch/AM_Wolf_DraftMotionProbe_smoothed.fbx"
$base = (Resolve-Path -LiteralPath $Pedestal).Path
if ((Get-FileHash -LiteralPath $base).Hash.ToLowerInvariant() -ne '5585af5af2dc5a3d9ee348515a6f4b7dec1a611cfd01e3d70539ad2c937d7ad5') { throw 'Unexpected reference pedestal' }
$stock = 'docs/art-pipeline/rig/wolf-draft-envelope/stock-contact'
$caseFiles = @('clip-contact-spec.json', 'clip-contact-spec-negative.json')
$caseNames = @('authored', 'overpinned')
$exitCodes = [ordered]@{}
for ($i=0; $i -lt 2; $i++) {
    $name = $caseNames[$i]
    $specPath = "$scratch/spec-$name.json"
    $reportPath = "$scratch/contacts-$name.json"
    $sample = Get-Content -Raw -LiteralPath "$stock/$($caseFiles[$i])" | ConvertFrom-Json
    $sample.target.base_fbx = $base
    $sample.target.sk_fbx = $out
    $sample.target.sha256 = (Get-FileHash -LiteralPath $out).Hash.ToLowerInvariant()
    $sample | ConvertTo-Json -Depth 16 | Set-Content -LiteralPath $specPath -Encoding utf8NoBOM
    & $blender --background --factory-startup --threads 4 --python tools/tripo-pipeline/anim/clip_contact_check.py -- $out "--spec=$specPath" --clip=DraftMotionProbe "--out=$reportPath"
    $result = $LASTEXITCODE
    $exitCodes[$name] = $result
    if ($result -ne $i) { throw "Unexpected $name contact exit $result" }
    $report = Get-Content -Raw -LiteralPath $reportPath | ConvertFrom-Json
    $weights = @($report.checks | Where-Object check -eq 'skin_stretch')
    if ($weights.Count -ne 1 -or $weights[0].status -ne 'pass') { throw "Skin stretch failed for $name" }
    if ($i -eq 1 -and ($report.fails.Count -ne 1 -or $report.fails[0] -ne 'support_slide_fore_paw.L')) { throw 'Wrong negative result' }
}
$contract = 'docs/art-pipeline/rig/tabletop-creature-contract-r3-review/overlay-rig-contract.json'
& $blender --background --factory-startup --threads 4 --python tools/tripo-pipeline/anim/validate_clip.py -- $out "--contract=$contract" --skeleton=UM_TABLETOP_QUADRUPED_18_DRAFT_v1 --character=Wolf --kind=clip --clip-role=oneshot --expect-fps=30 --expect-duration=1.966667 --root-policy=in_place "--out=$scratch/clip-validation.json"
$exitCodes['clip'] = $LASTEXITCODE
$exitCodes | ConvertTo-Json -Compress | Set-Content -LiteralPath "$scratch/exit-codes.json" -Encoding utf8NoBOM
if ($exitCodes['clip'] -ne 0) { exit $exitCodes['clip'] }
