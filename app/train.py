"""Train Pilot's small model again: python train.py. It reads training.txt and writes reflex.npz in half a minute.

Each line of training.txt is a kind of request, a tab and a sentence. "other" is for requests with details, such as
names and times, which the large model handles, and "chat" for conversation. More lines make it better.
"""
import numpy as np

import reflex


def measure(rows, labels, names, texts, parts=5):
    """Cross-validation: every sentence is judged by a model that never saw it. Returns the probabilities."""
    part = np.random.default_rng(1).integers(0,parts,len(rows))
    found = np.zeros((len(rows),len(names)))
    for n in range(parts):
        train = np.flatnonzero(part!=n)
        table = reflex.fit([rows[i] for i in train],[labels[i] for i in train],start=np.zeros((reflex.SIZE,len(names))))
        for i in np.flatnonzero(part==n):
            found[i] = reflex.chances(table,rows[i])
    return found


def main():
    data = reflex.bank()
    names = sorted({kind for kind,_ in data})
    rows, labels = [reflex.features(said) for _,said in data], [names.index(kind) for kind,_ in data]
    found = measure(rows,labels,names,[said for _,said in data])
    best, top, right = found.argmax(1), found.max(1), np.array(labels)
    print(f"{len(data)} sentences, {len(names)} kinds, {(best==right).mean():.1%} right on sentences it had not seen")
    acts = np.array([names[b] not in ("chat","other") for b in best])
    for limit in (.8,.9,.93,.95,.97):
        a, c = acts&(top>=limit), np.array([names[b]=="chat" for b in best])&(top>=limit)
        print(f"sure from {limit}: {a.sum()} requests, {(a&(best!=right)).sum()} wrong; {c.sum()} conversation, {(c&(best!=right)).sum()} wrong")
    reflex.save(reflex.fit(rows,labels),names)
    print("Saved",reflex.FILE.name)


if __name__=="__main__":
    main()
