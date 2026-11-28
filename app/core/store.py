"""Translation tables: CSV with columns term, english, vietnamese (Excel friendly, UTF-8 BOM)."""
import csv
import os
import shutil
import threading

COLS = ("term", "english", "vietnamese")


class Table:
    def __init__(self, path):
        self.path = path
        self.lock = threading.RLock()
        self.keys, self.en, self.vi = [], [], []
        self.index = {}
        self.mtime = None
        self._backed_up = False
        self.load()

    # ------------------------------------------------------------------ io
    def load(self):
        with self.lock:
            self.keys, self.en, self.vi = [], [], []
            if os.path.isfile(self.path):
                with open(self.path, encoding="utf-8-sig", newline="") as f:
                    for r in csv.DictReader(f):
                        self.keys.append(r.get("term", ""))
                        self.en.append(r.get("english", ""))
                        self.vi.append(r.get("vietnamese", ""))
                self.mtime = os.path.getmtime(self.path)
            self.index = {k: i for i, k in enumerate(self.keys)}

    def reload_if_changed(self):
        with self.lock:
            try:
                if os.path.getmtime(self.path) != self.mtime:
                    self.load()
                    return True
            except OSError:
                pass
            return False

    def save(self):
        with self.lock:
            if not self._backed_up and os.path.isfile(self.path):
                shutil.copyfile(self.path, self.path + ".bak")
                self._backed_up = True
            tmp = self.path + ".tmp"
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(tmp, "w", encoding="utf-8-sig", newline="") as f:
                w = csv.writer(f)
                w.writerow(COLS)
                for row in zip(self.keys, self.en, self.vi):
                    w.writerow(row)
            os.replace(tmp, self.path)
            self.mtime = os.path.getmtime(self.path)

    # ---------------------------------------------------------------- edits
    def update(self, changes):
        """changes: {term: vietnamese}. Unknown terms are ignored. Returns count applied."""
        n = 0
        with self.lock:
            for k, v in changes.items():
                i = self.index.get(k)
                if i is not None and self.vi[i] != v:
                    self.vi[i] = v
                    n += 1
            if n:
                self.save()
        return n

    def merge_csv(self, text):
        """Import a CSV (same columns). Only fills/overwrites Vietnamese for existing terms."""
        import io
        n = 0
        rows = csv.DictReader(io.StringIO(text.lstrip("﻿")))
        changes = {}
        for r in rows:
            k, v = r.get("term"), r.get("vietnamese")
            if k in self.index and v is not None and v != "":
                changes[k] = v
        n = self.update(changes)
        return n

    def stats(self):
        with self.lock:
            total = len(self.keys)
            done = sum(1 for v in self.vi if v.strip())
            return {"total": total, "done": done}

    def groups(self):
        """Per-prefix progress (text before the first '/'), biggest first."""
        with self.lock:
            acc = {}
            for k, v in zip(self.keys, self.vi):
                g = k.split("/")[0] if "/" in k else "(không nhóm)"
                t = acc.setdefault(g, [0, 0])
                t[0] += 1
                if v.strip():
                    t[1] += 1
            return [{"name": g, "total": t, "done": d} for g, (t, d) in
                    sorted(acc.items(), key=lambda kv: -kv[1][0])]

    def as_columns(self):
        with self.lock:
            return {"keys": list(self.keys), "en": list(self.en), "vi": list(self.vi)}


def create(path, pairs):
    """Create a new table from [(key, english)] with empty Vietnamese."""
    t = Table(path)
    t.keys = [k for k, _ in pairs]
    t.en = [e for _, e in pairs]
    t.vi = [""] * len(pairs)
    t.index = {k: i for i, k in enumerate(t.keys)}
    t.save()
    return t
