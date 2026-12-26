"""Shared single-photo job runner: MATLAB preprocessing + Python recognition."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps

from anpr import ROOT, recognize, save_preview

EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
MAX_BYTES = 20 * 1024 * 1024
MAX_PIXELS = 12_000_000
BACKENDS = ("matlab", "python")


def read_image(data: bytes) -> Image.Image:
    if not data or len(data) > MAX_BYTES:
        raise ValueError("Image must be nonempty and at most 20 MiB")
    with Image.open(io.BytesIO(data)) as src:
        if src.width * src.height > MAX_PIXELS:
            raise ValueError("Image exceeds 12 megapixels; resize and retry")
        return ImageOps.exif_transpose(src).convert("RGB")


def matlab_enhance(image: Image.Image, *, executable=None) -> np.ndarray:
    executable = executable or os.getenv("MATLAB_EXECUTABLE") or shutil.which("matlab")
    if not executable:
        raise RuntimeError("MATLAB not found. Set MATLAB_EXECUTABLE or explicitly use --backend python.")
    with tempfile.TemporaryDirectory(prefix="anpr-matlab-") as tmp:
        source, enhanced = Path(tmp)/"gray.png", Path(tmp)/"enhanced.png"
        ImageOps.grayscale(image).save(source)
        env = dict(os.environ, ANPR_INPUT=str(source), ANPR_ENHANCED=str(enhanced))
        try:
            proc = subprocess.run([executable, "-batch", "preprocess_job"],
                                  cwd=ROOT/"matlab", env=env, capture_output=True,
                                  text=True, timeout=180, check=False)
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError("MATLAB preprocessing timed out after 180 seconds") from exc
        if proc.returncode or not enhanced.is_file():
            raise RuntimeError("MATLAB preprocessing failed: " + (proc.stderr or proc.stdout)[-1500:])
        with Image.open(enhanced) as out:
            if out.mode not in {"I;16", "I;16L", "I;16B", "I"} or out.size != image.size:
                raise RuntimeError("MATLAB must return same-size 16-bit grayscale PNG")
            return np.asarray(out, dtype=float)/65535.0


def annotate(image: Image.Image, result: dict) -> Image.Image:
    out = image.copy()
    bbox = result["bbox_xyxy"]
    if bbox:
        x0, y0, x1, y1 = bbox
        color = "#00d78b" if result["status"] == "recognized" else "#ffbf47"
        draw = ImageDraw.Draw(out)
        draw.rectangle((x0, y0, x1-1, y1-1), outline=color,
                       width=max(2, round(out.width/350)))
        label = result["text"] + (" ?" if result["status"] == "uncertain" else "")
        y = max(0, y0-14)
        draw.rectangle((x0, y, x0+max(80, len(label)*7), y+14), fill="#17252d")
        draw.text((x0+2, y), label, fill="white")
    return out


def process_image(image: Image.Image, output: Path, *, backend="matlab",
                  source_name="image", source_sha256=None) -> dict:
    """Write complete output atomically. Never overwrite a completed job."""
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(f"Output already exists: {output}")
    started = time.perf_counter()
    if backend == "matlab":
        enhanced = matlab_enhance(image)
    elif backend == "python":
        # Keep original Python behavior; recognize computes the contrast stage.
        enhanced = None
    else:
        raise ValueError("Unsupported backend")
    result, stages = recognize(image, enhanced=enhanced)
    result.update(backend=backend, source_name=source_name,
                  source_sha256=source_sha256, image_size=list(image.size),
                  preprocessing=backend, recognition="python",
                  compute_ms=round((time.perf_counter()-started)*1000, 2))
    tmp = Path(tempfile.mkdtemp(prefix=".job-", dir=output.parent))
    try:
        annotate(image, result).save(tmp/"annotated.png")
        save_preview(result, stages, tmp/"pipeline.png")
        # Preserve the exact quantized preprocessing handoff for inspection.
        Image.fromarray(np.rint(stages["enhanced"]*65535).astype(np.uint16)).save(tmp/"enhanced.png")
        result["total_ms"] = round((time.perf_counter()-started)*1000, 2)
        (tmp/"result.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
        # A non-empty directory cannot be replaced by rename on POSIX or Windows.
        tmp.rename(output)
    finally:
        if tmp.exists():
            shutil.rmtree(tmp)
    return result


def job_id(path: Path, data: bytes, backend: str) -> str:
    clean = "".join(c if c.isascii() and (c.isalnum() or c in "-_") else "_"
                    for c in path.stem)[:48] or "image"
    return f"{clean}-{backend}-{hashlib.sha256(data).hexdigest()[:16]}"


def process_file(path: Path, workspace: Path, *, backend="matlab") -> tuple[Path, dict]:
    path, workspace = Path(path), Path(workspace)
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("Image exceeds 20 MiB")
    data = path.read_bytes()
    image = read_image(data)
    out = workspace/"results"/job_id(path, data, backend)
    if (out/"result.json").is_file():
        return out, json.loads((out/"result.json").read_text())
    try:
        result = process_image(image, out, backend=backend, source_name=path.name,
                               source_sha256=hashlib.sha256(data).hexdigest())
    except OSError:
        # Another worker may have published the same job first.
        if not (out/"result.json").is_file():
            raise
        result = json.loads((out/"result.json").read_text())
    return out, result


def watch(workspace: Path, backend: str, interval=1.0):
    inbox = workspace/"inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    (workspace/"results").mkdir(exist_ok=True)
    observed, completed = {}, {}
    errors = workspace/"errors"
    print(f"Watching {inbox.resolve()} ({backend}); Ctrl+C stops", flush=True)
    while True:
        files = {p for p in inbox.iterdir() if p.is_file() and not p.is_symlink()
                 and p.suffix.lower() in EXTENSIONS and not p.name.startswith(".")}
        for p in set(observed)-files:
            observed.pop(p, None)
            completed.pop(p, None)
        for path in sorted(files):
            try:
                st = path.stat()
                signature = (st.st_size, st.st_mtime_ns)
                # Require two consecutive unchanged observations to avoid partial copies.
                if observed.get(path) != signature:
                    observed[path] = signature
                    completed.pop(path, None)
                    continue
                if completed.get(path) == signature:
                    continue
                out, result = process_file(path, workspace, backend=backend)
                print(f"{path.name}: {result['status']} -> {out}", flush=True)
                (errors/(path.name+".json")).unlink(missing_ok=True)
                completed[path] = signature
            except Exception as exc:
                print(f"{path.name}: ERROR: {exc}", flush=True)
                errors.mkdir(exist_ok=True)
                error = errors/(path.name+".json")
                temp = errors/("."+path.name+".tmp")
                temp.write_text(json.dumps({"file":path.name,"backend":backend,
                                            "error":str(exc)},indent=2)+"\n",encoding="utf-8")
                temp.replace(error)
                # Retry only if the file changes, or after restarting the watcher.
                if path in observed:
                    completed[path] = observed[path]
        time.sleep(interval)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    for name in ("run", "watch"):
        c = sub.add_parser(name)
        c.add_argument("--workspace", type=Path, default=Path("output/jobs"))
        c.add_argument("--backend", choices=BACKENDS, default="matlab")
        if name == "run":
            c.add_argument("image", type=Path)
    args = p.parse_args()
    if args.action == "run":
        out, result = process_file(args.image, args.workspace, backend=args.backend)
        print(json.dumps({"output": str(out), **result}, indent=2))
    else:
        try:
            watch(args.workspace, args.backend)
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
