"""HERO42 Arabic cut: every visible or spoken word is Arabic (the official logo is the only exception)."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import hero42_ar  # noqa: E402
from studio.model import Project  # noqa: E402

LATIN = re.compile(r"[A-Za-z]")


def _hero():
    return Project.load(ROOT).video("HERO42")


def test_every_shot_has_an_arabic_board_description():
    ids = [s["id"] for s in _hero()["shots"]]
    assert sorted(ids) == sorted(hero42_ar.SHOT_AR)
    for sid, (desc, cam) in hero42_ar.SHOT_AR.items():
        assert not LATIN.search(desc + cam), sid


def test_no_latin_in_vo_overlays_or_subtitles():
    for s in _hero()["shots"]:
        texts = [s.get("vo_ar", ""), s.get("subtitle_ar", "")] + [o["text"] for o in s.get("overlay_ar", [])]
        texts += [g.get("text_ar", "") for g in s.get("edit_graphics", [])]
        for t in texts:
            assert not LATIN.search(t), f"{s['id']}: {t}"
