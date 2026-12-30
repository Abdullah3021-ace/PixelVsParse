"""Verify metadata retrieval live against the combined result rows."""

import json
import time
from pathlib import Path

from metadata import docs_for_question
from methods.pixelrag.pixelrag_c import retrieve


def load_jsonl(path):
    return {
        row["id"]: row
        for row in (
            json.loads(line)
            for line in Path(path).read_text().splitlines()
            if line.strip()
        )
    }


def main():
    questions_data = json.loads(Path("data/questions.json").read_text())
    questions = (
        questions_data["questions"]
        if isinstance(questions_data, dict)
        else questions_data
    )
    expected_rows = load_jsonl(
        "results/retrieval/metadata/C2_pixelrag_lora.jsonl"
    )

    exact = 0
    hit1 = 0
    hit5 = 0
    mismatches = []
    started = time.time()

    for index, question in enumerate(questions, start=1):
        docs = docs_for_question(question["question"])
        hits = retrieve(question["question"], k=5, variant="c2", docs=docs)
        live = [(hit["doc"], hit["page"]) for hit in hits]
        expected = [
            (hit["doc"], hit["page"])
            for hit in expected_rows[question["id"]]["hits"][:5]
        ]
        gold = {
            (doc, page)
            for doc, page in expected_rows[question["id"]]["gold"]
        }

        if live == expected:
            exact += 1
        else:
            mismatches.append((question["id"], live, expected))

        hit1 += bool(live and live[0] in gold)
        hit5 += any(item in gold for item in live)

        if index % 10 == 0:
            print(f"{index}/60 done")

    elapsed = time.time() - started
    print(f"live metadata: hit@1 {hit1}/60 ({hit1 / 60:.1%})")
    print(f"live metadata: hit@5 {hit5}/60 ({hit5 / 60:.1%})")
    print(f"exact top-5 matches with combined rows: {exact}/60")
    print(f"elapsed seconds: {elapsed:.1f}")
    if mismatches:
        print("mismatches:")
        for qid, live, expected in mismatches:
            print(qid, "live", live, "expected", expected)


if __name__ == "__main__":
    main()
