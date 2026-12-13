"""Evaluate loan-packet splitting: one combined PDF in, the right documents out.

    python scripts/make_packets.py          # build data/packets/ first
    python evals/run_split_eval.py

Metrics
  page_accuracy        pages assigned to the right document type
  documents_recovered  documents whose pages were grouped exactly right
  packets_perfect      packets split with no mistake at all
  same_decision        the decision from the packet equals the decision from the original
                       separate files (the split is invisible to the rest of the pipeline)
  same_fields          extracted fields identical between packet and separate files
"""

import argparse
import json
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from loanlens.config import GENERATED_DIR, RESULTS_DIR  # noqa: E402
from loanlens.pipeline import document_files, process_documents  # noqa: E402
from loanlens.split import expand_packets, page_texts, segment_pages  # noqa: E402

PACKETS = ROOT / "data" / "packets"
RECEIPTS = ROOT / "data" / "raw" / "receipts"


def fields_by_type(result: dict) -> dict:
    out: dict = {}
    for d in result["documents"]:
        if d["fields"]:
            out.setdefault(d["doc_type"], []).append(d["fields"])
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--packets", type=Path, default=PACKETS)
    ap.add_argument("--method", default="rules")
    args = ap.parse_args()
    truths = sorted(args.packets.glob("*.json"))
    if not truths:
        raise SystemExit("No packets found. Run: python scripts/make_packets.py")

    pages_ok = pages = docs_ok = docs = perfect = same_dec = same_fields = 0
    failures, seconds = [], []
    for tf in truths:
        truth = json.loads(tf.read_text())
        packet = tf.with_suffix(".pdf")
        start = time.perf_counter()
        segments = segment_pages(page_texts(packet))
        predicted = [None] * len(truth["page_types"])
        for seg in segments:
            for p in seg.pages:
                predicted[p] = seg.doc_type
        ok_pages = sum(a == b for a, b in zip(predicted, truth["page_types"]))
        pages_ok += ok_pages
        pages += len(predicted)
        # True grouping: consecutive pages of each original document
        true_groups, i = [], 0
        for d in truth["documents"]:
            n = sum(1 for _ in [d])  # every generated document is one page
            true_groups.append((d["doc_type"], list(range(i, i + n))))
            i += n
        found = {(s.doc_type, tuple(s.pages)) for s in segments}
        recovered = sum((t, tuple(p)) in found for t, p in true_groups)
        docs_ok += recovered
        docs += len(true_groups)
        perfect += recovered == len(true_groups) and len(segments) == len(true_groups)

        # End to end: the packet vs the original separate files
        originals = document_files(GENERATED_DIR / truth["application_id"])
        originals += [RECEIPTS / d["source"] for d in truth["documents"]
                      if d["doc_type"] == "loan_receipt"]
        with tempfile.TemporaryDirectory() as tmp:
            from_packet = process_documents(expand_packets([packet], Path(tmp)), args.method)
        seconds.append(time.perf_counter() - start)
        separate = process_documents(originals, args.method)
        dec_ok = from_packet["decision"]["decision"] == separate["decision"]["decision"]
        fld_ok = fields_by_type(from_packet) == fields_by_type(separate)
        same_dec += dec_ok
        same_fields += fld_ok
        if not (dec_ok and fld_ok and ok_pages == len(predicted)):
            failures.append({"packet": packet.name, "truth": truth["page_types"],
                             "predicted": predicted, "same_decision": dec_ok,
                             "same_fields": fld_ok})

    n = len(truths)
    r = {"packets": n, "pages": pages,
         "page_accuracy": round(pages_ok / pages, 3),
         "documents_recovered": round(docs_ok / docs, 3),
         "packets_perfect": round(perfect / n, 3),
         "same_decision_as_separate_files": round(same_dec / n, 3),
         "same_fields_as_separate_files": round(same_fields / n, 3),
         "avg_seconds_per_packet": round(sum(seconds) / n, 2),
         "failures": failures}
    md = "\n".join([
        "# Loan packet splitting evaluation", "",
        f"{n} packets · {pages} pages · documents shuffled · scanned payslips as image-only "
        "pages · every third packet includes a loan receipt", "",
        "| Metric | Value |", "|---|---|",
        f"| Pages assigned to the right document type | {r['page_accuracy']:.1%} |",
        f"| Documents recovered exactly | {r['documents_recovered']:.1%} |",
        f"| Packets split with no mistake | {r['packets_perfect']:.1%} |",
        f"| Same decision as the separate files | {r['same_decision_as_separate_files']:.1%} |",
        f"| Same extracted fields as the separate files | "
        f"{r['same_fields_as_separate_files']:.1%} |",
        f"| Average seconds per packet (split + underwrite) | {r['avg_seconds_per_packet']} |",
        "", f"Failures: {len(failures)}",
    ]) + "\n"
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "split.md").write_text(md)
    (RESULTS_DIR / "split.json").write_text(json.dumps(r, indent=2))
    print(md)
    for f in failures[:10]:
        print(f)
    return 0


if __name__ == "__main__":
    sys.exit(main())
