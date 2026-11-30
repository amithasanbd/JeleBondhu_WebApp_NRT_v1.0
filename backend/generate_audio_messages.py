"""JeleBondhu backend — Bangla/English audio message catalogue for Fisher Mode.

Builds docs/assets/audio/audio_manifest.json from config/reason_codes.json (state messages and reason texts). Short fixed sentences are synthesised ONCE per text version
(`--synthesize`, needs the optional gTTS package and internet) and cached by text hash; the browser plays the stored file and falls back to the device voice when a file is missing.
MACHINE audio is labelled `MACHINE_AUDIO_PENDING_NATIVE_REVIEW` until a native Bangla speaker has approved the text and a human recording replaces it (config/release_gates.json: bangla_native_review).
No safety statement is ever generated from free text: only the fixed catalogue is spoken.
"""
from __future__ import annotations

import argparse
import hashlib
import sys

from backend.harmonize import DOCS, cfg, iso, jdump, jload, log, utcnow

AUDIO = DOCS / "assets" / "audio"


def catalogue(rc: dict):
    items = []
    for sid, m in rc["state_messages"].items():
        items.append(dict(id=f"state.{sid}", kind="state", bn=m["bn"], en=m["en"]))
    for code, m in rc["codes"].items():
        items.append(dict(id=f"reason.{code}", kind="reason", bn=m["bn"], en=m["en"]))
    return items


def text_hash(s: str) -> str:
    return hashlib.sha1(s.encode("utf8")).hexdigest()[:10]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--synthesize", action="store_true", help="create missing mp3 files with gTTS (optional)")
    args = ap.parse_args(argv)
    rc, gates = cfg("reason_codes"), cfg("release_gates")
    reviewed = bool(gates["gates"].get("bangla_native_review", {}).get("value"))
    old = {i["id"]: i for i in (jload(AUDIO / "audio_manifest.json", {}) or {}).get("items", [])}
    gtts = None
    if args.synthesize:
        try:
            from gtts import gTTS
            gtts = gTTS
        except ImportError:
            log("gTTS is not installed: manifest only")
    items = []
    for it in catalogue(rc):
        rec = dict(id=it["id"], kind=it["kind"], text={"bn": it["bn"], "en": it["en"]}, files={}, audio_status={})
        for lang in ("bn", "en"):
            h = text_hash(it[lang])
            rel = f"assets/audio/{lang}/{it['id'].replace('.', '_')}_{h}.mp3"
            path = DOCS / rel
            prev = (old.get(it["id"]) or {}).get("files", {}).get(lang)
            if gtts and not path.exists():
                try:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    gtts(it[lang], lang=lang).save(str(path))
                except Exception as e:
                    log(f"synthesis failed for {it['id']} [{lang}]: {type(e).__name__}")
            have = path.exists()
            rec["files"][lang] = rel if have else None
            rec["audio_status"][lang] = ("HUMAN_RECORDING" if reviewed and have else "MACHINE_AUDIO_PENDING_NATIVE_REVIEW") if have else "TEXT_ONLY"
        items.append(rec)
    doc = dict(schema="audio_manifest/1", generated_utc=iso(utcnow()), native_review_done=reviewed, fallback="device speech synthesis (Web Speech API) when a file is missing", items=items)
    jdump(AUDIO / "audio_manifest.json", doc, indent=1)
    log(f"audio manifest: {len(items)} messages; files present: {sum(1 for i in items for v in i['files'].values() if v)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
