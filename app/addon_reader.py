"""Runs in PaddleOCR's own folder: reads the text in a picture or a PDF. One JSON request per line."""
import json
import os
import sys

out = os.fdopen(os.dup(1),"w",encoding="utf-8")
os.dup2(2,1)  # Whatever the libraries print must not get mixed up with the answers.
os.environ.setdefault("PADDLE_PDX_CACHE_HOME",os.path.join(os.environ.get("PILOT_ADDON","."),"models"))
_engines = {}


def tell(**answer):
    out.write(json.dumps(answer)+"\n")
    out.flush()


def engine(language):
    if language not in _engines:
        from paddleocr import PaddleOCR
        _engines[language] = PaddleOCR(lang=language,use_doc_orientation_classify=False,use_doc_unwarping=False,use_textline_orientation=False,device="cpu",enable_mkldnn=False)
    return _engines[language]


def lines(pages):
    """Words in reading order: pieces at the same height belong to one line."""
    text = []
    for page in pages:
        pieces = []
        for words, score, box in zip(page["rec_texts"],page["rec_scores"],page["rec_boxes"]):
            if words.strip() and score>=.5:
                left, top, right, bottom = map(float,box)
                pieces.append(((top+bottom)/2,bottom-top,left,words.strip()))
        rows = []
        for middle, height, left, words in sorted(pieces):
            if rows and abs(rows[-1][0]-middle)<min(height,rows[-1][1])*.5:
                rows[-1][2].append((left,words))
            else:
                rows.append((middle,height,[(left,words)]))
        text += [" ".join(words for _,words in sorted(row[2])) for row in rows]
    return "\n".join(text)


if __name__ == "__main__":
    if "--prepare" in sys.argv:
        engine("en")
        sys.exit()
    tell(ready=True)
    for line in sys.stdin:
        try:
            request = json.loads(line)
            tell(text=lines(engine(request.get("language","en")).predict(request["file"])))
        except Exception as error:
            tell(error=f"{type(error).__name__}: {error}",tell="I couldn't read that.")
