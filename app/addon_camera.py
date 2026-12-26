# SPDX-License-Identifier: AGPL-3.0-only
"""Finds everyday things and people in a picture with Ultralytics YOLO. One JSON request per line.

This file runs as a program of its own, in the add-on's folder, because Ultralytics YOLO is under the AGPL 3.0.
So is this file. The rest of Pilot doesn't import it or YOLO, and works without either.
Pictures from the camera stay in memory. They are never written to disk or sent anywhere.
"""
import json
import os
import sys

out = os.fdopen(os.dup(1),"w",encoding="utf-8")
os.dup2(2,1)
os.environ.setdefault("YOLO_CONFIG_DIR",os.environ.get("PILOT_ADDON","."))
WEIGHTS = "yolo11s.pt"
_model = None


def tell(**answer):
    out.write(json.dumps(answer)+"\n")
    out.flush()


def model():
    global _model
    if _model is None:
        from ultralytics import YOLO, settings
        settings.update({"sync":False})  # No usage reports to the makers.
        _model = YOLO(WEIGHTS)
    return _model


def frame():
    """One picture from the first camera that shows something. The camera is only on for this moment."""
    import cv2
    for number in (0,1):
        camera = cv2.VideoCapture(number,cv2.CAP_DSHOW)
        try:
            picture = None
            for _ in range(15):  # The first pictures are too dark.
                good, picture = camera.read()
                if not good:
                    break
            if picture is not None and picture.mean()>8:
                return picture
        finally:
            camera.release()
    raise OSError("No picture")


def look(picture):
    found = model().predict(picture,conf=.4,device="cpu",verbose=False)[0]
    return [[found.names[int(kind)],round(float(chance),2),*(round(v) for v in box)] for kind,chance,box in zip(found.boxes.cls,found.boxes.conf,found.boxes.xyxy.tolist())]


if __name__ == "__main__":
    if "--prepare" in sys.argv:
        model()
        sys.exit()
    model()
    tell(ready=True)
    for line in sys.stdin:
        try:
            request = json.loads(line)
            tell(things=look(request["file"] if "file" in request else frame()))
        except OSError as error:
            tell(error=str(error),tell="I can't get a picture from the camera. It may be off, covered or used by another app.")
        except Exception as error:
            tell(error=f"{type(error).__name__}: {error}",tell="I couldn't look at that.")
