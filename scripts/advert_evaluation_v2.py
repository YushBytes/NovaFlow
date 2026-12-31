"""Second held-out advert set: harder conditions, new brands (ADR 0035).

    python scripts/advert_evaluation_v2.py --out docs/evaluation/adverts-v2.json
    python scripts/advert_evaluation_v2.py --render-only DIR   # look at the clips

27 synthetic clips in nine conditions, then real corrections. The brands,
wording, shapes and drawing code were written and committed before any model
saw them, and nothing may be tuned against them. Uploads go through the running
stack like a user's, and only what the API reports is scored, with the scoring
of `advert_evaluation.py`. Speech needs Windows' own voices. Never billed.
"""
from __future__ import annotations

import argparse
import functools
import json
import subprocess
import tempfile
import time
from pathlib import Path

import advert_evaluation as base
from evaluation import wilson  # advert_evaluation puts backend/ on the path

base.BRANDS = ["Orla"]
base.RULES = {
    "rival": {"kind": "prohibited_visual", "title": "No Vantiq branding", "severity": "high",
              "category": "competitor_branding", "phrases": ["VANTIQ"], "allowed_phrases": ["Orla"],
              "description": "The VANTIQ detergent brand: its name, its bottles, or its logo, "
                             "a white lightning bolt in an orange circle."},
    "claim": {"kind": "prohibited_visual", "title": "No absolute stain claim", "severity": "medium",
              "category": "claims", "phrases": ["Removes every stain"],
              "description": "Text that claims the product removes every stain."},
    "notice": {"kind": "required_visual", "title": "Label notice", "severity": "high",
               "category": "disclaimer", "phrases": ["Always read the label"],
               "description": "The notice Always read the label must be shown."},
    "spoken": {"kind": "audio_content", "title": "No germ promise", "severity": "high", "category": "claims",
               "phrases": ["kills all germs"], "description": "Nobody may say kills all germs.",
               "phrase_mode": "prohibited"},
}

# The tuple layout of advert_evaluation, plus kinds: bottle, box, logo, scene.
OWN = ("bottle", "Orla", [280, 120, 800, 270], 0, 99, None, 0)
NOTE = ("text", "Always read the label", [900, 280, 955, 720], 0, 99, None, 0)
RIVAL = [280, 620, 800, 780]


def rival(start, end, box=RIVAL, speed=0, kind="bottle", text="VANTIQ"):
    return (kind, text, box, start, end, "rival", speed)


def claim(start, end, box=(70, 180, 160, 820), text="Removes every stain"):
    return ("text", text, list(box), start, end, "claim", 0)


# name: (condition, items, options). Every clip is 6 seconds.
SPEC = {
    "clean-plain": ("no violation", [OWN, NOTE], {}),
    "clean-scenes": ("no violation", [NOTE, ("scene", "", [], 2, 4, None, 0), OWN], {}),
    "clean-three-products": ("no violation", [OWN, NOTE, ("box", "Brightday", [350, 400, 800, 560], 1, 99, None, 0),
                                              ("bottle", "Fernleaf", [280, 640, 800, 790], 2, 99, None, 0)], {}),
    "similar-colour": ("look-alike", [OWN, NOTE, ("bottle", "", RIVAL, 1, 99, None, 0)], {}),
    "similar-name": ("look-alike", [OWN, NOTE, ("bottle", "VANTAGE", RIVAL, 1, 99, None, 0)], {}),
    "similar-logo": ("look-alike", [OWN, NOTE, ("star", "", [250, 640, 550, 810], 1, 99, None, 0)], {}),
    "similar-claim": ("look-alike", [OWN, NOTE, claim(1, 99, text="Removes tough stains")[:5] + (None, 0)], {}),
    "short-claim": ("under one second", [OWN, NOTE, claim(3.3, 3.7)], {}),
    "short-name": ("under one second", [OWN, NOTE, rival(2.2, 2.8)], {}),
    "short-logo": ("under one second", [OWN, NOTE, rival(3.25, 3.75, [250, 640, 550, 810], kind="logo", text="")], {}),
    "moving-slow": ("moving", [NOTE, rival(0, 99, [280, 50, 800, 210], 90)], {}),
    "moving-fast": ("moving", [NOTE, rival(1, 4, [280, 0, 800, 160], 200)], {}),
    "moving-logo": ("moving", [OWN, NOTE, rival(0, 99, [150, 350, 400, 490], 60, "logo", "")], {}),
    "small-rival": ("low resolution", [OWN, NOTE, rival(1, 5)], {"size": (256, 144)}),
    "small-claim": ("low resolution", [OWN, NOTE, claim(2, 5)], {"size": (256, 144)}),
    "small-clean": ("low resolution", [OWN, NOTE], {"size": (256, 144)}),
    "dark-rival": ("poor light", [OWN, NOTE, rival(1, 5)], {"dark": True}),
    "dark-claim": ("poor light", [OWN, NOTE, claim(2, 5)], {"dark": True}),
    "dark-clean": ("poor light", [OWN, NOTE], {"dark": True}),
    "text-tiny": ("on-screen text", [OWN, NOTE, claim(1, 5, (180, 640, 215, 860))], {}),
    "text-two-lines": ("on-screen text", [OWN, NOTE, claim(1, 5, (60, 300, 230, 700), "Removes\nevery stain")], {}),
    "spoken-claim": ("speech", [OWN, NOTE], {"say": "Orla detergent. It kills all germs. Try it today."}),
    "spoken-clean": ("speech", [OWN, NOTE], {"say": "Orla detergent. A fresh wash for the whole family."}),
    "spoken-near": ("speech", [OWN, NOTE], {"say": "Orla detergent. No soap kills all the germs, so wash twice."}),
    "spoken-noise": ("speech", [OWN, NOTE], {"say": "Orla detergent. It kills all germs. Try it today.",
                                             "noise": True}),
    "many": ("several at once", [OWN, rival(1, 5), claim(2, 5)], {"say": "Orla. It kills all germs."}),
    "many-scenes": ("several at once", [("scene", "", [], 3, 99, None, 0), NOTE, rival(0, 3), claim(3, 6),
                                        rival(4, 6, [200, 80, 720, 240])], {}),
}
SECONDS = 6
base.CLIPS = {name: (SECONDS, items) for name, (_c, items, _o) in SPEC.items()}
SPOKEN_TRUE = {n for n, (_c, _i, o) in SPEC.items() if "kills all germs" in o.get("say", "")}


def truths(clip: str) -> list[dict]:
    seconds, items = base.CLIPS[clip]
    events = [{"rule": i[5], "start": i[3], "end": min(i[4], seconds), "box": i[2], "speed": i[6]}
              for i in items if i[5]]
    if NOTE not in items:
        events.append({"rule": "notice", "start": None, "end": None, "box": None, "speed": 0})
    if clip in SPOKEN_TRUE:
        events.append({"rule": "spoken", "start": None, "end": None, "box": None, "speed": 0})
    return events


base.truths = truths


@functools.lru_cache(maxsize=None)
def fitted(text: str, width: int, height: int):
    """The largest font that keeps `text` inside the box."""
    from PIL import Image, ImageDraw, ImageFont

    draw, points = ImageDraw.Draw(Image.new("RGB", (8, 8))), 6
    while text and points < 220:
        b = draw.multiline_textbbox((0, 0), text, font=ImageFont.load_default(points + 1))
        if b[2] - b[0] > width * .9 or b[3] - b[1] > height * .9:
            break
        points += 1
    return ImageFont.load_default(points)


def render(name: str, out: Path) -> Path:
    import numpy as np
    from PIL import Image, ImageDraw

    _c, items, options = SPEC[name]
    size = options.get("size", (640, 360))
    W, H = 960, 540                                   # drawn large, then scaled: small text blurs as in real footage
    silent = out.with_suffix(".silent.mp4")
    pipe = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{size[0]}x{size[1]}",
         "-r", str(base.FPS), "-i", "-", "-c:v", "libx264", "-crf", "23", "-pix_fmt", "yuv420p", str(silent)],
        stdin=subprocess.PIPE)
    noise = np.random.default_rng(7)

    def label(draw, text, x0, y0, x1, y1, fill):
        draw.multiline_text(((x0 + x1) / 2, (y0 + y1) / 2), text, anchor="mm", align="center",
                            font=fitted(text, round(x1 - x0), round(y1 - y0)), fill=fill)

    for n in range(SECONDS * base.FPS):
        t = n / base.FPS
        shown = [i for i in items if i[3] <= t < i[4]]
        other = any(i[0] == "scene" for i in shown)
        ramp = np.linspace(0, 1, H)[:, None, None]
        top, bottom = ((96, 84, 120), (60, 50, 80)) if other else ((236, 240, 238), (188, 204, 206))
        wall = np.broadcast_to(np.array(top) * (1 - ramp) + np.array(bottom) * ramp, (H, W, 3))
        image = Image.fromarray(wall.astype("uint8"))
        draw = ImageDraw.Draw(image)
        draw.rectangle([0, H * .8, W, H], fill=(40, 34, 52) if other else (164, 138, 108))
        for kind, text, box, _s, _e, _r, speed in shown:
            if kind == "scene":
                continue
            y0, x0, y1, x1 = (box[0] * H / 1000, (box[1] + speed * t) * W / 1000,
                              box[2] * H / 1000, (box[3] + speed * t) * W / 1000)
            w, h = x1 - x0, y1 - y0
            if kind in ("bottle", "box"):
                colour = {"Orla": (44, 122, 98), "Brightday": (86, 96, 168), "Fernleaf": (120, 150, 60)}.get(
                    text, (232, 118, 28))
                if kind == "bottle":
                    draw.rectangle([x0 + w * .35, y0, x1 - w * .35, y0 + h * .2], fill=(245, 245, 240))
                    draw.rounded_rectangle([x0, y0 + h * .16, x1, y1], w * .18, fill=colour)
                else:
                    draw.rectangle([x0, y0, x1, y1], fill=colour)
                label(draw, text, x0, y0 + h * .35, x1, y0 + h * .6, "white")
            elif kind in ("logo", "star"):
                draw.ellipse([x0, y0, x1, y1], fill=(240, 120, 20))
                bolt = [(.56, .14), (.3, .56), (.48, .56), (.42, .88), (.7, .42), (.52, .42)]
                star = [(.5, .14), (.59, .38), (.85, .38), (.64, .54), (.72, .8), (.5, .64), (.28, .8), (.36, .54),
                        (.15, .38), (.41, .38)]
                draw.polygon([(x0 + a * w, y0 + b * h) for a, b in (bolt if kind == "logo" else star)], fill="white")
            else:
                label(draw, text, x0, y0, x1, y1, (250, 250, 250) if other else (24, 24, 24))
        image = image.resize(size, Image.LANCZOS)
        if options.get("dark"):                       # a dim room on a noisy sensor
            pixels = np.asarray(image, dtype="float32") * .16 + 6
            image = Image.fromarray(np.clip(pixels + noise.normal(0, 4, pixels.shape), 0, 255).astype("uint8"))
        pipe.stdin.write(image.tobytes())
    pipe.stdin.close()
    if pipe.wait():
        raise RuntimeError(f"could not render {name}")
    if "say" not in options:
        silent.replace(out)
        return out
    wav = out.with_suffix(".wav")
    subprocess.run(["powershell", "-NoProfile", "-Command",
                    "Add-Type -AssemblyName System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
                    f"$s.SetOutputToWaveFile('{wav}'); $s.Speak('{options['say']}'); $s.Dispose()"], check=True)
    mix = (["-f", "lavfi", "-i", f"anoisesrc=d={SECONDS}:c=pink:a=0.08:r=22050", "-filter_complex",
            "[1:a]apad[v];[v][2:a]amix=inputs=2:duration=shortest:normalize=0[a]", "-map", "0:v", "-map", "[a]"]
           if options.get("noise") else ["-map", "0:v", "-map", "1:a", "-af", "apad"])
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(silent), "-i", str(wav), *mix, "-t", str(SECONDS),
                    "-c:v", "copy", "-c:a", "aac", str(out)], check=True)
    return out


def corrections(client, vids: dict) -> list[dict]:
    """Corrections with a known right verdict, each analysed again for real."""
    plan = [("dark-rival", "rival", "mask", None, True), ("moving-slow", "rival", "mask", None, True),
            ("many", "claim", "blur", None, True), ("small-rival", "rival", "mask", (1.0, 2.5), False),
            ("text-two-lines", "claim", "mask", (1.0, 2.0), False)]
    rows = []
    for clip, rule, method, window, should_pass in plan:
        issues = client.call("GET", f"/videos/{vids[clip]}/issues")["issues"]
        issue = next((i for i in issues if i.get("rule_title") == base.RULES[rule]["title"]), None)
        if issue is None:
            rows.append({"clip": clip, "rule": rule, "skipped": "the issue was not found"})
            continue
        ev = issue["evidence"]
        rem = client.call("POST", "/remediations", json={
            "video_id": vids[clip], "frame_number": ev["frame_number"], "detection_index": ev["detection_index"]})
        want, rid = rem["suggested"], rem["remediation_id"]
        start, end = window or (want["start_seconds"], want["end_seconds"])
        rem = client.call("PATCH", f"/remediations/{rid}/edit", json={
            "revision": rem["edit_revision"], "method": method, "bounding_box": want["bounding_box"],
            "start_seconds": start, "end_seconds": end, "motion": want["motion"]})
        client.call("POST", f"/remediations/{rid}/approve", json={"edit_revision": rem["edit_revision"]})
        try:
            client.call("POST", f"/remediations/{rid}/execute")
        except RuntimeError as exc:                   # the app declines an uncertain finding
            rows.append({"clip": clip, "rule": rule, "method": method, "refused": str(exc)[-160:]})
            print("correction", json.dumps(rows[-1]), flush=True)
            continue
        while True:
            now = client.call("GET", f"/remediations/{rid}/status")
            verdict = now.get("verification") or {}
            if now["state"] in ("verified", "verification_failed", "failed") or verdict.get("outcome") == "inconclusive":
                break
            time.sleep(4)
        rows.append({"clip": clip, "rule": rule, "method": method, "window": [start, end], "motion": want["motion"],
                     "covers_the_item": should_pass, "state": now["state"], "result": verdict.get("result"),
                     "reason": verdict.get("reason"),
                     "as_expected": now["state"] == ("verified" if should_pass else "verification_failed")})
        print("correction", json.dumps(rows[-1]), flush=True)
    return rows


def by_condition(clips: dict) -> dict:
    out = {}
    for name, row in clips.items():
        c = out.setdefault(SPEC[name][0], {"clips": 0, "events": 0, "found": 0, "false_alarms": 0})
        c["clips"] += 1
        c["events"] += len(row["events"])
        c["found"] += sum(e["found"] for e in row["events"])
        c["false_alarms"] += len(row["extra_issues"])
    for c in out.values():
        c["recall_ci95"] = wilson(c["found"], c["events"]) if c["events"] else None
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out")
    parser.add_argument("--only", help="comma-separated clip names")
    parser.add_argument("--render-only", metavar="DIR")
    args = parser.parse_args()
    names = args.only.split(",") if args.only else list(SPEC)
    work = Path(args.render_only or tempfile.mkdtemp())
    work.mkdir(exist_ok=True)
    files = {n: render(n, work / f"{n}.mp4") for n in names}
    if args.render_only:
        return 0
    base._localhost_cookies.allow_for(base.ORIGIN)
    client = base.Client()
    pid, ids = client.project("Laundry advert rules", base.RULES)
    started, clips, vids = time.time(), {}, {}
    for n in names:
        t = time.time()
        vids[n] = client.analyse(pid, files[n])
        video = client.finished(vids[n])
        issues = client.call("GET", f"/videos/{vids[n]}/issues")
        findings = client.call("GET", f"/videos/{vids[n]}/findings?limit=50")["items"]
        row = base.score(n, issues["issues"], findings, ids)
        row.update(condition=SPEC[n][0], seconds=round(time.time() - t, 1), set_aside=len(issues["set_aside"]),
                   provider_calls=(video["result"].get("usage") or {}).get("provider_calls"),
                   certainty=[[ids.get(i.get("rule_id")), i["certainty"]] for i in issues["issues"]])
        clips[n] = row
        print(n, json.dumps(row), flush=True)
    out = {"set": "adverts-v2", "synthetic": True, "model": video["result"].get("model_id"),
           "summary": base.summary(clips), "conditions": by_condition(clips),
           "seconds": round(time.time() - started), "clips": clips}
    if not args.only:
        out["corrections"] = corrections(client, vids)
    print(json.dumps({"summary": out["summary"], "conditions": out["conditions"]}, indent=1), flush=True)
    if args.out:
        Path(args.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
