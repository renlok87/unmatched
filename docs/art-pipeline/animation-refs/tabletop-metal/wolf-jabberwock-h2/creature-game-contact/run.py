"""Run two NullRHI commandlets in the isolated project, author then read back."""
from pathlib import Path
import hashlib,json,subprocess,sys
root=Path(__file__).resolve().parent
project=root/"ue"
descriptor=project/"CreatureMotionPreview.uproject"
exe=Path("C:/Program Files/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor-Cmd.exe")
author=root/"author-report.json"
inputs=json.loads((root/"inputs.json").read_bytes())
allowed=("RendererSettings failed to find console variable fx.GPUSimulationTextureSizeX",
         "RendererSettings failed to find console variable fx.GPUSimulationTextureSizeY")
diagnostics={}
for mode in ("author","reload"):
    report=root/f"{mode}-report.json"
    log=root/f"{mode}-unreal.log"
    (root/"active-run.json").write_text(json.dumps({"mode":mode,"uproject":str(descriptor),"keys":list(inputs),"report":str(report),"authoringReport":str(author)}),encoding="utf-8")
    command=[str(exe),str(descriptor),"-run=pythonscript",f"-script={(root/'apply_ue.py').as_posix()}","-NullRHI","-Unattended","-NoSplash","-NoSound","-NoLiveCoding","-NoCompile","-Multiprocess",f"-UserDir={(root/'profile').as_posix()}/",f"-abslog={log}"]
    with (root/f"{mode}-console.log").open("xb") as output:
        p=subprocess.run(command,cwd=exe.parent,stdin=subprocess.DEVNULL,stdout=output,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW,timeout=165)
    logs=log.read_text(encoding="utf-8-sig",errors="replace")
    errors=[line.split("Error: ",1)[1] for line in logs.splitlines() if ": Error: " in line]
    assert report.is_file() and "CREATURE_NATIVE_CONTACT_PASS" in logs and "Python script executed successfully" in logs,(p.returncode,log,errors)
    assert all(any(err.startswith(allowed_error) for allowed_error in allowed) for err in errors),(log,errors)
    diagnostics[mode]={"exit":p.returncode,"commandlet":0,"rendererBootstrapMessages":errors,"logSHA256":hashlib.sha256(log.read_bytes()).hexdigest()}
    print(mode,p.returncode,report,flush=True)
output={}
for key,packages in inputs.items():
    for name,sha in packages.items():
        packet=project/name
        current=hashlib.sha256(packet.read_bytes()).hexdigest()
        if name.endswith("_LungeAttack.uasset"):
            assert current!=sha
            output[key]={"file":name,"sourceSHA256":sha,"sha256":current,"bytes":packet.stat().st_size}
        else:
            assert current==sha,packet
(root/"run.json").write_text(json.dumps({"status":"pass","scope":"isolated Unreal commandlet","clips":output,"diagnostics":diagnostics},indent=2)+"\n",encoding="utf-8")
print(json.dumps(output),flush=True)
