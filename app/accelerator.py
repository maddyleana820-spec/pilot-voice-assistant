"""Select a verified Windows GPU install before importing speech libraries."""
from pathlib import Path
import os
import subprocess
import sys
import json

ROOT = Path(__file__).resolve().parent
GPU = ROOT / ".gpu"
SETTING = ROOT / "speech-device.txt"


def device_name():
    if "PILOT_DEVICE" in os.environ:
        return os.environ["PILOT_DEVICE"]
    return SETTING.read_text().strip() if SETTING.exists() else "cpu"


_dll_dirs = []


def activate():
    if device_name()=="dml" and (ROOT/".dml"/"onnxruntime").exists():
        from radeon import adapters, select, configure
        try:
            index=select(adapters())
        except (OSError,RuntimeError):
            return
        sys.path.insert(0,str(ROOT/".dml"))
        from supertonic import loader
        configure(loader,index)
        return
    if device_name()=="cuda" and (GPU/"onnxruntime").exists():
        sys.path.insert(0,str(GPU))
        if os.name == "nt":
            for directory in (GPU/"nvidia").glob("*/bin"):
                _dll_dirs.append(os.add_dll_directory(str(directory.resolve())))
        import onnxruntime as ort
        ort.preload_dlls(directory="")
        from supertonic import loader
        loader.DEFAULT_ONNX_PROVIDERS = ["CUDAExecutionProvider","CPUExecutionProvider"]


def compare(target="cuda"):
    # Isolate the two ONNX Runtime builds in separate processes.
    times = {}
    for device in ("cpu",target):
        print("Testing",device,flush=True)
        result = subprocess.run([sys.executable,str(ROOT/"natural.py"),"--result"],
            env={**os.environ,"PILOT_DEVICE":device, "HF_HUB_OFFLINE":"1"},
            stdout=subprocess.PIPE,text=True,timeout=240)
        if result.returncode:
            print("Could not benchmark",device)
            continue
        print(result.stdout)
        for line in result.stdout.splitlines():
            if line.startswith("RESULT "):
                data=json.loads(line[7:])
                if device=="cpu" or data[target]:
                    times[device]=data["median"]
    if "cpu" not in times:
        raise RuntimeError("CPU check failed. Rerun Setup.cmd.")
    if target not in times:
        print("Could not verify",target,". Using CPU.")
    fastest=min(times,key=times.get)
    SETTING.write_text(fastest)
    print("Selected",fastest,"for speech. Restart Pilot.")


if __name__=="__main__":
    compare("dml" if "dml" in sys.argv else "cuda")
