"""Run from the repository root. The default benchmark sends no documents over a network."""
import argparse
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.engine import match, verify
from backend.extraction import extract, InputError
from backend.workflow import recompute, ingest
from benchmark.scenarios import RULE_FIELDS, suites
from benchmark.sources import commitment, source_bytes, write_reconstructions
from evaluation.baselines import llm, simple
from evaluation.metrics import aggregate, scores, POSITIVE

OUT = ROOT / "evaluation"


def compare_fields(doc, gold):
    checked = []
    for field, value in gold.items():
        if field != "accounts":
            checked.append((field, field in doc and doc[field]==value, 1))
    for index, account in enumerate(gold["accounts"]):
        actual = doc["accounts"][index] if index<len(doc["accounts"]) else {}
        for field, value in account.items():
            checked.append((field, field in actual and actual[field]==value, 1))
    return checked


def duplicate_check(case, payload):
    # Exercise the same digest, SQLite uniqueness and ingest graph used for an upload.
    c = {"id":case["id"],"documents":[],"rules":[],"links":[],"runs":[],"audit":[]}
    with sqlite3.connect(":memory:") as con:
        con.execute("CREATE TABLE documents(id TEXT, case_id TEXT, digest TEXT, bytes BLOB, UNIQUE(case_id,digest))")
        for _ in range(2):
            ingest(con,c,*payload,offline=True)
        return len(c["documents"])==1 and con.execute("SELECT count(*) FROM documents").fetchone()[0]==1


def evidence_support(case, document, run):
    if not run:
        return False
    current = [e for e in run["evidence"] if e["doc_id"]==document["id"]]
    field = RULE_FIELDS.get(case["rule"]["type"])
    matched = case["gold"]["matched_index"]
    exists = matched is not None
    if exists:
        required = {"identifier"}
        if field:
            required.add(field)
        expected_fields = [f for f in document["fields"] if f["account_index"]==matched]
    else:
        required = {"count","coverage_marker"}
        expected_fields = document["fields"]
    cited = {f["key"] for f in expected_fields if any(f["quote"] == e["quote"] and f["page"]==e["page"] for e in current)}
    history = run["outcome"]!="REGRESSION_DETECTED" or any(e["kind"]=="earlier pass" for e in run["evidence"])
    return required<=cited and history and case["gold"]["outcome"]==run["outcome"]


def evaluate(case):
    payloads = {role:source_bytes(case,role) for role in ("origin","prior","letter","report")
                if role=="letter" or case["context"][role]}
    start = perf_counter()
    docs,fields = {},[]
    for role, payload in payloads.items():
        try:
            docs[role] = extract(*payload)
        except InputError:
            if role!="report":
                raise
            continue
        if role!="letter":
            fields.extend(compare_fields(docs[role],case["context"][role]))
    letter = docs["letter"]
    _,quote = commitment(case)
    rule = dict(case["rule"],id="rule",version=1,doc_id=letter["id"],page=1,quote=quote)
    links = [dict(x,doc_id=letter["id"],page=1,quote=next((l for l in letter["pages"][0]["text"].splitlines()
                        if x["new_identifier"] in l),"")) for x in case["links"]]
    report = docs.get("report")
    origin = docs["origin"]["accounts"][0] if docs.get("origin",{}).get("accounts") else {}
    state = {"rules":[rule],"documents":list(docs.values()),"links":links}
    recompute(state)
    run = next((r for r in state["runs"] if report and r["doc_id"]==report["id"]),None)
    current = run["outcome"] if run else ("NOT_APPLICABLE" if report else "INSUFFICIENT_EVIDENCE")
    elapsed = 1000*(perf_counter()-start)
    refs = run["evidence"] if run else []
    pages = {(d["id"],p["number"]):p["text"] for d in docs.values() for p in d["pages"]}
    valid = sum(bool(e["quote"]) and e["quote"] in pages.get((e["doc_id"],e["page"]),"") for e in refs)
    actual_match = match(origin,report["accounts"],links)[0] if origin and report else None
    match_index = report["accounts"].index(actual_match) if actual_match else None
    prior = {"date":docs["prior"]["date"]} if "prior" in docs and any(
        r["doc_id"]==docs["prior"]["id"] and r["outcome"]=="PASS" for r in state["runs"]) else None
    without_coverage, without_history, without_matching = current,current,current
    if report:
        simpler = deepcopy(report)
        simpler["coverage"]="complete"
        simpler["error"]=None
        without_coverage = verify(rule,simpler,origin,links,prior)["outcome"]
        without_history = verify(rule,report,origin,links)["outcome"]
        # Restrict candidates to literal identifiers, losing ambiguity and lender rekey evidence.
        simpler=deepcopy(report)
        simpler["accounts"]=[a for a in simpler["accounts"] if a.get("identifier")==rule["account"]]
        for a in simpler["accounts"]:
            a.update({k:origin[k] for k in ("lender","type","ownership","opened","amount") if k in origin})
        without_matching = verify(rule,simpler,origin,[],prior)["outcome"]
    return {"id":case["id"],"family":case["family"],"layout":case["layout"],"gold":case["gold"]["outcome"],
            "system":current,"simple":simple.predict(rule,report),"without_history":without_history,
            "without_coverage":without_coverage,"without_matching":without_matching,"ms":elapsed,
            "match":match_index,"expected_match":case["gold"]["matched_index"],"score_match":case["gold"]["score_match"],
            "fields":fields,"citations":len(refs),"valid_citations":valid,"supported":evidence_support(case,report,run),
            "duplicate_ok":duplicate_check(case,payloads["report"]) if case["duplicate"] else None}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ollama",action="store_true",help="Rerun the local model on the documented synthetic subset.")
    args=ap.parse_args()
    write_reconstructions()
    sets=suites()
    observations={s:[evaluate(c) for c in fixtures] for s,fixtures in sets.items()}
    public=json.loads((ROOT/"benchmark/public_cases/cases.json").read_text(encoding="utf-8"))
    summary={s:aggregate(records) for s,records in observations.items()}
    summary["public_case_facts"]={"cases":len(public),"source_types":dict(Counter(c["source_type"] for c in public)),
        "status":"Reviewed narrative evidence. Extraction, matching and detection metrics are inapplicable without original documents."}
    summary["private_real_documents"]={"cases":0,"status":"Pending consented documents and independent labels."}
    rows=sum(observations.values(),[])
    model_path=OUT/"llm_observations.json"
    if args.ollama:
        model=llm.measure(sets["synthetic_stress"])
        model_path.write_text(json.dumps(model,indent=2)+"\n",encoding="utf-8")
    else:
        model=json.loads(model_path.read_text(encoding="utf-8")) if model_path.exists() else {"status":"not_run","records":[]}
    by_id={r["id"]:r for r in rows}
    subset=[dict(by_id[p["id"]],llm=p["outcome"]) for p in model["records"]]
    comp={"all_eligible":{"naive":scores(rows,"simple"),"proposed":scores(rows)},
          "single_prompt":{"source":"Reran locally" if args.ollama else "Saved local observations","status":model["status"],
          "model":model.get("model"),"eligible_ids":[c["id"] for c in llm.comparison_cases(sets["synthetic_stress"])],
          "measured_ids":[r["id"] for r in subset],"prompt_tokens":sum(p["prompt_tokens"] or 0 for p in model["records"]),
          "completion_tokens":sum(p["completion_tokens"] or 0 for p in model["records"]),
          "provider_fee_inr":model.get("provider_fee_inr"),"hardware_cost":"Unmeasured",
          "llm":scores(subset,"llm"),"naive":scores(subset,"simple"),"proposed":scores(subset)}}
    ablations={k:scores(rows,k) for k in ("without_history","without_matching","without_coverage")}
    results={"datasets":summary,"comparisons":comp,"ablations":ablations,"methodology":"See evaluation/results.md. Latency is in-process local extraction through deterministic verification. Each eligible synthetic sample supplies a human-approved rule."}
    (OUT/"results.json").write_text(json.dumps(results,indent=2)+"\n",encoding="utf-8")
    write_reports(observations,results)
    print(f"Measured {len(rows)} labelled scenarios and indexed {len(public)} public cases.")


def write_reports(suites_by_name, results):
    all_rows=sum(suites_by_name.values(),[])
    lines=["# Measured evaluation","", "Run `python evaluation/run_evaluation.py` from the repository root. Add `--ollama` to refresh the single-prompt comparison using the local model. The default reuses identified model observations and reruns every deterministic measurement.","",
           "| Dataset | Cases | Exact outcome accuracy | Discrepancy F1 | Regression recall | P50 / P95 ms |",
           "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for split in suites_by_name:
        d=results["datasets"][split]
        lines.append(f"| {split} | {d['cases']} | {d['outcome_accuracy']:.3f} | {d['discrepancy']['f1']} | {d['regression']['recall']} | {d['latency_ms']['p50']} / {d['latency_ms']['p95']} |")
    comp=results["comparisons"]["single_prompt"]
    lines += ["",f"The same {len(comp['measured_ids'])} reports and gold decisions were used for the local model, direct comparison and proposed system. Exact outcome accuracy was {comp['llm']['outcome_accuracy']}, {comp['naive']['outcome_accuracy']} and {comp['proposed']['outcome_accuracy']} respectively. This purposive subset covers positive, negative and uncertain cases. It is too small to estimate performance on real reports.","",
              "Twenty public matters supplied the problem descriptions. Original case exhibits are unavailable for field scoring. Real-document validation is pending. Each fictional test provides an approved rule. These metrics cover verification conditional on that approval. They do not measure discovery of commitments, advisor speed, end-to-end UI latency or production population error rates.","",
              "Field extraction uses the hand-authored value at the labelled account index, across origin, intermediate and current reports. Unknown values are meaningful labels. Matching compares confirmed row identity to the labelled row and treats reviewed ambiguities as unlinked. Discrepancy positives are FAIL and REGRESSION_DETECTED. Denominators and null rates are available in results.json.","",
              "Citation correctness measures whether each cited quote exists on the cited source page. Unsupported claim rate audits decisive outcomes for agreement with the label and coverage of the relevant field, identity, absence section or previous pass. False dispute recommendation rate is undefined because the workflow emits no dispute recommendation. Finding-level false positives are measured separately.","",
              "Synthetic labels are declared in benchmark/scenarios.py independently of production verification. Held-out families and both held-out layouts are excluded from the main stress set. Template variants share fixture logic. Results on unseen real bureau documents may differ. Timing uses the nearest-rank percentile of local elapsed extraction, in-memory workflow recomputation and citation generation. It excludes fixture rendering, model, web and storage overhead.","",
              "The simple baseline uses latest values and literal account identifiers. The ablations respectively discard history, restrict identity comparison to the literal identifier, or assume complete coverage and ignore extraction error flags. Local inference uses zero temperature and a fixed seed. Token totals come from Ollama. Local provider fees are zero. Hardware and electricity cost are unmeasured.","",
              "[Detailed metrics and confusion counts](results.json) · [Failures](error_analysis.md) · [Case sources](../docs/research.md)"]
    (OUT/"results.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    errors=Counter((r["family"],r["layout"],r["gold"],r["system"]) for r in all_rows if r["gold"]!=r["system"])
    audit=["# Error analysis","",f"{sum(errors.values())} of {len(all_rows)} decisions differed from their labelled outcome.","",
           "| Family | Layout | Expected | Observed | Count |","| --- | --- | --- | --- | ---: |"]
    audit.extend(f"| {f} | {l} | {g} | {s} | {c} |" for (f,l,g,s),c in sorted(errors.items()))
    unsupported=Counter(r["family"] for r in all_rows if r["system"] in POSITIVE|{"PASS"} and not r["supported"])
    audit+=["","## Evidence audit","",f"{sum(unsupported.values())} decisive conclusions failed the strict claim-support check. A valid quote can still omit the field that justifies the decision.",""]
    audit.extend(f"- {f} ({n} conclusions)." for f,n in sorted(unsupported.items()))
    audit+=["","Inspect the family and layout in benchmark/scenarios.py, then render it with benchmark.sources.report_text. The alternative_labels template exercises field names outside the known vocabulary. A conflicting bureau header tests the order of scope and evidence checks. A family is evidence of a specific failure, not its frequency among real users.",""]
    (OUT/"error_analysis.md").write_text("\n".join(audit),encoding="utf-8")


if __name__=="__main__":
    main()
