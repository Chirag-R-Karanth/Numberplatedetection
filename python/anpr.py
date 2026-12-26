"""Classical single-row plate recognition. No network or OCR model required."""
from __future__ import annotations

import argparse
import csv
import json
import re
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parents[1]
GLYPH_H, GLYPH_W = 24, 16
FORMAT = re.compile(r"[A-Z]{2}[0-9]{2}[A-Z]{1,3}[0-9]{4}")


def stretch(gray: np.ndarray) -> np.ndarray:
    lo, hi = np.percentile(gray, [1, 99])
    if hi - lo < 8 / 255:
        return np.zeros_like(gray)
    return np.clip((gray - lo) / (hi - lo), 0, 1)


def otsu(gray: np.ndarray) -> float:
    hist, _ = np.histogram(gray, bins=256, range=(0, 1))
    p = hist / max(hist.sum(), 1)
    w = np.cumsum(p)
    m = np.cumsum(p * np.arange(256))
    between = (m[-1] * w - m) ** 2 / np.maximum(w * (1 - w), 1e-12)
    return int(np.argmax(between)) / 255


def normalize(mask: np.ndarray) -> np.ndarray:
    ys, xs = np.nonzero(mask)
    if not len(xs):
        raise ValueError("empty glyph")
    crop = mask[ys.min():ys.max()+1, xs.min():xs.max()+1]
    y = np.minimum((np.arange(GLYPH_H) + .5) * crop.shape[0] / GLYPH_H,
                   crop.shape[0]-1).astype(int)
    x = np.minimum((np.arange(GLYPH_W) + .5) * crop.shape[1] / GLYPH_W,
                   crop.shape[1]-1).astype(int)
    return crop[np.ix_(y, x)]


def load_templates(path: Path = ROOT / "shared/templates.csv"):
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    return np.array([r["label"] for r in rows]), np.array(
        [[c == "1" for c in r["bits"]] for r in rows], dtype=bool)


def segment(plate: np.ndarray) -> tuple[np.ndarray, list[np.ndarray]]:
    h, w = plate.shape
    dy, dx = max(1, round(.12*h)), max(1, round(.035*w))
    inner = plate[dy:h-dy, dx:w-dx]
    if min(inner.shape) < 4 or np.ptp(inner) < .13:
        return np.zeros_like(inner, dtype=bool), []
    threshold = min(.70, max(.23, otsu(inner) + .06))
    mask = inner < threshold
    # Remove isolated dark noise; preserve thin vertical strokes.
    lab, n = ndi.label(mask, structure=np.ones((3, 3)))
    counts = np.bincount(lab.ravel())
    keep = counts >= max(3, int(inner.shape[0]*.12))
    keep[0] = False
    mask = keep[lab]
    active = mask.any(axis=0)
    transitions = np.diff(np.r_[False, active, False].astype(int))
    starts, ends = np.flatnonzero(transitions == 1), np.flatnonzero(transitions == -1)
    glyphs = []
    for a, b in zip(starts, ends):
        piece = mask[:, a:b]
        ys, xs = np.nonzero(piece)
        if len(xs) and b-a >= 2 and .35*inner.shape[0] <= np.ptp(ys)+1 and b-a <= .9*h:
            glyphs.append(normalize(piece))
    return mask, glyphs


def classify(glyphs: list[np.ndarray], templates):
    labels, bank = templates
    text, scores = [], []
    for glyph in glyphs:
        agreement = np.mean(bank == glyph.ravel(), axis=1)
        j = int(np.argmax(agreement))
        text.append(str(labels[j]))
        scores.append(float(agreement[j]))
    return "".join(text), scores


def locate(gray: np.ndarray, templates):
    h, w = gray.shape
    candidates = []
    seen = set()
    for threshold in (max(.35, otsu(gray)), .58, .72):
        bright = gray > threshold
        joined = ndi.binary_closing(bright, structure=np.ones((3, 5)))
        lab, _ = ndi.label(joined, structure=np.ones((3, 3)))
        for obj in ndi.find_objects(lab):
            if obj is None:
                continue
            y, x = obj
            bh, bw = y.stop-y.start, x.stop-x.start
            if not (2.5 <= bw/bh <= 7.5 and bh >= 14 and bw >= 55
                    and .008 <= bh*bw/(h*w) <= .45):
                continue
            box = (x.start, y.start, x.stop, y.stop)
            if box in seen:
                continue
            seen.add(box)
            plate = gray[y, x]
            fill = float(np.mean(plate > threshold))
            contrast = float(np.percentile(plate, 90)-np.percentile(plate, 10))
            if fill < .45 or contrast < .20:
                continue
            mask, glyphs = segment(plate)
            if not 7 <= len(glyphs) <= 12:
                continue
            text, scores = classify(glyphs, templates)
            similarity = float(np.mean(scores))
            format_ok = bool(FORMAT.fullmatch(text))
            score = similarity + .10*format_ok + .04*fill
            candidates.append((score, box, plate, mask, glyphs, text, scores))
    return max(candidates, key=lambda c: c[0]) if candidates else None


def recognize(image: Image.Image, templates=None, *, enhanced=None):
    start = time.perf_counter()
    image = ImageOps.exif_transpose(image).convert("RGB")
    # Keep pixel coordinates consistent: do not resize the source.
    gray = np.asarray(ImageOps.grayscale(image), dtype=float) / 255
    if enhanced is None:
        enhanced = stretch(gray)
    else:
        enhanced = np.asarray(enhanced, dtype=float)
        if (enhanced.shape != gray.shape or not np.isfinite(enhanced).all()
                or enhanced.min() < 0 or enhanced.max() > 1):
            raise ValueError("enhanced image must match input dimensions and range [0, 1]")
    found = locate(enhanced, load_templates() if templates is None else templates)
    result = {"status": "not_found", "text": "", "bbox_xyxy": None,
              "mean_similarity": None, "character_scores": [], "format_valid": False}
    stages = {"original": image, "gray": gray, "enhanced": enhanced,
              "plate": None, "mask": None, "glyphs": []}
    if found:
        _, box, plate, mask, glyphs, text, scores = found
        valid = bool(FORMAT.fullmatch(text))
        confident = np.mean(scores) >= .78 and min(scores) >= .63
        result.update(status="recognized" if valid and confident else "uncertain",
                      text=text, bbox_xyxy=list(box), mean_similarity=float(np.mean(scores)),
                      character_scores=scores, format_valid=valid)
        stages.update(plate=plate, mask=mask, glyphs=glyphs)
    result["elapsed_ms"] = round((time.perf_counter()-start)*1000, 2)
    return result, stages


def save_preview(result, stages, path: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    fig, axes = plt.subplots(2, 3, figsize=(13, 5.2), gridspec_kw={"height_ratios": [2.3, 1]}, layout="constrained")
    fig.patch.set_facecolor("#f4f6f8")
    for ax in axes.ravel():
        ax.axis("off")
    for ax, key, title in zip(axes[0], ("original", "gray", "enhanced"),
                             ("1 · Input / localization", "2 · Grayscale", "3 · Contrast stretch")):
        ax.imshow(stages[key], cmap="gray", vmin=0, vmax=1)
        ax.set_title(title, loc="left", fontsize=12, fontweight="bold")
    if result["bbox_xyxy"]:
        x0, y0, x1, y1 = result["bbox_xyxy"]
        axes[0, 0].add_patch(Rectangle((x0, y0), x1-x0, y1-y0,
                                      fill=False, edgecolor="#00d78b", linewidth=2))
        axes[1, 0].imshow(stages["plate"], cmap="gray", vmin=0, vmax=1)
        axes[1, 1].imshow(stages["mask"], cmap="gray_r")
        glyphs = stages["glyphs"]
        sep = np.zeros((GLYPH_H, 3), dtype=bool)
        strip = np.concatenate([v for g in glyphs for v in (g, sep)], axis=1)
        axes[1, 2].imshow(strip, cmap="gray_r")
        for j, ch in enumerate(result["text"]):
            axes[1, 2].text(j*19+7.5, GLYPH_H+2, ch, ha="center", va="top", fontsize=12)
        axes[1, 2].set_ylim(GLYPH_H+8, -.5)
    for ax, title in zip(axes[1], ("4 · Cropped plate", "5 · Binary character mask",
                                   "6 · Normalized glyphs / matching")):
        ax.set_title(title, loc="left", fontsize=12, fontweight="bold")
    title = result["text"] or "NO PLATE FOUND"
    sim = result["mean_similarity"]
    fig.suptitle(f"{title}  |  {result['status']}"+(f"  ·  template agreement {sim:.1%}" if sim else ""),
                 fontsize=20, fontweight="bold")
    fig.savefig(path, dpi=140, bbox_inches="tight")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--out", type=Path, default=Path("output"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    with Image.open(args.image) as im:
        result, stages = recognize(im)
    (args.out/"result.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    save_preview(result, stages, args.out/"pipeline.png")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
