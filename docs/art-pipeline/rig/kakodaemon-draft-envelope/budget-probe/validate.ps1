param(
    [Parameter(Mandatory)] [string]$WorkDir
)
$ErrorActionPreference = 'Stop'
$blender = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
$clip = (Resolve-Path -LiteralPath "$WorkDir/AM_Kakodaemon_BudgetProbe.fbx").Path
$body = (Resolve-Path -LiteralPath "$WorkDir/SK_Kakodaemon_BudgetProbe.fbx").Path
& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$PSScriptRoot/prepare_contacts.py" -- --repo . --out $WorkDir
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$exitCodes = [ordered]@{}
$readback = Get-Content -LiteralPath "$WorkDir/contact-prep.json" -Raw | ConvertFrom-Json
foreach ($name in 'authored', 'overpinned') {
    $report = "$WorkDir/contacts-$name.json"
    & $blender --background --factory-startup --threads 4 --python tools/tripo-pipeline/anim/clip_contact_check.py -- $clip "--spec=$WorkDir/spec-$name.json" --clip=DraftAnchoredGesture "--out=$report"
    $exitCodes[$name] = $LASTEXITCODE
    $negative = $name -eq 'overpinned'
    if ($exitCodes[$name] -ne [int]$negative) { throw "Unexpected $name exit $($exitCodes[$name])" }
    $contact = Get-Content -LiteralPath $report -Raw | ConvertFrom-Json
    $root = @($contact.checks | Where-Object check -eq 'support_slide_root')
    if ($root.Count -ne 1 -or $root[0].status -ne 'pass' -or $root[0].support_vertices -ne $readback.support_vertices) {
        throw "Wrong fixed support in $name"
    }
    if (@($contact.checks | Where-Object status -eq 'warn').Count -gt 0) { throw "Unexpected warning in $name" }
    if ($negative -and ($contact.fails.Count -ne 1 -or $contact.fails[0] -ne 'support_slide_hand.R')) {
        throw 'Wrong negative control'
    }
}
$contract = 'docs/art-pipeline/rig/tabletop-creature-contract-r3-review/overlay-rig-contract.json'
& $blender --background --factory-startup --threads 4 --python tools/tripo-pipeline/anim/validate_clip.py -- $body "--contract=$contract" --skeleton=UM_ANCHORED_SPIRIT_10_v1 --character=Kakodaemon --kind=skeletal-mesh "--out=$WorkDir/mesh-validation.json"
$exitCodes['mesh'] = $LASTEXITCODE
if ($exitCodes['mesh'] -ne 0) { exit $exitCodes['mesh'] }
& $blender --background --factory-startup --threads 4 --python tools/tripo-pipeline/anim/validate_clip.py -- $clip "--contract=$contract" --skeleton=UM_ANCHORED_SPIRIT_10_v1 --character=Kakodaemon --expect-fps=30 --expect-duration=2.8 --clip-role=oneshot --root-policy=in_place "--out=$WorkDir/clip-validation.json"
$exitCodes['clip'] = $LASTEXITCODE
$exitCodes | ConvertTo-Json -Compress | Set-Content -LiteralPath "$WorkDir/exit-codes.json" -Encoding utf8NoBOM
exit $exitCodes['clip']
