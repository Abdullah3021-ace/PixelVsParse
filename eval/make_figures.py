"""Run 4: figures for the write-up -> results/figures/<name>.png (2x) and .svg.

    .venv/bin/python -W ignore -m eval.make_figures

Canvas 1200 x 1500 (SVG size in CSS px; the PNG is rendered at 2x, 2400 x 3000).
Every number drawn on a figure goes through `num()`, which records it with the JSON
value it came from; at the end `check_numbers()` re-reads results/answer_metrics.json,
results/retrieval_metrics.json and results/paired_stats.json, recomputes the counts independently from the raw
rows (results/answers/judged_*.jsonl + label overrides, results/retrieval/**.jsonl),
and asserts that every drawn label matches. The log goes to results/figures/numbers.md.

Colors: text-based methods (A, B) in an orange family, page-image methods (C1, C2, D)
in a blue family, the hybrid (E) neutral gray, the oracle a dashed line in secondary ink.
Checked with the dataviz skill's validate_palette.js (see REPORT_STEP4.md).
"""

from __future__ import annotations

import json
import textwrap
from pathlib import Path

import fitz
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Rectangle  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "figures"
PDFS = ROOT / "data" / "pdfs"

W, H, DPI = 1200, 1500, 96  # logical px; SVG = 1200 x 1500 CSS px, PNG at 2x
NAMES = {"A": "Text RAG", "B": "Detect + summarize", "C1": "PixelRAG", "C2": "PixelRAG + LoRA",
         "D": "ColQwen2.5", "E": "Hybrid", "ORACLE": "Oracle (gold pages)"}
COLOR = {"A": "#f47230", "B": "#a8471a",                     # text-based: orange family
         "D": "#257de0", "C1": "#84b9f3", "C2": "#1757ac",    # page images: blue family
         "E": "#7a7a7a"}                                     # hybrid: neutral
FIXED = ["A", "B", "D", "C1", "C2", "E"]  # fixed order: within-family neighbours stay distinguishable
INK, INK2, GRID, BASE = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
DARK_FILLS = {"B", "D", "C2", "E"}  # take white labels inside the bar; the others near-black

plt.rcParams.update({
    "font.family": ["Arial", "DejaVu Sans"], "svg.fonttype": "none", "svg.hashsalt": "pixel_vs_parse",
    "figure.facecolor": "white",
    "axes.facecolor": "white", "savefig.facecolor": "white", "text.color": INK,
})

REGISTRY: list[dict] = []


def num(fig_name: str, text: str, source: str, value) -> str:
    REGISTRY.append({"figure": fig_name, "text": text, "source": source, "value": value})
    return text


def pct(c, n):
    return f"{round(100 * c / n)}%"


def new_fig():
    fig = plt.figure(figsize=(W / DPI, H / DPI), dpi=DPI)
    return fig


def fx(px):  # x pixel -> figure fraction
    return px / W


def fy(py):  # y pixel from the top -> figure fraction
    return 1 - py / H


def header(fig, title, subtitle):
    fig.text(fx(60), fy(60), title, fontsize=36, fontweight="bold", va="top", ha="left")
    fig.text(fx(60), fy(122), subtitle, fontsize=22, color=INK2, va="top", ha="left", linespacing=1.35)


def text_w(fig, t):  # rendered width of a text artist, in logical px
    return t.get_window_extent(renderer=fig.canvas.get_renderer()).width * W / fig.bbox.width


def family_key(fig, y_px, oracle=False):
    items = (("A", "Text"), ("C2", "Page images"), ("E", "Hybrid of both"))
    x = 60
    for m, label in items:
        fig.patches.append(Rectangle((fx(x), fy(y_px + 13)), fx(26) - fx(0), fy(0) - fy(26),
                                     transform=fig.transFigure, color=COLOR[m], lw=0))
        t = fig.text(fx(x + 38), fy(y_px), label, fontsize=22, color=INK2, va="center")
        x += 38 + text_w(fig, t) + 40
    if oracle:
        fig.lines.append(plt.Line2D([fx(x), fx(x + 44)], [fy(y_px), fy(y_px)], transform=fig.transFigure,
                                    color=INK2, lw=2.2, ls=(0, (6, 4))))
        fig.text(fx(x + 56), fy(y_px), "Oracle (gold pages)", fontsize=22, color=INK2, va="center")


def hbar(ax, y, v, h, color, r_px, ax_w_px, xmax):
    """Horizontal bar from 0 to v: rounded data-end, square at the baseline."""
    r = r_px * xmax / ax_w_px  # rounding in data units along x
    ax.add_patch(FancyBboxPatch((0, y - h / 2), v, h, boxstyle=f"round,pad=0,rounding_size={r}",
                                mutation_aspect=(h / 2) / r if r else 1, fc=color, ec="none", lw=0))
    ax.add_patch(Rectangle((0, y - h / 2), min(v, 2 * r), h, fc=color, ec="none", lw=0))


COUNT_BOX = dict(boxstyle="square,pad=0.15", fc="white", ec="none")  # keeps reference lines off the text


def clean_axes(ax):
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xticks([])
    ax.set_yticks([])


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{name}.png", dpi=2 * DPI)
    fig.savefig(OUT / f"{name}.svg", metadata={"Date": None})  # no timestamp: reruns give identical files
    plt.close(fig)
    print(f"wrote results/figures/{name}.png + .svg")


# ---------------------------------------------------------------- data
AM = json.load(open(ROOT / "results" / "answer_metrics.json"))["methods"]
RM = json.load(open(ROOT / "results" / "retrieval_metrics.json"))
PS = json.load(open(ROOT / "results" / "paired_stats.json"))


def correct(m, split="all"):
    s = AM[m][split]
    return s["CORRECT"], s["n"]


# ---------------------------------------------------------------- 1. accuracy
def fig_accuracy():
    name = "accuracy"
    fig = new_fig()
    header(fig, "How often each method got the answer right",
           "60 questions on 13 company filings and earnings decks.\n"
           "Same reader for all (Claude Sonnet 5.6), top 5 pages, company filter.")
    order = sorted(FIXED, key=lambda m: (-correct(m)[0], FIXED.index(m)))
    left, right, top, bottom = 375, 1140, 240, 1300
    ax = fig.add_axes([fx(left), fy(bottom), fx(right) - fx(left), fy(top) - fy(bottom)])
    xmax, ax_w = 100, right - left
    clean_axes(ax)
    ax.set_xlim(0, xmax)
    ax.set_ylim(len(order) - 0.5, -0.9)
    for i, m in enumerate(order):
        c, n = correct(m)
        v = 100 * c / n
        hbar(ax, i, v, 0.56, COLOR[m], 10, ax_w, xmax)
        tc = "white" if m in DARK_FILLS else "#0b0b0b"
        ax.text(v - 1.8, i, num(name, pct(c, n), f"answer_metrics.methods.{m}.all", (c, n)), ha="right",
                va="center", fontsize=30, fontweight="bold", color=tc)
        ax.text(v + 1.5, i, num(name, f"{c}/{n}", f"answer_metrics.methods.{m}.all", (c, n)), ha="left",
                va="center", fontsize=22, color=INK2, bbox=COUNT_BOX)
        ax.text(-3, i, NAMES[m], ha="right", va="center", fontsize=27, color=INK)
    c, n = correct("ORACLE")
    vo = 100 * c / n
    ax.axvline(vo, color=INK2, lw=2.2, ls=(0, (6, 4)), ymin=0, ymax=1, zorder=0)
    ax.text(vo - 1.2, -0.62, f"{NAMES['ORACLE']}: " + num(name, f"{pct(c, n)} ({c}/{n})",
            "answer_metrics.methods.ORACLE.all", (c, n)), ha="right", va="center", fontsize=22, color=INK2)
    ax.plot([0, 0], [-0.5, len(order) - 0.5], color=BASE, lw=1.5, zorder=0)
    family_key(fig, 1360)
    fig.text(fx(60), fy(1412), "Oracle = the reader is given the gold pages directly. Bars: % correct (count).",
             fontsize=19, color=INK2, va="center")
    c2, a = correct("C2"), correct("A")
    p = next(r for r in PS["pairs"] if (r["first"], r["second"]) == ("C2", "A"))["mcnemar_p"]
    fig.text(fx(60), fy(1455),
             f"{c2[1]} questions: the {num(name, pct(*c2), 'answer_metrics.methods.C2.all', c2)} vs "
             f"{num(name, pct(*a), 'answer_metrics.methods.A.all', a)} gap is a lead, not a significant win "
             f"(p = {num(name, f'{p:.3f}', 'paired_stats.C2_vs_A.mcnemar_p', p)}).",
             fontsize=19, color=INK, va="center")
    save(fig, name)


# ---------------------------------------------------------------- 2. by type
def fig_by_type():
    name = "by_type"
    fig = new_fig()
    header(fig, "Page images win on charts, text on tables",
           "% correct by question type, same reader and setting as the overall result.")
    panels = [("text", "Text questions"), ("table", "Table questions"), ("chart", "Chart questions")]
    left, right = 375, 1140
    y0, ph = 200, 395
    for k, (t, title) in enumerate(panels):
        top = y0 + k * ph
        n = AM["A"][t]["n"]
        fig.text(fx(60), fy(top + 22), f"{title} ({n})", fontsize=27, fontweight="bold", va="center")
        ax = fig.add_axes([fx(left), fy(top + ph - 20), fx(right) - fx(left), fy(top + 50) - fy(top + ph - 20)])
        clean_axes(ax)
        ax.set_xlim(0, 112)
        ax.set_ylim(len(FIXED) - 0.5, -0.5)
        for i, m in enumerate(FIXED):
            c, nn = correct(m, t)
            v = 100 * c / nn
            hbar(ax, i, v, 0.66, COLOR[m], 9, right - left, 112)
            tc = "white" if m in DARK_FILLS else "#0b0b0b"
            ax.text(v - 1.8, i, num(name, pct(c, nn), f"answer_metrics.methods.{m}.{t}", (c, nn)), ha="right",
                    va="center", fontsize=23, fontweight="bold", color=tc)
            ax.text(v + 1.5, i, num(name, f"{c}/{nn}", f"answer_metrics.methods.{m}.{t}", (c, nn)), ha="left",
                    va="center", fontsize=19, color=INK2, bbox=COUNT_BOX)
            ax.text(-3, i, NAMES[m], ha="right", va="center", fontsize=23)
        co, no = correct("ORACLE", t)
        vo = 100 * co / no
        ax.axvline(vo, color=INK2, lw=2.2, ls=(0, (6, 4)), zorder=0)
        ax.plot([0, 0], [-0.5, len(FIXED) - 0.5], color=BASE, lw=1.5, zorder=0)
        ax.text(vo, -0.62, "Oracle " + num(name, pct(co, no), f"answer_metrics.methods.ORACLE.{t}", (co, no)),
                fontsize=20, color=INK2, va="bottom", ha="center", clip_on=False)
    family_key(fig, 1430, oracle=True)
    save(fig, name)


# ---------------------------------------------------------------- 3. cost vs accuracy
def fig_cost():
    name = "cost_vs_accuracy"
    fig = new_fig()
    ratio = (AM["C2"]["usd_reader"] / AM["C2"]["answered"]) / (AM["A"]["usd_reader"] / AM["A"]["answered"])
    header(fig, "Accuracy vs reader cost per question",
           "Claude Sonnet 5.6 reader, top 5 pages. Five page images cost\n"
           + num(name, f"{ratio:.1f}x", "cost ratio C2/A (answer_metrics)", round(ratio, 1))
           + " as much to read as five text chunks. Indexing cost not included.")
    left, right, top, bottom = 170, 1150, 290, 1290
    ax = fig.add_axes([fx(left), fy(bottom), fx(right) - fx(left), fy(top) - fy(bottom)])
    xmax, ymin, ymax = 0.075, 57, 102
    ax.set_xlim(0, xmax)
    ax.set_ylim(ymin, ymax)
    for s in ["top", "right"]:
        ax.spines[s].set_visible(False)
    for s in ["left", "bottom"]:
        ax.spines[s].set_color(BASE)
        ax.spines[s].set_linewidth(1.5)
    ax.set_xticks([0, 0.02, 0.04, 0.06])
    ax.set_xticklabels(["$0", "$0.02", "$0.04", "$0.06"], fontsize=22, color=INK2)
    ax.set_yticks([60, 70, 80, 90, 100])
    ax.set_yticklabels(["60%", "70%", "80%", "90%", "100%"], fontsize=22, color=INK2)
    ax.tick_params(length=0, pad=10)
    ax.grid(True, color=GRID, lw=1)
    ax.set_axisbelow(True)
    ax.set_xlabel("Reader cost per question (USD)", fontsize=23, color=INK2, labelpad=14)
    ax.set_ylabel("% correct", fontsize=23, color=INK2, labelpad=10)
    # label offsets in points: (dx, dy, ha)
    place = {"A": (0, 44, "center"), "B": (0, -46, "center"), "C1": (-22, -6, "right"), "C2": (-22, 6, "right"),
             "D": (-22, 0, "right"), "E": (0, 46, "center")}
    for m in FIXED:
        c, n = correct(m)
        usd = AM[m]["usd_reader"] / AM[m]["answered"]
        y = 100 * c / n
        ax.scatter([usd], [y], s=520, color=COLOR[m], edgecolor="white", linewidth=3, zorder=3)
        dx, dy, ha = place[m]
        lab = (f"{NAMES[m]}\n" + num(name, pct(c, n), f"answer_metrics.methods.{m}.all", (c, n)) + " · "
               + num(name, f"${usd:.3f}", f"answer_metrics.methods.{m}.usd_reader/60", round(usd, 3)))
        ax.annotate(lab, (usd, y), xytext=(dx, dy), textcoords="offset points", ha=ha, va="center",
                    fontsize=21, color=INK, linespacing=1.25)
    c, n = correct("ORACLE")
    uo = AM["ORACLE"]["usd_reader"] / AM["ORACLE"]["answered"]
    ax.axhline(100 * c / n, color=INK2, lw=2.2, ls=(0, (6, 4)), zorder=1)
    ax.text(xmax * 0.99, 100 * c / n - 1.2, "Oracle (gold pages): " + num(name, pct(c, n), "answer_metrics.methods.ORACLE.all", (c, n))
            + " at " + num(name, f"${uo:.3f}", "answer_metrics.methods.ORACLE.usd_reader/60", round(uo, 3)),
            ha="right", va="top", fontsize=20, color=INK2)
    family_key(fig, 1420)
    save(fig, name)


# ---------------------------------------------------------------- 4/5. page examples
def render(doc, page, width_px):
    d = fitz.open(PDFS / doc)
    pg = d[page - 1]
    zoom = 2 * width_px / pg.rect.width  # 2x for the PNG
    pix = pg.get_pixmap(matrix=fitz.Matrix(zoom, zoom))
    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
    return img[:, :, :3], pg.rect


def place_image(fig, img, x_px, y_px, w_px):
    h_px = w_px * img.shape[0] / img.shape[1]
    ax = fig.add_axes([fx(x_px), fy(y_px + h_px), fx(w_px) - fx(0), fy(0) - fy(h_px)])
    ax.imshow(img, interpolation="lanczos")
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_color(BASE)
        s.set_linewidth(1.5)
    return ax, h_px


def wrap(t, w):
    return "\n".join(textwrap.wrap(t, w))


def pill(fig, x_px, y_px, text, good: bool):
    color = "#0aac23" if good else "#dc3c3d"  # status good / critical, always with a word
    fig.text(fx(x_px), fy(y_px), text, fontsize=21, fontweight="bold", color="white", va="center", ha="left",
             bbox=dict(boxstyle="round,pad=0.35,rounding_size=0.6", fc=color, ec="none"))


def fig_example_chart():
    name = "example_chart"
    qs = {q["id"]: q for q in json.load(open(ROOT / "data" / "questions.json"))}
    q = qs["chart_03"]
    rows = {m: next(r for r in map(json.loads, open(ROOT / "results" / "answers" / f"reader_{m}.jsonl"))
                    if r["id"] == "chart_03") for m in ("A", "C2")}
    judged = {m: next(r for r in map(json.loads, open(ROOT / "results" / "answers" / f"judged_{m}.jsonl"))
                      if r["id"] == "chart_03") for m in ("A", "C2")}
    a_top, c2_top = rows["A"]["context"][0], rows["C2"]["context"][0]
    assert (a_top["doc"], a_top["page"]) == ("AES_2022_10K.pdf", 22)
    assert (c2_top["doc"], c2_top["page"]) == ("AES_2022Q4_PRESENTATION.pdf", 5)
    assert rows["A"]["not_found"] and not rows["A"]["context_has_gold"]
    assert judged["A"]["label"] == "NOT_FOUND" and judged["C2"]["label"] == "CORRECT"
    assert q["answer"] == "22%" and rows["C2"]["answer"].startswith("22%")

    fig = new_fig()
    fig.text(fx(60), fy(60), "Same question, different page", fontsize=36, fontweight="bold", va="top")
    fig.text(fx(60), fy(122), wrap(f"“{q['question']}”", 74), fontsize=23, color=INK2, va="top",
             linespacing=1.35)
    colw, gap = 530, 30
    xs = [60, 60 + colw + gap]
    ytop = 300
    fig.text(fx(xs[0]), fy(ytop), NAMES["A"], fontsize=29, fontweight="bold", va="top")
    fig.text(fx(xs[0]), fy(ytop + 44), "Top page: AES 10-K, page 22", fontsize=21, color=INK2, va="top")
    fig.text(fx(xs[1]), fy(ytop), NAMES["C2"], fontsize=29, fontweight="bold", va="top")
    fig.text(fx(xs[1]), fy(ytop + 44), "Top page: AES Q4 2022 slides, page 5", fontsize=21, color=INK2, va="top")
    img_top = ytop + 100
    img, _ = render("AES_2022_10K.pdf", 22, colw)
    _, h_left = place_image(fig, img, xs[0], img_top, colw)
    img, rect = render("AES_2022Q4_PRESENTATION.pdf", 5, colw)
    h_right = colw * img.shape[0] / img.shape[1]
    sl_top = img_top + (h_left - h_right) / 2
    ax, _ = place_image(fig, img, xs[1], sl_top, colw)
    # ring the energy-storage slice label (located by its text on the page)
    d = fitz.open(PDFS / "AES_2022Q4_PRESENTATION.pdf")
    boxes = [b for b in d[4].search_for("Energy Storage") + d[4].search_for("22%") if b.y0 < 450]  # not the footnote
    assert len(boxes) >= 2, "slice label not found on the slide"
    r = boxes[0]
    for b in boxes[1:]:
        r |= b
    s = img.shape[1] / rect.width  # page points -> image pixels
    pad = 8 * s
    ax.add_patch(FancyBboxPatch((r.x0 * s - pad, r.y0 * s - pad), r.width * s + 2 * pad, r.height * s + 2 * pad,
                                boxstyle=f"round,pad=0,rounding_size={6 * s}", fc="none", ec=INK, lw=3.5))
    ans_y = img_top + h_left + 50
    fig.text(fx(xs[0]), fy(ans_y), "Answer: NOT FOUND", fontsize=27, fontweight="bold", va="center")
    fig.text(fx(xs[0]), fy(ans_y + 50), wrap("None of its 5 pages had the pie chart.", 40), fontsize=21,
             color=INK2, va="top")
    pill(fig, xs[0], ans_y + 120, " Not found ", False)
    fig.text(fx(xs[1]), fy(ans_y), "Answer: " + num(name, "22%", "reader_C2.chart_03.answer / gold", q["answer"]),
             fontsize=27, fontweight="bold", va="center")
    fig.text(fx(xs[1]), fy(ans_y + 50), wrap("Read off the pie chart on the slide.", 40), fontsize=21,
             color=INK2, va="top")
    pill(fig, xs[1], ans_y + 120, " Correct ", True)
    fig.text(fx(60), fy(1455), "Company filter: both methods searched only AES's 10-K and Q4 slides. Gold answer: 22%.",
             fontsize=19, color=INK2, va="center")
    save(fig, name)


def fig_example_wrong_company():
    name = "example_wrong_company"
    qs = {q["id"]: q for q in json.load(open(ROOT / "data" / "questions.json"))}
    q = qs["fb_00585"]
    top = {}
    for m, stem in (("A", "A_text_rag"), ("C1", "C1_pixelrag"), ("C2", "C2_pixelrag_lora")):
        r = next(r for r in map(json.loads, open(ROOT / "results" / "retrieval" / f"{stem}.jsonl")) if r["id"] == "fb_00585")
        assert r["setting"] == "open"
        top[m] = (r["hits"][0]["doc"], int(r["hits"][0]["page"]))
    assert top["A"] == ("BOEING_2022_10K.pdf", 55) and 55 in q["evidence_pages"]
    assert top["C1"] == top["C2"] == ("JOHNSON_JOHNSON_2022_10K.pdf", 68)

    fig = new_fig()
    fig.text(fx(60), fy(60), "Right kind of page, wrong company", fontsize=36, fontweight="bold", va="top")
    fig.text(fx(60), fy(122), wrap(f"“{q['question']}”", 74), fontsize=23, color=INK2, va="top", linespacing=1.35)
    fig.text(fx(60), fy(200), "Open corpus: each method searched all 13 PDFs (10 companies).", fontsize=21,
             color=INK2, va="top")
    colw, gap = 530, 30
    xs = [60, 60 + colw + gap]
    ytop = 280
    fig.text(fx(xs[0]), fy(ytop), "Text RAG: top page", fontsize=29, fontweight="bold", va="top")
    fig.text(fx(xs[0]), fy(ytop + 44), "Boeing 10-K, page 55", fontsize=21, color=INK2, va="top")
    fig.text(fx(xs[1]), fy(ytop), "PixelRAG: top page", fontsize=29, fontweight="bold", va="top")
    fig.text(fx(xs[1]), fy(ytop + 44), "Johnson & Johnson 10-K, page 68", fontsize=21, color=INK2, va="top")
    img_top = ytop + 100
    img, _ = render("BOEING_2022_10K.pdf", 55, colw)
    _, h1 = place_image(fig, img, xs[0], img_top, colw)
    img, _ = render("JOHNSON_JOHNSON_2022_10K.pdf", 68, colw)
    _, h2 = place_image(fig, img, xs[1], img_top, colw)
    y = img_top + max(h1, h2) + 45
    pill(fig, xs[0], y, " Gold page ", True)
    fig.text(fx(xs[0]), fy(y + 45), wrap("Boeing's income statement: the tax and pretax lines the answer is computed from.", 42),
             fontsize=21, color=INK2, va="top", linespacing=1.3)
    pill(fig, xs[1], y, " Wrong company ", False)
    fig.text(fx(xs[1]), fy(y + 45), wrap("J&J's effective tax rate table: looks like the answer, is not Boeing.", 42),
             fontsize=21, color=INK2, va="top", linespacing=1.3)
    fig.text(fx(60), fy(1455), "Same top page for PixelRAG with or without the LoRA. With the company filter both find Boeing pages.",
             fontsize=18, color=INK2, va="center")
    save(fig, name)


# ---------------------------------------------------------------- 6. retrieval settings
def tint(hex_color, a=0.38):
    c = np.array([int(hex_color[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return tuple(a * c + (1 - a) * 1.0)


def fig_retrieval():
    name = "retrieval_settings"
    fig = new_fig()
    header(fig, "The company filter helps PixelRAG most",
           "Questions with a gold page in the top 5 (hit@5), of 60.\n"
           "Light bar: open corpus (all 13 PDFs). Dark bar: company filter.")
    hit = {s: {m: round(RM[s][m]["all"]["hit5"] * RM[s][m]["all"]["n"]) for m in FIXED} for s in ("open", "company")}
    order = sorted(FIXED, key=lambda m: (-hit["company"][m], -hit["open"][m], FIXED.index(m)))
    left, right, top, bottom = 375, 1140, 250, 1350
    ax = fig.add_axes([fx(left), fy(bottom), fx(right) - fx(left), fy(top) - fy(bottom)])
    clean_axes(ax)
    ax.set_xlim(0, 100)
    ax.set_ylim(len(order) - 0.45, -0.55)
    for i, m in enumerate(order):
        for j, (s, col) in enumerate((("open", tint(COLOR[m])), ("company", COLOR[m]))):
            n = RM[s][m]["all"]["n"]
            c = hit[s][m]
            v = 100 * c / n
            yy = i - 0.19 + j * 0.38
            hbar(ax, yy, v, 0.34, col, 8, right - left, 100)
            tc = "white" if (s == "company" and m in DARK_FILLS) else "#0b0b0b"
            ax.text(v - 1.5, yy, num(name, pct(c, n), f"retrieval_metrics.{s}.{m}.all.hit5", RM[s][m]["all"]["hit5"]),
                    ha="right", va="center", fontsize=21, fontweight="bold", color=tc)
            ax.text(v + 1.5, yy, num(name, f"{c}/{n}", f"retrieval_metrics.{s}.{m}.all.hit5", RM[s][m]["all"]["hit5"]),
                    ha="left", va="center", fontsize=18, color=INK2, bbox=COUNT_BOX)
        ax.text(-3, i, NAMES[m], ha="right", va="center", fontsize=25)
    ax.plot([0, 0], [-0.5, len(order) - 0.5], color=BASE, lw=1.5, zorder=0)
    family_key(fig, 1420)
    save(fig, name)


# ---------------------------------------------------------------- checks
def recount():
    """Independent counts from the raw rows (not from the metrics JSONs)."""
    from eval.score_answers import apply_overrides, load
    judged = load("judged")
    apply_overrides(judged)
    ans, ok_ids = {}, {}
    for m, rows in judged.items():
        ok_ids[m] = {r["id"] for r in rows if r["label"] == "CORRECT"}
        for t in ("all", "text", "table", "chart"):
            sub = [r for r in rows if t == "all" or r["type"] == t]
            ans[(m, t)] = (sum(r["label"] == "CORRECT" for r in sub), len(sub))
    qs = {q["id"]: q for q in json.load(open(ROOT / "data" / "questions.json"))}
    from eval.score_retrieval import METHODS, SETTINGS, gold
    ret = {}
    for s, (d, _) in SETTINGS.items():
        for m, (stem, *_rest) in METHODS.items():
            rows = [json.loads(l) for l in open(d / f"{stem}.jsonl")]
            ret[(s, m)] = (sum(any((h["doc"], int(h["page"])) in gold(qs[r["id"]]) for h in r["hits"][:5]) for r in rows),
                           len(rows))
    usd = {}
    for m in AM:
        rows = [json.loads(l) for l in open(ROOT / "results" / "answers" / f"reader_{m}.jsonl")]
        usd[m] = sum(r["usd"] for r in rows) / len(rows)
    return ans, ret, usd, ok_ids


def check_numbers():
    ans, ret, usd, ok_ids = recount()
    log = ["# Numbers on the figures", "",
           "Every number drawn, the JSON value it was drawn from, and an independent recount from the raw rows "
           "(judged answers + label overrides; stored retrieval hits against the current gold pages; reader cost "
           "summed from reader_*.jsonl).", "",
           "| figure | label | source | JSON value | recount | ok |", "|---|---|---|---|---|---|"]
    bad = 0
    for e in REGISTRY:
        src, text = e["source"], e["text"]
        if src.startswith("answer_metrics.methods.") and "usd" not in src:
            _, _, m, t = src.split(".")
            c, n = e["value"]
            rc = ans[(m, t)]
            ok = (c, n) == rc and (text == f"{c}/{n}" or text == pct(c, n) or text == f"{pct(c, n)} ({c}/{n})")
            log.append(f"| {e['figure']} | {text} | {src} | {c}/{n} | {rc[0]}/{rc[1]} | {'yes' if ok else 'NO'} |")
        elif "usd_reader" in src:
            m = src.split(".")[2]
            jv = AM[m]["usd_reader"] / AM[m]["answered"]
            ok = text == f"${jv:.3f}" and abs(usd[m] - jv) < 1e-6
            log.append(f"| {e['figure']} | {text} | {src} | {jv:.5f} | {usd[m]:.5f} | {'yes' if ok else 'NO'} |")
        elif src.startswith("retrieval_metrics."):
            _, s, m, _a, _h = src.split(".")
            v = RM[s][m]["all"]["hit5"]
            c, n = ret[(s, m)]
            ok = abs(v - c / n) < 1e-9 and text in (pct(c, n), f"{c}/{n}")
            log.append(f"| {e['figure']} | {text} | {src} | {v:.4f} | {c}/{n} | {'yes' if ok else 'NO'} |")
        elif src == "paired_stats.C2_vs_A.mcnemar_p":
            from eval.paired_stats import mcnemar_exact
            b = len(ok_ids["C2"] - ok_ids["A"])
            c = len(ok_ids["A"] - ok_ids["C2"])
            rp = mcnemar_exact(b, c)
            ok = text == f"{e['value']:.3f}" and abs(rp - e["value"]) < 1e-12
            log.append(f"| {e['figure']} | p = {text} | {src} | {e['value']:.5f} | {rp:.5f} ({b}/{c} discordant) | {'yes' if ok else 'NO'} |")
        elif src == "cost ratio C2/A (answer_metrics)":
            rr = usd["C2"] / usd["A"]
            ok = text == f"{rr:.1f}x"
            log.append(f"| {e['figure']} | {text} | {src} | {e['value']} | {rr:.3f} | {'yes' if ok else 'NO'} |")
        else:
            ok = text == e["value"]
            log.append(f"| {e['figure']} | {text} | {src} | {e['value']} | – | {'yes' if ok else 'NO'} |")
        bad += not ok
    (OUT / "numbers.md").write_text("\n".join(log) + "\n")
    print(f"checked {len(REGISTRY)} numbers, {bad} mismatches -> results/figures/numbers.md")
    assert bad == 0


if __name__ == "__main__":
    fig_accuracy()
    fig_by_type()
    fig_cost()
    fig_example_chart()
    fig_example_wrong_company()
    fig_retrieval()
    check_numbers()
