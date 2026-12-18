"""Metrics retain denominators. Undefined rates serialize to null."""
from collections import Counter, defaultdict
from math import ceil

POSITIVE = {"FAIL", "REGRESSION_DETECTED"}
ABSTAIN = {"NEEDS_HUMAN_REVIEW", "AMBIGUOUS_MATCH", "INSUFFICIENT_EVIDENCE"}


def ratio(numerator, denominator):
    return round(numerator / denominator, 6) if denominator else None


def binary(tp, fp, fn, tn):
    return {"tp":tp,"fp":fp,"fn":fn,"tn":tn,"precision":ratio(tp,tp+fp),
            "recall":ratio(tp,tp+fn),"f1":ratio(2*tp,2*tp+fp+fn),"false_positive_rate":ratio(fp,tn+fp)}


def confusion(rows, labels, key="system"):
    counts = Counter((r["gold"] in labels,r[key] in labels) for r in rows)
    return binary(counts[True,True], counts[False,True], counts[True,False], counts[False,False])


def scores(rows, key="system"):
    discrepancy = confusion(rows, POSITIVE,key)
    return {"cases":len(rows),"outcome_accuracy":ratio(sum(r[key]==r["gold"] for r in rows),len(rows)),
            "discrepancy":discrepancy,"regression":confusion(rows,{"REGRESSION_DETECTED"},key),
            "abstention_rate":ratio(sum(r[key] in ABSTAIN for r in rows),len(rows)),
            "false_positive_rate":discrepancy["false_positive_rate"]}


def aggregate(rows):
    result = scores(rows)
    fields = defaultdict(lambda: [0,0])
    for row in rows:
        for field, right, count in row["fields"]:
            fields[field][0] += right
            fields[field][1] += count
    result["field_extraction"] = {f:{"correct":v[0],"total":v[1],"accuracy":ratio(*v)} for f,v in sorted(fields.items())}
    eligible = [r for r in rows if r["score_match"]]
    tp = sum(r["match"] is not None and r["match"]==r["expected_match"] for r in eligible)
    fp = sum(r["match"] is not None and r["match"]!=r["expected_match"] for r in eligible)
    fn = sum(r["expected_match"] is not None and r["match"]!=r["expected_match"] for r in eligible)
    tn = sum(r["expected_match"] is None and r["match"] is None for r in eligible)
    result["matching"] = binary(tp,fp,fn,tn)
    citations = sum(r["citations"] for r in rows)
    result["citation_correctness"] = ratio(sum(r["valid_citations"] for r in rows),citations)
    result["citation_spans"] = citations
    conclusions = [r for r in rows if r["system"] in POSITIVE|{"PASS"}]
    result["unsupported_claim_rate"] = ratio(sum(not r["supported"] for r in conclusions),len(conclusions))
    result["conclusions_audited"] = len(conclusions)
    result["false_dispute_recommendation_rate"] = None
    result["dispute_recommendations_emitted"] = 0
    latencies = sorted(r["ms"] for r in rows)
    result["latency_ms"] = {f"p{int(p*100)}":round(latencies[ceil(len(latencies)*p)-1],3) for p in (.5,.95)}
    duplicates = [r["duplicate_ok"] for r in rows if r["duplicate_ok"] is not None]
    result["duplicate_uploads"] = {"verified":sum(duplicates),"tested":len(duplicates)}
    return result
