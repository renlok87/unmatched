# MapKits P0 — import into Unmatched

Eleven technical candidates are available in the Baskerville, Heorot, Sherwood and Soho folders of `/Game/EnvKit`. UE 5.9 Preview 2 imported all 55 packages and reopened them from the main project in a separate process. The report records mesh bounds and triangle counts, material assignments and texture bindings. The fern uses a two-sided material instance. [UE readback](reports/ue-readback.json)

[Build report](reports/build-report.json) records the SHA-256 of the 44 FBX and PBR inputs, geometry findings and eight other P0 entries awaiting geometry work. The table and the smaller oak triggered FBX warnings about near-zero tangents and binormals. Visual acceptance, board placement and packaging are separate steps.

The generated Unreal content is local, following the EnvKit convention. The source files in `export/` and the map-kit importer reproduce it. From the repository root, run this source check first.

```powershell
$run = (Resolve-Path 'art/pipeline-candidates/ASSET-MAPKIT-P0/20261127-ue59').Path
python -B tools/art/env_kit/ue_import_mapkit_run.py --run $run --check
```

To import with the project editor closed, use UnrealEditor-Cmd from UE 5.9 Preview 2. The importer verifies all source hashes and uses the standard EnvKit material and texture settings.

```powershell
$project = (Resolve-Path 'unreal/Unmatched/Unmatched.uproject').Path
$tool = (Resolve-Path 'tools/art/env_kit/ue_import_mapkit_run.py').Path
$editor = 'C:/Program Files/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$scriptArg = '-script="{0} --run {1}"' -f $tool, $run
Start-Process -FilePath $editor -ArgumentList @(
    ('"{0}"' -f $project), '-run=pythonscript', $scriptArg, '-unattended', '-nosplash', '-nullrhi', '-nop4'
) -WindowStyle Hidden -Wait
```
