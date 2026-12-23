"""Method B, step 1: detect tables and figures on every page and save crops.

Runs in the separate .venv-layout environment (doclayout-yolo pins its own
ultralytics fork; kept out of the main env):

    .venv-layout/bin/python methods/detect_summarize/detect.py [--device cpu]

Input pages: the 200-dpi JPEG renders written by the C1 PixelRAG build
(indexes/pixelrag/c1/tiles), so every method sees the same pixels.
Detector: DocLayout-YOLO, DocStructBench checkpoint (off the shelf, no training).
Outputs (indexes/detect_summarize/):
    crops/<doc stem>/p<page>_<n>_<class>.jpg
    detections.jsonl   one line per kept table/figure box
    detect_stats.json  timing and counts
"""

import argparse
import json
import time
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
C1 = ROOT / "indexes/pixelrag/c1"
OUT = ROOT / "indexes/detect_summarize"
REPO = "juliozhao/DocLayout-YOLO-DocStructBench"
WEIGHTS = "doclayout_yolo_docstructbench_imgsz1024.pt"
KEEP = {"figure", "table"}
CONF = 0.25          # detector confidence threshold
MIN_AREA_FRAC = 0.01  # drop boxes smaller than 1% of the page (logos, icons)
PAD = 12             # px of context around each crop (page renders are 200 dpi)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--limit", type=int, default=0, help="debug: only first N pages")
    args = ap.parse_args()

    from doclayout_yolo import YOLOv10
    from huggingface_hub import hf_hub_download

    weights = hf_hub_download(REPO, WEIGHTS)
    model = YOLOv10(weights)

    arts = json.load(open(C1 / "articles.json"))
    pages = []
    for aid, a in enumerate(arts):
        doc = Path(a["url"]).name
        tdir = C1 / "tiles" / f"{aid}.png.tiles"
        for t in sorted(tdir.glob("tile_*.jpg")):
            pages.append((doc, int(t.stem.split("_")[1]) + 1, t))
    if args.limit:
        pages = pages[: args.limit]

    (OUT / "crops").mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    n_kept, per_class, pages_with = 0, {}, 0
    with open(OUT / "detections.jsonl", "w") as f:
        for pi, (doc, page, path) in enumerate(pages):
            img = Image.open(path).convert("RGB")
            W, H = img.size
            res = model.predict(str(path), imgsz=1024, conf=CONF, device=args.device, verbose=False)[0]
            names = res.names
            kept_here = 0
            for bi, (box, cls, conf) in enumerate(zip(res.boxes.xyxy.tolist(), res.boxes.cls.tolist(), res.boxes.conf.tolist())):
                name = names[int(cls)]
                if name not in KEEP:
                    continue
                x0, y0, x1, y1 = box
                if (x1 - x0) * (y1 - y0) < MIN_AREA_FRAC * W * H:
                    continue
                x0, y0 = max(0, int(x0) - PAD), max(0, int(y0) - PAD)
                x1, y1 = min(W, int(x1) + PAD), min(H, int(y1) + PAD)
                crop_rel = Path("crops") / Path(doc).stem / f"p{page:04d}_{kept_here}_{name}.jpg"
                (OUT / crop_rel).parent.mkdir(parents=True, exist_ok=True)
                img.crop((x0, y0, x1, y1)).save(OUT / crop_rel, quality=90)
                f.write(json.dumps({
                    "doc": doc, "page": page, "cls": name, "conf": round(float(conf), 4),
                    "bbox": [x0, y0, x1, y1], "page_size": [W, H],
                    "crop": str(Path("indexes/detect_summarize") / crop_rel),
                }) + "\n")
                kept_here += 1
                per_class[name] = per_class.get(name, 0) + 1
            n_kept += kept_here
            pages_with += kept_here > 0
            if (pi + 1) % 100 == 0:
                el = time.time() - t0
                print(f"{pi + 1}/{len(pages)} pages, {n_kept} crops, {el / (pi + 1):.2f}s/page", flush=True)

    secs = time.time() - t0
    stats = {
        "detector": f"DocLayout-YOLO ({REPO}/{WEIGHTS})",
        "classes_kept": sorted(KEEP), "conf": CONF, "min_area_frac": MIN_AREA_FRAC,
        "device": args.device, "pages": len(pages), "pages_with_crops": pages_with,
        "crops": n_kept, "per_class": per_class, "seconds": round(secs, 1),
    }
    json.dump(stats, open(OUT / "detect_stats.json", "w"), indent=2)
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
