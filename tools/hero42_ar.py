"""HERO42 — Arabic-only storyboard frames and draft render (no AI footage).

Every visible word is Arabic, set in the approved draft face (Tajawal, a geometric
Arabic sans in the GE SS / 29LT Bukra family of styles) until 29LT Bukra is licensed.
The only Latin letters on screen are inside the official registered logo, used as-is.

Outputs
  docs/hero42/frames/HERO42_NN_<ratio>.png   one storyboard frame per shot, overlays at their peak
  docs/hero42/HERO42_<ratio>_contact.jpg     all 12 frames on one sheet
  output/HERO42/HERO42_<ratio>_AR_DRAFT.mp4  timed draft: plates + real motion graphics + Arabic
                                             overlays (fade in, rise 8px) + logo + VO if present

Usage
  python tools/hero42_ar.py frames            # storyboard frames + contact sheets
  python tools/hero42_ar.py render [--vo DIR] # draft video; DIR holds HERO42_vo_NN.wav per spoken shot
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from studio.model import Project  # noqa: E402

VID = "HERO42"
FONTS = ROOT / "assets" / "brand" / "fonts"
GREEN, GOLD, CREAM = (0x33, 0x65, 0x0C), (0xCB, 0xA4, 0x01), (0xFA, 0xF6, 0xED)
INK = (0x1C, 0x22, 0x16)
AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")

# What the viewer will see in each shot, in Arabic (faithful to plans/videos/HERO42.json "action").
SHOT_AR = {
    "HERO42_01": ("جوال على طاولة القهوة يهتز بلا توقف وينزلق شوي، وتتكدّس على شاشته إشعارات «مكالمة فائتة».",
                  "لقطة علوية قريبة · اقتراب بطيء جدًا · نهار بارد"),
    "HERO42_02": ("فيصل جالس على الجلسة الأرضية يكتب في جواله، ثم يرفع حاجبه بضيق هادئ.",
                  "من فوق الكتف · حركة بطيئة من الكتف إلى الوجه · إضاءة جانبية باردة"),
    "HERO42_03": ("يده تمسك الجوال وإبهامه يمرّر صورة استراحة مثالية، وانعكاس دافئ على الشاشة.",
                  "لقطة قريبة عمودية · ثابتة مع حركة يد طبيعية"),
    "HERO42_04": ("فيصل واقف عند بوابة حديد، ينزّل جواله ببطء وعلى وجهه خيبة أمل.",
                  "قطع مطابق من صورة الجوال · كاميرا محمولة خفيفة · نهار رمادي"),
    "HERO42_05": ("إبهامه متردد فوق زر «تحويل» في الجوال، يتوقف ويرتجف شوي. كمّ الثوب الأبيض وساعة فضية.",
                  "لقطة قريبة جدًا · كاميرا ثابتة · ضوء بارد مع حافة برتقالية"),
    "HERO42_06": ("شاشة سوداء، وخط زيتوني متعرّج يرسم نفسه ثم يستقيم ويتوهّج.", "موشن جرافيك · صمت تام ثم تدخل الموسيقى"),
    "HERO42_07": ("فيصل مرتاح على الجلسة يعبّي نموذج طلب قصير في جواله بهدوء، ثم لقطة جانبية للجوال.",
                  "حركة جانبية بطيئة · ضوء العصر الذهبي · تسجيل شاشة حقيقي لنموذج الطلب"),
    "HERO42_08": ("جواله يهتز اهتزازة وحدة خفيفة، يرد بهدوء ويهز راسه وهو يسمع.",
                  "لقطة متوسطة قريبة · اقتراب بطيء · بدون نغمة رنين"),
    "HERO42_09": ("ضيافة سعودية تكتمل على طاولة منخفضة: دلال بلمسات ذهبية، فناجيل، تمر في صحن نحاسي، وصحن رز ولحم.",
                  "لقطة علوية · انزلاق بطيء · ضوء فوانيس دافئ"),
    "HERO42_10": ("فيصل يوقّع عقدًا مطبوعًا على طاولة خشبية، ثم يرفع عينه بابتسامة ارتياح خفيفة.",
                  "لقطة قريبة · من القلم إلى الوجه · نص العقد غير مقروء"),
    "HERO42_11": ("فيصل يستقبل ضيوفه عند المدخل، يصافحهم ويصب القهوة من الدلة، والكل يضحك بعفوية.",
                  "تتبّع سلس ينتهي بلقطة واسعة · وقت الغروب · فوانيس دافئة"),
    "HERO42_12": ("خلفية زيتونية بلمعة ضوء هادئة، ويظهر الشعار الرسمي بتلاشٍ هادئ.", "موشن جرافيك"),
}


def font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / f"Tajawal-{weight}.ttf"), size, layout_engine=ImageFont.Layout.RAQM)


def ar_num(x) -> str:
    s = f"{x:g}" if isinstance(x, float) else str(x)
    return s.translate(AR_DIGITS)


def wrap(draw, text, f, max_w):
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if draw.textlength(trial, font=f, direction="rtl") <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    return lines + ([cur] if cur else [])


def draw_center_lines(draw, lines, f, cx, y, fill, gap=1.35):
    lh = int(f.size * gap)
    for i, ln in enumerate(lines):
        tw = draw.textlength(ln, font=f, direction="rtl")
        draw.text((cx - tw / 2, y + i * lh), ln, font=f, fill=fill, direction="rtl")
    return y + lh * len(lines)


def gradient(w, h, top, bottom):
    g = Image.linear_gradient("L").resize((w, h))
    return Image.composite(Image.new("RGB", (w, h), bottom), Image.new("RGB", (w, h), top), g)


def mood(shot) -> tuple[tuple, tuple]:
    if "CHAOS" in shot.get("scene", ""):
        return (0x3A, 0x3F, 0x43), (0x17, 0x1A, 0x1C)
    return (0x3B, 0x4A, 0x22), (0x16, 0x1E, 0x0E)


# ----------------------------------------------------------------- plates (background, no overlays)
def plate(project: Project, shot: dict, idx: int, n: int, w: int, h: int) -> Image.Image:
    """Board plate for a live-action shot: what will be filmed, in Arabic, plus shot number and timing."""
    vertical = h > w
    s = min(w, h)
    img = gradient(w, h, *mood(shot))
    d = ImageDraw.Draw(img, "RGBA")
    # viewfinder corner marks
    m, L, lw = int(s * 0.06), int(s * 0.07), max(3, s // 360)
    for (x, y, dx, dy) in ((m, m, 1, 1), (w - m, m, -1, 1), (m, h - m, 1, -1), (w - m, h - m, -1, -1)):
        d.line([(x, y), (x + dx * L, y)], fill=CREAM + (140,), width=lw)
        d.line([(x, y), (x, y + dy * L)], fill=CREAM + (140,), width=lw)
    # shot chip (top right = start of an RTL line) and draft mark (top left)
    chip_f = font("Bold", int(s * 0.034))
    chip = f"لقطة {ar_num(idx)} من {ar_num(n)}  ·  الثانية {ar_num(shot['start_s'])} إلى {ar_num(shot['end_s'])}"
    tw = d.textlength(chip, font=chip_f, direction="rtl")
    px, py = int(s * 0.022), int(s * 0.012)
    top = int(h * 0.13) if vertical else m + L // 3
    x1 = w - m - L // 3
    d.rounded_rectangle([x1 - tw - 2 * px, top, x1, top + chip_f.size + 2 * py + 6], radius=chip_f.size,
                        fill=(0, 0, 0, 110))
    d.text((x1 - px - tw, top + py), chip, font=chip_f, fill=CREAM, direction="rtl")
    draft_f = font("Bold", int(s * 0.03))
    d.text((m + L // 3 + px, top + py), "مسودة للمراجعة", font=draft_f, fill=GOLD, direction="rtl")
    # description + camera note
    desc, cam = SHOT_AR[shot["id"]]
    desc_f, cam_f = font("Medium", int(s * (0.05 if vertical else 0.046))), font("Regular", int(s * 0.032))
    max_w = w * (0.80 if vertical else 0.66)
    lines = wrap(d, desc, desc_f, max_w)
    y = int(h * (0.27 if vertical else 0.22))
    y = draw_center_lines(d, lines, desc_f, w / 2, y, CREAM)
    d.line([(w / 2 - s * 0.06, y + s * 0.02), (w / 2 + s * 0.06, y + s * 0.02)], fill=GOLD, width=lw)
    draw_center_lines(d, wrap(d, cam, cam_f, max_w), cam_f, w / 2, y + s * 0.045, CREAM + (175,))
    return img


def graphics_still(project: Project, idx: int, ratio: str, at: float) -> Image.Image:
    clip, _ = project.source_clip(VID, idx, ratio)
    if not clip.exists():
        from studio import graphics
        graphics.build_for_video(project, VID)
    if ratio == "9x16":
        clip = ROOT / "assets" / "clips" / f"{VID}_{idx:02d}.mp4"
    tmp = ROOT / "output" / VID / f"_still_{idx:02d}_{ratio}.png"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{at:.2f}", "-i", str(clip), "-frames:v", "1",
                    str(tmp)], check=True)
    return Image.open(tmp).convert("RGB")


# ----------------------------------------------------------------- overlays (transparent layers)
def overlay_layer(ov: dict, w: int, h: int, safe: dict) -> tuple[Image.Image, int, int]:
    """One Arabic overlay as a tight RGBA image, and where its top-left goes on a w×h frame."""
    s = min(w, h)
    vertical = h > w
    kind, style = ov.get("kind", ""), ov.get("style", "headline")
    lines = ov["text"].split("\n")
    if kind == "chat_bubble":
        f = font("Bold", int(s * 0.055))
        fill_bg, fill_txt = (255, 255, 255, 245), INK
    elif style == "cta":
        f = font("ExtraBold", int(s * 0.052))
        fill_bg, fill_txt = CREAM + (255,), GREEN
    else:
        f = font("ExtraBold", int(s * (0.074 if vertical else 0.068)))
        fill_bg, fill_txt = GREEN + (235,), CREAM
    sub_f = font("Bold", int(f.size * 0.62))
    tmp = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    fonts = [f] + [sub_f] * (len(lines) - 1)
    widths = [tmp.textlength(ln, font=ft, direction="rtl") for ln, ft in zip(lines, fonts)]
    heights = [int(ft.size * 1.32) for ft in fonts]
    px, py = int(f.size * 0.55), int(f.size * 0.28)
    bw, bh = int(max(widths) + 2 * px), int(sum(heights) + 2 * py)
    pad = int(s * 0.02)
    lay = Image.new("RGBA", (bw + 2 * pad, bh + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("RGBA", lay.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([pad, pad + 6, pad + bw, pad + bh + 6], radius=int(f.size * 0.45),
                                         fill=(0, 0, 0, 120))
    lay.alpha_composite(sh.filter(ImageFilter.GaussianBlur(pad / 2.5)))
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle([pad, pad, pad + bw, pad + bh], radius=int(f.size * 0.45), fill=fill_bg)
    if kind == "chat_bubble":   # small tail on the right: a received message in an RTL chat
        d.polygon([(pad + bw - f.size * 0.5, pad + bh), (pad + bw, pad + bh + f.size * 0.35),
                   (pad + bw - f.size * 0.1, pad + bh - f.size * 0.4)], fill=fill_bg)
    y = pad + py
    for ln, ft, tw, lh in zip(lines, fonts, widths, heights):
        d.text((pad + (bw - tw) / 2, y + (lh - ft.size * 1.2) / 2), ln, font=ft, fill=fill_txt, direction="rtl")
        y += lh
    pos = ov.get("position", "lower_third")
    x = (w - lay.width) // 2
    if pos == "center":
        y0 = int(h * (0.62 if vertical else 0.60))
        if kind == "chat_bubble" and "كلّمني" in ov["text"]:
            y0 += int(lay.height * 0.95)
            x = (w - lay.width) // 2 - int(s * 0.08)
        elif kind == "chat_bubble":
            x = (w - lay.width) // 2 + int(s * 0.08)
    elif pos == "bottom":
        y0 = h - safe["bottom"] - lay.height
    else:  # lower_third
        y0 = int(h * (0.66 if vertical else 0.70)) - lay.height // 2
        if not vertical:
            y0 = min(y0, h - safe["bottom"] - lay.height - int(h * 0.08))
    return lay, x, y0


def end_card_positions(ov, lay, w, h, safe):
    """End card: tagline under the logo, CTA under the tagline."""
    vertical = h > w
    if ov.get("style") == "cta":
        return (w - lay.width) // 2, int(h * (0.72 if vertical else 0.80))
    return (w - lay.width) // 2, int(h * (0.61 if vertical else 0.66))


def logo_layer(project: Project, w: int, h: int) -> tuple[Image.Image, int, int]:
    brand = project.campaign["brand"]
    logo = Image.open(ROOT / brand["logo_dark_bg_path"]).convert("RGBA")
    vertical = h > w
    lw = int(w * (0.52 if vertical else 0.24))
    logo = logo.resize((lw, int(lw * logo.height / logo.width)), Image.LANCZOS)
    top = int(h * (0.24 if vertical else 0.12))
    return logo, (w - lw) // 2, top


def name_layer(w: int, h: int) -> Image.Image:
    """Arabic brand name under the logo, so the end card reads in Arabic too."""
    s = min(w, h)
    f = font("Bold", int(s * 0.045))
    tmp = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    tw = tmp.textlength("سيزون فينيو", font=f, direction="rtl")
    lay = Image.new("RGBA", (int(tw + 20), int(f.size * 1.5)), (0, 0, 0, 0))
    ImageDraw.Draw(lay).text((10, 0), "سيزون فينيو", font=f, fill=CREAM, direction="rtl")
    return lay


# ----------------------------------------------------------------- outputs
def frames(project: Project, ratios=("16x9", "9x16")) -> list[Path]:
    video = project.video(VID)
    shots = video["shots"]
    out_dir = ROOT / "docs" / "hero42" / "frames"
    out_dir.mkdir(parents=True, exist_ok=True)
    made = []
    for ratio in ratios:
        w, h = project.campaign["output_targets"][ratio]
        safe = project.campaign["safe_area_px"][ratio]
        thumbs = []
        for i, shot in enumerate(shots, start=1):
            mode = shot.get("generation", {}).get("mode")
            dur = shot["end_s"] - shot["start_s"]
            if mode == "graphics":
                img = graphics_still(project, i, ratio, dur * 0.92)
            else:
                img = plate(project, shot, i, len(shots), w, h)
            img = img.convert("RGBA")
            if shot["id"] == "HERO42_12":
                logo, lx, ly = logo_layer(project, w, h)
                img.alpha_composite(logo, (lx, ly))
                nm = name_layer(w, h)
                img.alpha_composite(nm, ((w - nm.width) // 2, ly + logo.height + int(min(w, h) * 0.01)))
            for ov in shot.get("overlay_ar", []):
                lay, x, y = overlay_layer(ov, w, h, safe)
                if shot["id"] == "HERO42_12":
                    x, y = end_card_positions(ov, lay, w, h, safe)
                img.alpha_composite(lay, (x, y))
            p = out_dir / f"{shot['id']}_{ratio}.png"
            img.convert("RGB").save(p)
            made.append(p)
            thumbs.append(img.convert("RGB"))
        made.append(contact_sheet(thumbs, ratio))
    return made


def contact_sheet(thumbs, ratio) -> Path:
    cols = 4 if ratio == "16x9" else 6
    tw = 640 if ratio == "16x9" else 360
    th = int(tw * thumbs[0].height / thumbs[0].width)
    g = 16
    rows = (len(thumbs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (tw + g) + g, rows * (th + g) + g), (12, 14, 10))
    for k, t in enumerate(thumbs):
        c = cols - 1 - (k % cols)       # right-to-left reading order
        sheet.paste(t.resize((tw, th), Image.LANCZOS), (g + c * (tw + g), g + (k // cols) * (th + g)))
    p = ROOT / "docs" / "hero42" / f"HERO42_{ratio}_contact.jpg"
    sheet.save(p, quality=88)
    return p


def render(project: Project, ratio: str, vo_dir: Path | None) -> Path:
    video = project.video(VID)
    shots = video["shots"]
    fps = int(video.get("fps", 24))
    w, h = project.campaign["output_targets"][ratio]
    safe = project.campaign["safe_area_px"][ratio]
    work = ROOT / "output" / VID / f"ar_{ratio}"
    work.mkdir(parents=True, exist_ok=True)
    inputs, chain, labels = [], [], []
    k = 0
    for i, shot in enumerate(shots, start=1):
        dur = shot["end_s"] - shot["start_s"]
        if shot.get("generation", {}).get("mode") == "graphics":
            clip = project.source_clip(VID, i, ratio)[0]
            if ratio == "9x16":
                clip = ROOT / "assets" / "clips" / f"{VID}_{i:02d}.mp4"
            if not clip.exists():
                from studio import graphics
                graphics.build_for_video(project, VID)
            inputs += ["-i", str(clip)]
            chain.append(f"[{k}:v]trim=duration={dur},setpts=PTS-STARTPTS,fps={fps},scale={w}:{h},setsar=1[p{i}]")
        else:
            p = work / f"plate_{i:02d}.png"
            plate(project, shot, i, len(shots), w, h).save(p)
            inputs += ["-loop", "1", "-framerate", str(fps), "-t", str(dur), "-i", str(p)]
            # slow push-in so the board breathes like a shot
            chain.append(f"[{k}:v]scale={int(w*1.04)}:-1,zoompan=z='1+0.03*on/{int(dur*fps)}':d=1:s={w}x{h}:fps={fps},"
                         f"setsar=1,format=yuv420p[p{i}]")
        labels.append(f"[p{i}]")
        k += 1
    chain.append("".join(labels) + f"concat=n={len(shots)}:v=1:a=0,format=rgba[base]")
    last = "base"
    layers = []
    for shot in shots:
        if shot["id"] == "HERO42_12":
            logo, lx, ly = logo_layer(project, w, h)
            c = shot["logo"]
            layers.append((logo, lx, ly, c["start_s"], c["end_s"], c["fade_s"], False))
            nm = name_layer(w, h)
            layers.append((nm, (w - nm.width) // 2, ly + logo.height + int(min(w, h) * 0.01),
                           c["start_s"] + 0.3, c["end_s"], c["fade_s"], False))
        for ov in shot.get("overlay_ar", []):
            lay, x, y = overlay_layer(ov, w, h, safe)
            if shot["id"] == "HERO42_12":
                x, y = end_card_positions(ov, lay, w, h, safe)
            layers.append((lay, x, y, ov["start_s"], ov["end_s"], 0.25, True))
    for j, (lay, x, y, st, en, fd, rise) in enumerate(layers):
        p = work / f"layer_{j:02d}.png"
        lay.save(p)
        inputs += ["-loop", "1", "-framerate", str(fps), "-t", f"{en:.3f}", "-i", str(p)]
        out_fade = f",fade=t=out:st={en-0.2:.3f}:d=0.2:alpha=1" if en < video["duration_s"] - 0.05 else ""
        chain.append(f"[{k}:v]format=rgba,fade=t=in:st={st:.3f}:d={fd}:alpha=1{out_fade}[l{j}]")
        ypos = f"{y}+8*max(0\\,1-(t-{st:.3f})/0.25)" if rise else str(y)
        chain.append(f"[{last}][l{j}]overlay=x={x}:y='{ypos}':enable='between(t,{st:.3f},{en:.3f})'[o{j}]")
        last = f"o{j}"
        k += 1
    # audio: per-shot VO takes placed at vo_start_s, else silence
    amix = []
    if vo_dir:
        for i, shot in enumerate(shots, start=1):
            f = vo_dir / f"{VID}_vo_{i:02d}.wav"
            if shot.get("vo_ar") and f.exists():
                inputs += ["-i", str(f)]
                ms = int(shot["vo_start_s"] * 1000)
                chain.append(f"[{k}:a]aresample=48000,adelay={ms}|{ms}[a{i}]")
                amix.append(f"[a{i}]")
                k += 1
    total = video["duration_s"]
    if amix:
        chain.append("".join(amix) + f"amix=inputs={len(amix)}:normalize=0,apad,atrim=0:{total}[aout]")
        amap = ["-map", "[aout]"]
    else:
        inputs += ["-f", "lavfi", "-t", str(total), "-i", "anullsrc=r=48000:cl=stereo"]
        amap = ["-map", f"{k}:a"]
    chain.append(f"[{last}]format=yuv420p[vout]")
    out = ROOT / "output" / VID / f"{VID}_{ratio}_AR_DRAFT.mp4"
    script = work / "filter.txt"
    script.write_text(";\n".join(chain))
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *inputs, "-filter_complex_script", str(script),
           "-map", "[vout]", *amap, "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-r", str(fps),
           "-c:a", "aac", "-b:a", "160k", "-t", str(total), "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["frames", "render"])
    ap.add_argument("--ratio", nargs="+", default=["16x9", "9x16"])
    ap.add_argument("--vo", type=Path, default=None, help="folder with HERO42_vo_NN.wav per spoken shot")
    a = ap.parse_args(argv)
    project = Project.load(ROOT)
    if a.cmd == "frames":
        for p in frames(project, a.ratio):
            print(p.relative_to(ROOT))
    else:
        for r in a.ratio:
            print(render(project, r, a.vo).relative_to(ROOT))


if __name__ == "__main__":
    main()
