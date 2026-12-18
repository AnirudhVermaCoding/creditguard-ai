"""Aggregate local extraction and verification results against manually supplied labels."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.engine import verify
from backend.extraction import extract, InputError, MAX_BYTES
from evaluation.metrics import ratio, scores


def local_file(directory, name):
    path = (directory / name).resolve()
    if not path.is_relative_to(directory):
        raise ValueError("An input path is outside the manifest directory.")
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("A document is larger than the supported size.")
    return path


def evaluate_manifest(manifest_path):
    root = manifest_path.resolve().parent
    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    if manifest.get("consent") is not True:
        raise ValueError("Record consent in the local manifest first.")
    reports = []
    counts = defaultdict(lambda:[0,0])
    unreadable = 0
    for entry in manifest["reports"]:
        path = local_file(root,entry["file"])
        try:
            doc = extract(path.read_bytes(), path.name)
        except InputError:
            doc = None
            unreadable += 1
        reports.append(doc)
        for label in entry["expected_fields"]:
            key = label["field"]
            field_index = label.get("account_index", -1)
            if field_index < -1:
                raise ValueError("Invalid manually labelled account index.")
            record = doc or {}
            if field_index >= 0:
                accounts = record.get("accounts",[])
                record = accounts[field_index] if field_index<len(accounts) else {}
            counts[key][0] += int(key in record and record[key] == label["value"])
            counts[key][1] += 1
    runs = []
    for check in manifest.get("checks",[]):
        history=None
        rule=check["approved_rule"]
        rule={**rule,"status":"approved"}
        origin_doc=reports[check["source_report_index"]]
        origin=(origin_doc or {}).get("accounts",[])
        index=check["origin_account_index"]
        if index<0:
            raise ValueError("Invalid manually labelled origin index.")
        account=origin[index] if index<len(origin) else {}
        for i in check["report_indices_in_date_order"]:
            report=reports[i]
            if not report:
                outcome="INSUFFICIENT_EVIDENCE"
            else:
                outcome=verify(rule,report,account,check.get("approved_links",[]),history)["outcome"]
                if outcome=="PASS" and report.get("coverage")=="complete":
                    history={"date":report["date"]}
        runs.append({"system":outcome,"gold":check["expected_final_outcome"]})
    return {"documents":len(reports),"unreadable":unreadable,
            "field_extraction":{k:{"correct":v[0],"total":v[1],"accuracy":ratio(*v)} for k,v in counts.items()},
            "verification":scores(runs) if runs else {"cases":0,"status":"No manually labelled checks supplied."}}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest",type=Path)
    p.add_argument("--consent",action="store_true",required=True,help="Confirm permission for this local evaluation.")
    args=p.parse_args()
    try:
        result=evaluate_manifest(args.manifest)
    except (KeyError,IndexError,ValueError,TypeError,OSError):
        p.exit(2,"Private evaluation stopped. Check local filenames, labels, report indices and consent.\n")
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
