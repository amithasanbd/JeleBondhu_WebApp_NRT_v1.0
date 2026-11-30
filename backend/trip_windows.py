"""JeleBondhu backend — departure windows (thesis Eq. 3.109).

A departure hour is 'go' when Filter 2 gives class Safe with an advisory (not withdrawn) AND Filter 3 does not give NO-GO.
  best window = the longest run of consecutive go hours;  next window = the first go hour from now (t_next).
All times are the ACTUAL valid hours of the forecast feed; nothing is filled from climatology.
Output: data_cache/windows.npz and data_cache/staging/forecasts/best_windows.json
"""
from __future__ import annotations

import argparse
import sys

import numpy as np

from backend.harmonize import CACHE, STAGING, iso, jdump, jload, log, parse_time, utcnow


def runs(go: np.ndarray):
    """go: (hours, stations) bool -> (best_start, best_len, next_start) per station (-1 where none)."""
    n, S = go.shape
    best_len = np.zeros(S, int)
    best_start = np.full(S, -1, int)
    cur = np.zeros(S, int)
    for t in range(n):
        cur = np.where(go[t], cur + 1, 0)
        better = cur > best_len
        best_len = np.where(better, cur, best_len)
        best_start = np.where(better, t - cur + 1, best_start)
    nxt = np.full(S, -1, int)
    for t in range(n - 1, -1, -1):
        nxt = np.where(go[t], t, nxt)
    return best_start, best_len, nxt


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.parse_args(argv)
    now = utcnow()
    f2, f3 = np.load(CACHE / "filter2.npz"), np.load(CACHE / "filter3.npz")
    m2 = jload(CACHE / "filter2_meta.json", {})
    classes, hours = m2["classes"], m2["dep_hours_utc"]
    nC = len(classes)
    go = (f2["out_cls"] == 2) & (f3["cls3"] != 3)
    B, L, X = [], [], []
    for ci in range(nC):
        b, l, x = runs(go[ci])
        B.append(b)
        L.append(l)
        X.append(x)
    B, L, X = np.stack(B), np.stack(L), np.stack(X)
    np.savez_compressed(CACHE / "windows.npz", best_start=B, best_len=L, next_start=X, go=go)
    doc = dict(schema="best_windows/1", run_utc=iso(now), data_mode=m2.get("mode"), times_utc=hours, classes=classes, rule="Eq. 3.109: longest run of consecutive Safe departure hours that are not NO-GO in Filter 3",
               best_start_h=B.tolist(), best_len_h=L.tolist(), next_start_h=X.tolist(), none_value=-1,
               share_with_window_now=[float((X[c] == 0).mean()) for c in range(nC)], share_with_any_window=[float((X[c] >= 0).mean()) for c in range(nC)])
    jdump(STAGING / "forecasts" / "best_windows.json", doc)
    log("windows done: share of stations with a go window in the next 72 h = " + ", ".join(f"{c}: {(X[i] >= 0).mean():.2f}" for i, c in enumerate(classes)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
