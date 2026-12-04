"""A continuous 24 fps aerial edit with one readable landmark at a time."""

from functools import lru_cache
from io import BytesIO
from itertools import combinations
import subprocess

from PIL import Image, ImageDraw, ImageFont
from overlay_utils import find_cjk_font
from render_checks import BASE, CANDIDATE, DURATION, FPS, SHEET, require, require_capture_pair

MINT = "#9CF3CE"
NAVY = "#102C36"


def safe_point(point, width, height):
    return (
        point
        and point["visible"]
        and 0.09 * width <= point["x"] <= 0.91 * width
        and (0.20 * height <= point["y"] <= 0.70 * height)
    )


def plan_cards(tracks):
    frames = tracks["frames"]
    options = []
    for poi in tracks["pois"]:
        for start in range(9, 23):
            stop = start + 3
            if all(
                safe_point(f["points"].get(poi["id"]), tracks["width"], tracks["height"])
                for f in frames[start * FPS : stop * FPS]
            ):
                options.append((start, stop, poi))
    best, best_score = [], ()
    for count in range(1, min(3, len(tracks["pois"])) + 1):
        for group in combinations(options, count):
            ordered = sorted(group, key=lambda item: item[0])
            if len({p["id"] for _, _, p in ordered}) < count:
                continue
            if any(a[1] >= b[0] for a, b in zip(ordered, ordered[1:])):
                continue
            score = (
                count,
                len({p["category"] for _, _, p in ordered}),
                -sum(p["dist_m"] for _, _, p in ordered),
                -ordered[0][0],
            )
            if score > best_score:
                best, best_score = ordered, score
    require(best, "No landmark stays visible long enough. Adjust the bearing or select other POIs.")
    return best


@lru_cache(maxsize=128)
def font(size):
    return ImageFont.truetype(find_cjk_font(), size)


def label(draw, x, y, text, size, width, color="white"):
    while size > 14 and draw.textlength(text, font=font(size)) > width:
        size -= 1
    require(draw.textlength(text, font=font(size)) <= width, "Shorten the title or contact text.")
    draw.text(
        (x, y), text, font=font(size), fill=color, anchor="lt", stroke_width=1, stroke_fill="#193036"
    )


def decorate(frame, tracks, index, cards, contact, pin_label):
    w, h = frame.size
    t = index / FPS
    prop = tracks["property"]
    pts = tracks["frames"][index]["points"]
    draw = ImageDraw.Draw(frame, "RGBA")
    margin = int(w * 0.055)
    usable = w - 2 * margin
    title = prop.get("title") or prop["matched_address"]
    if t < 27:
        draw.rounded_rectangle((margin, 28, w - margin, 110), radius=15, fill=(10, 30, 39, 214))
        label(draw, margin + 16, 43, title, 34, usable - 32)
        label(draw, margin + 16, 84, "物件位置與周邊生活圈", 17, usable - 32, MINT)
        pin = pts.get("__property__")
        if safe_point(pin, w, h):
            x, y = pin["x"], pin["y"]
            draw.ellipse((x - 9, y - 9, x + 9, y + 9), fill="#ED5948", outline="white", width=3)
            label(draw, min(x + 14, w - 180), y - 8, pin_label, 21, 166)
        for start, stop, poi in cards:
            if start <= t < stop:
                pt = pts[poi["id"]]
                x, y = pt["x"], pt["y"]
                top = int(h * 0.76)
                draw.line((x, y, x, top), fill=MINT, width=3)
                draw.ellipse((x - 7, y - 7, x + 7, y + 7), fill=MINT, outline=NAVY, width=2)
                draw.rounded_rectangle((margin, top, w - margin, top + 85), radius=14, fill=NAVY)
                label(draw, margin + 18, top + 10, poi["name"], 32, usable - 36)
                label(
                    draw,
                    margin + 18,
                    top + 53,
                    f"距本案  ·  直線約 {poi['dist_m']} 公尺",
                    22,
                    usable - 36,
                    MINT,
                )
    else:
        top = int(h * 0.25)
        bottom = min(h - 120, top + 270)
        draw.rounded_rectangle((margin, top, w - margin, bottom), radius=18, fill=(13, 36, 44, 239))
        x = margin + 22
        label(draw, x, top + 20, title, 38, usable - 44)
        address = prop.get("input_address") or prop.get("matched_address", "")
        label(draw, x, top + 78, address, 25, usable - 44)
        label(draw, x, top + 120, "  ·  ".join(p["name"] for _, _, p in cards), 23, usable - 44, MINT)
        if contact:
            label(draw, x, top + 182, contact, 31, usable - 44)


def compose(folder, tracks, capture_proof, contact, pin_label):
    require_capture_pair(folder, capture_proof)
    cards = plan_cards(tracks)
    w, h = tracks["width"], tracks["height"]
    decoder = [
        "ffmpeg",
        "-v",
        "error",
        "-i",
        str(folder / BASE),
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-",
    ]
    encoder = [
        "ffmpeg",
        "-v",
        "error",
        "-nostdin",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{w}x{h}",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-c:v",
        "libx264",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(folder / CANDIDATE),
    ]
    with (
        subprocess.Popen(decoder, stdout=subprocess.PIPE) as dec,
        subprocess.Popen(encoder, stdin=subprocess.PIPE) as enc,
    ):
        try:
            for index in range(FPS * DURATION):
                raw = dec.stdout.read(w * h * 3)
                require(len(raw) == w * h * 3, "Truncated capture.")
                frame = Image.frombytes("RGB", (w, h), raw)
                credits = frame.crop((0, h - 90, w, h))
                decorate(frame, tracks, index, cards, contact, pin_label)
                frame.paste(credits, (0, h - 90))
                enc.stdin.write(frame.tobytes())
        finally:
            dec.stdout.close()
            enc.stdin.close()
        require(dec.wait() == 0 and enc.wait() == 0, "Video encoding failed.")
    # Use encoded frames for the review; this also checks the decoder can open the candidate.
    times = sorted({1, 8, 24, 29, *[a + 1 for a, _, _ in cards]})
    thumbs = []
    for second in times:
        data = subprocess.check_output(
            [
                "ffmpeg",
                "-v",
                "error",
                "-ss",
                str(second),
                "-i",
                str(folder / CANDIDATE),
                "-frames:v",
                "1",
                "-vf",
                "scale=-2:420",
                "-f",
                "image2pipe",
                "-c:v",
                "png",
                "-",
            ]
        )
        thumbs.append(Image.open(BytesIO(data)).convert("RGB"))
    tw, th = thumbs[0].size
    sheet = Image.new("RGB", (tw * 3, (th + 25) * ((len(thumbs) + 2) // 3)), NAVY)
    draw = ImageDraw.Draw(sheet)
    for i, thumb in enumerate(thumbs):
        x, y = (i % 3) * tw, (i // 3) * (th + 25)
        sheet.paste(thumb, (x, y))
        draw.text((x + 7, y + th + 3), f"{times[i]:02}s", fill="white")
    sheet.save(folder / SHEET, quality=92)
    return [{"start": a, "end": b, "poi": p["name"]} for a, b, p in cards]
