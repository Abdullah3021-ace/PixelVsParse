"""Side-by-side images of what each method retrieved, for a few chosen questions.

    .venv/bin/python -m eval.make_examples --list            # print questions where methods disagree
    .venv/bin/python -m eval.make_examples --b-wins          # B hit, A miss, B's hit came via a summary
    .venv/bin/python -m eval.make_examples chart_05 fb_00123  # render the chosen cases
    .venv/bin/python -m eval.make_examples --first-hit chart_14  # first gold hit in each top 5

For each case: the gold page, then each method's top-1 page (green border = hit,
red = miss), with the question on top. Open-corpus results. When B's shown page came
from a table/figure summary, the detected crop is outlined in blue on that page.
Saved to results/examples/<id>.png. With --first-hit, each method's panel shows the
first gold page in its top 5 (with its rank), or its top-1 page if there is none;
saved to results/examples/<id>_first_hit.png.
"""

from __future__ import annotations

import argparse
import json
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from eval.score_retrieval import METHODS, RES, ROOT
from methods import common

OUT = ROOT / "results" / "examples"
THUMB_W = 460
DETECTIONS = common.INDEX_DIR / "detect_summarize" / "detections.jsonl"


def load_results() -> dict[str, dict[str, dict]]:
    res = {}
    for name, (stem, _, _, label) in METHODS.items():
        f = RES / f"{stem}.jsonl"
        if f.exists():
            res[name] = {json.loads(l)["id"]: json.loads(l) for l in open(f)}
    return res


def is_hit(row, rank=1):
    g = {tuple(x) for x in row["gold"]}
    return any((h["doc"], int(h["page"])) in g for h in row["hits"][:rank])


def font(size):
    for p in ["/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Helvetica.ttc"]:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            pass
    return ImageFont.load_default()


def short(doc):
    return doc.replace(".pdf", "").replace("_", " ")


def crop_bbox(crop: str):
    for l in open(DETECTIONS):
        r = json.loads(l)
        if common.crop_key(r["crop"]) == common.crop_key(crop):
            return r["bbox"]
    return None


def thumb(doc, page, border=None, box=None):
    im = Image.open(common.page_image_path(doc, page)).convert("RGB")
    s = THUMB_W / im.width
    im = im.resize((THUMB_W, int(im.height * s)), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    if box:  # detected table/figure whose summary produced B's hit (render pixel coords)
        x0, y0, x1, y1 = (v * s for v in box)
        for i in range(4):
            d.rectangle([x0 - i, y0 - i, x1 + i, y1 + i], outline=(40, 90, 220))
    if border:
        for i in range(8):
            d.rectangle([i, i, im.width - 1 - i, im.height - 1 - i], outline=border)
    return im


def render(qid: str, res, questions, first_hit: bool = False):
    q = questions[qid]
    panels = []
    gd, gp = q["doc"], q["page"]
    panels.append(("Gold page", f"{short(gd)} p{gp}\n(evidence)", thumb(gd, gp, (60, 60, 60))))
    b_equals_a = "B" in res and "A" in res and all(
        [(h["doc"], h["page"]) for h in res["B"][i]["hits"]] == [(h["doc"], h["page"]) for h in res["A"][i]["hits"]]
        for i in res["B"])
    for name, rows in res.items():
        r = rows[qid]
        rank5 = next((i + 1 for i, x in enumerate(r["hits"][:5]) if [x["doc"], int(x["page"])] in r["gold"]), None)
        if first_hit:
            h = r["hits"][rank5 - 1] if rank5 else r["hits"][0]
            ok = rank5 is not None
            tag = f"HIT at rank {rank5}" if ok else "miss (gold not in top 5; top-1 shown)"
        else:
            h = r["hits"][0]
            ok = is_hit(r, 1)
            tag = "HIT@1" if ok else (f"miss (gold at rank {rank5})" if rank5 else "miss (gold not in top 5)")
        title = METHODS[name][3]
        if name == "B" and b_equals_a:
            title = "B: no summaries (= A)"
        box = None
        if h.get("via") == "summary":
            tag += f", via {h.get('cls', 'crop')} summary"
            box = crop_bbox(h["crop"])
        panels.append((title, f"{short(h['doc'])} p{h['page']}\n{tag}",
                       thumb(h["doc"], int(h["page"]), (30, 160, 60) if ok else (200, 40, 40), box)))
    f_title = font(28)
    pad = 24
    max_h = max(p[2].height for p in panels)
    qlines = textwrap.wrap(f"[{qid}, {q['type']}] {q['question']}", 16 * len(panels) + 60) + [f"Answer: {q['answer']}"]
    if first_hit:
        qlines.append("Each panel: the method's first gold page in its top 5 (or its top-1 if none).")
    head = pad + 38 * len(qlines) + pad
    W = pad + len(panels) * (THUMB_W + pad)
    H = head + 100 + max_h + pad
    canvas = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(canvas)
    for i, line in enumerate(qlines):
        d.text((pad, pad + 38 * i), line, fill="black", font=f_title)
    for i, (title, sub, im) in enumerate(panels):
        x = pad + i * (THUMB_W + pad)
        d.text((x, head), title, fill="black", font=f_title)
        for j, line in enumerate(sub.split("\n")):
            size = 21  # shrink long labels (e.g. JOHNSON JOHNSON 2022Q4 PRESENTATION p23) to the panel width
            while size > 12 and d.textlength(line, font=font(size)) > THUMB_W:
                size -= 1
            d.text((x, head + 36 + 26 * j), line, fill=(70, 70, 70), font=font(size))
        canvas.paste(im, (x, head + 100))
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / (f"{qid}_first_hit.png" if first_hit else f"{qid}.png")
    canvas.save(path)
    print("wrote", path.relative_to(ROOT))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--b-wins", action="store_true")
    ap.add_argument("--first-hit", action="store_true")
    args = ap.parse_args()
    res = load_results()
    questions = {q["id"]: q for q in common.load_questions()}
    if args.list:
        for qid, q in questions.items():
            marks = {n: ("1" if is_hit(rows[qid], 1) else "5" if is_hit(rows[qid], 5) else "-") for n, rows in res.items()}
            if len(set(marks.values())) > 1:
                print(qid, q["type"], " ".join(f"{n}:{m}" for n, m in marks.items()), "|", q["question"][:90])
        return
    if args.b_wins:
        # B finds a gold page that A does not, and the gold page B found was ranked by a summary
        for qid, q in questions.items():
            a, b = res["A"][qid], res["B"][qid]
            g = {tuple(x) for x in b["gold"]}
            for rank in (1, 5):
                if is_hit(b, rank) and not is_hit(a, rank):
                    via = [h.get("via") for h in b["hits"][:rank] if (h["doc"], int(h["page"])) in g]
                    print(qid, q["type"], f"B hit@{rank}, A miss@{rank}, gold hit via {via}", "|", q["question"][:80])
                    break
        return
    for qid in args.ids:
        render(qid, res, questions, first_hit=args.first_hit)


if __name__ == "__main__":
    sys.exit(main())
