"""Download Piper models at setup only. Partial files never replace a working model."""
import concurrent.futures
import time
from pathlib import Path
from urllib.request import urlopen
import shutil
from voice_menu import CATALOG, ROOT

def install(name, folder):
    folder.mkdir(exist_ok=True, parents=True)
    for remote, size in CATALOG[name]["files"].items():
        target = folder / Path(remote).name
        if target.exists() and target.stat().st_size == size:
            continue
        tmp = target.with_suffix(target.suffix + ".part")
        for attempt in range(3):
            try:
                with urlopen("https://huggingface.co/rhasspy/piper-voices/resolve/main/" + remote,
                             timeout=90) as src, tmp.open("wb") as dest:
                    shutil.copyfileobj(src, dest)
                if tmp.stat().st_size != size:
                    raise OSError("Unexpected model size")
                tmp.replace(target)
                break
            except OSError:
                if attempt == 2:
                    raise
                time.sleep(2)
    print(name, "ready", flush=True)

def setup(folder=ROOT/"voices"):
    failed = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        tasks = {pool.submit(install, n, folder):n for n in CATALOG}
        for task in concurrent.futures.as_completed(tasks):
            try:
                task.result()
            except OSError as e:
                failed.append(tasks[task])
                print(tasks[task], e, flush=True)
    if failed:
        print("Rerun Setup.cmd to retry:", ", ".join(failed))
    return "Amy" not in failed

if __name__ == "__main__":
    raise SystemExit(0 if setup() else 1)
