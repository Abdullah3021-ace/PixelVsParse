"""Score C2 retrieval with company metadata inferred from each question.

This combines the two result files written by eval.score_retrieval:
- questions whose company is found in the question use the company-filter row
- questions naming no company use the open-corpus row

That is exact for this method because docs_for_question returns the same
company PDFs as the company-filter setting, or None for open search.
"""

import json
from collections import Counter, defaultdict
from pathlib import Path

from metadata import company_from_question, docs_for_question
from methods.common import DOCS, company_of


def load_jsonl(path):
    return {
        row["id"]: row
        for row in (
            json.loads(line)
            for line in Path(path).read_text().splitlines()
            if line.strip()
        )
    }


def is_hit(row, k):
    gold = {(doc, page) for doc, page in row["gold"]}
    return any((hit["doc"], hit["page"]) in gold for hit in row["hits"][:k])


def is_doc_hit(row, k=5):
    gold_docs = {doc for doc, _page in row["gold"]}
    return any(hit["doc"] in gold_docs for hit in row["hits"][:k])


def score(rows):
    n = len(rows)
    return {
        "n": n,
        "hit1": sum(is_hit(row, 1) for row in rows),
        "hit5": sum(is_hit(row, 5) for row in rows),
        "doc_hit5": sum(is_doc_hit(row, 5) for row in rows),
    }


def show(name, rows):
    result = score(rows)
    n = result["n"]
    print(
        f"{name}: hit@1 {result['hit1']}/{n} ({result['hit1'] / n:.1%}), "
        f"hit@5 {result['hit5']}/{n} ({result['hit5'] / n:.1%}), "
        f"doc hit@5 {result['doc_hit5']}/{n} ({result['doc_hit5'] / n:.1%})"
    )
    return result


def main():
    questions_data = json.loads(Path("data/questions.json").read_text())
    questions = (
        questions_data["questions"]
        if isinstance(questions_data, dict)
        else questions_data
    )
    open_rows = load_jsonl("results/retrieval/C2_pixelrag_lora.jsonl")
    company_rows = load_jsonl(
        "results/retrieval/company_filter/C2_pixelrag_lora.jsonl"
    )

    assert len(questions) == 60, len(questions)
    assert len(open_rows) == 60, len(open_rows)
    assert len(company_rows) == 60, len(company_rows)

    extraction = Counter()
    metadata_rows = []
    by_type = defaultdict(list)
    fallback = []

    for question in questions:
        qid = question["id"]
        expected = company_of(question["doc"])
        found = company_from_question(question["question"])
        docs = docs_for_question(question["question"])

        if found is None:
            extraction["none"] += 1
        elif found == expected:
            extraction["correct"] += 1
        else:
            extraction["wrong"] += 1
            print("WRONG COMPANY", qid, "expected", expected, "found", found)

        if docs is None:
            chosen = dict(open_rows[qid])
            chosen["searched_docs"] = DOCS
            fallback.append(
                (
                    qid,
                    question["type"],
                    is_hit(open_rows[qid], 5),
                    is_hit(company_rows[qid], 5),
                )
            )
        else:
            searched = company_rows[qid].get("searched_docs", [])
            if set(docs) != set(searched):
                print(
                    "DOC MISMATCH",
                    qid,
                    "metadata docs",
                    docs,
                    "company-filter docs",
                    searched,
                )
            chosen = dict(company_rows[qid])

        chosen["setting"] = "metadata"
        chosen["expected_company"] = expected
        chosen["metadata_company"] = found
        metadata_rows.append(chosen)
        by_type[question["type"]].append(chosen)

    print(
        "company extraction:",
        f"correct {extraction['correct']}/60,",
        f"wrong {extraction['wrong']}/60,",
        f"none {extraction['none']}/60",
    )
    show("C2 open", list(open_rows.values()))
    show("C2 company filter", list(company_rows.values()))
    show("C2 metadata", metadata_rows)

    for question_type in ("text", "table", "chart"):
        show(f"C2 metadata {question_type}", by_type[question_type])

    wrong_top = sum(
        company_of(row["hits"][0]["doc"]) != row["expected_company"]
        for row in metadata_rows
    )
    print(f"C2 metadata top page from another company: {wrong_top} of 60")
    print("fallback questions (id, type, open hit@5, company hit@5):", fallback)

    out = Path("results/retrieval/metadata/C2_pixelrag_lora.jsonl")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        "".join(json.dumps(row) + "\n" for row in metadata_rows)
    )
    print(f"wrote {len(metadata_rows)} results to {out}")


if __name__ == "__main__":
    main()
