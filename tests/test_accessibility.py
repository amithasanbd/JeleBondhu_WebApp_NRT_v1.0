"""TE05 - Fisher Mode accessibility and wording: Bangla-first, large controls, audio, no colour-only meaning, no 'safe' promise."""
import json
import os
import re

import pytest

ROOT = os.environ["JB_ROOT"]
DOCS = os.path.join(ROOT, "docs")
STATES = ["NO_GO", "NO_ADVISORY", "UNKNOWN", "CAUTION", "LOW_POTENTIAL", "FAVOURABLE"]


def _t(*p):
    with open(os.path.join(DOCS, *p), encoding="utf8") as f:
        return f.read()


def _tr(lang):
    return json.loads(_t("translations", f"translations_{lang}.json"))


def test_fisher_page_is_bangla_first_and_mobile_ready():
    h = _t("index.html")
    assert re.search(r'<html[^>]+lang="bn"', h)
    assert 'name="viewport"' in h and 'rel="manifest"' in h
    assert 'class="skip-link"' in h and 'id="main"' in h
    assert 'aria-live="polite"' in h


def test_controls_have_large_touch_targets():
    c = _t("css", "styles.css")
    m = re.search(r"--tap:\s*(\d+)px", c)
    assert m and int(m.group(1)) >= 48, "touch target must be at least 48 px"
    assert ":focus-visible" in c and "prefers-reduced-motion" in c


def test_translation_files_have_identical_keys_and_no_empty_text():
    bn, en = _tr("bn"), _tr("en")
    assert set(bn) == set(en)
    assert all(str(v).strip() for v in bn.values()) and all(str(v).strip() for v in en.values())


def test_all_six_states_have_labels_and_messages_in_both_languages():
    for lang in ("bn", "en"):
        tr = _tr(lang)
        for s in STATES:
            assert f"state.{s}" in tr and f"state.{s}.msg" in tr, (lang, s)


def test_no_state_is_called_safe():
    for lang in ("bn", "en"):
        tr = _tr(lang)
        for s in STATES:
            label = tr[f"state.{s}"].lower()
            assert "safe" not in label and "নিরাপদ" not in label


def test_every_state_has_a_text_label_and_an_icon_not_colour_alone():
    js = _t("js", "fisher.js")
    for s in STATES:
        assert s in js
    assert "icon" in js


def test_audio_and_offline_support_present():
    h = _t("index.html")
    assert 'id="btn-listen"' in h
    assert os.path.exists(os.path.join(DOCS, "js", "audio.js"))
    sw = _t("service-worker.js")
    assert "offline.html" in sw and "CACHE" in sw


def test_demo_banner_exists_and_states_it_is_not_real():
    h = _t("index.html")
    assert 'id="demo-banner"' in h
    assert "DEMO" in _t("translations", "translations_en.json")


def test_pwa_manifest_has_icons_and_bangla_language():
    m = json.loads(_t("manifest.webmanifest"))
    sizes = {i["sizes"] for i in m["icons"]}
    assert {"192x192", "512x512"} <= sizes
    assert m.get("lang") == "bn" and m.get("display") in ("standalone", "fullscreen")


def test_no_secret_or_key_in_frontend_files():
    pat = re.compile(r"(api[_-]?key|password|secret|token)\s*[:=]\s*['\"][A-Za-z0-9_\-]{12,}", re.I)
    for dp, _, fs in os.walk(DOCS):
        for f in fs:
            if f.endswith((".js", ".html", ".json", ".webmanifest", ".css")) and "/data/" not in dp.replace("\\", "/") + "/":
                assert not pat.search(open(os.path.join(dp, f), encoding="utf8").read()), f
