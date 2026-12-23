README field names don't match the data files; add a LICENSE file

Thanks for FinanceBench! While building a small benchmark on the open-source sample, we found a few documentation mismatches.

**Field names**

- The README describes `evidence_doc_name`, but in `data/financebench_open_source.jsonl` the evidence items use `doc_name`.
- The README describes `comany_sector_gics` (note the typo), but `data/financebench_document_information.jsonl` uses `gics_sector`.

To compare: `head -1 data/financebench_open_source.jsonl | python -m json.tool` against the README's field list.

**License**

The GitHub repo has no LICENSE file, while the Hugging Face dataset card (`PatronusAI/financebench`) declares `cc-by-nc-4.0`. A LICENSE file matching the card would make the terms clear to anyone reusing the data from GitHub.

**Page numbering (small suggestion)**

`evidence_page_num` is 0-indexed. The README says so, but it's easy to miss; we checked it on 52/52 evidence items. A one-line example in the README (e.g. "page 0 is the first page of the PDF") would save people an off-by-one.

**Suggested fix**

Update the two field names in the README, add a LICENSE file (CC BY-NC 4.0, as on the dataset card), and optionally add the page-numbering example.
