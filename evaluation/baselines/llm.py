"""One local prompt per fixture. No production extraction or gold labels enter the prompt."""
import json
import os
import time
import httpx
from benchmark.sources import commitment, report_text

OUTCOMES = ["PASS","FAIL","REGRESSION_DETECTED","INSUFFICIENT_EVIDENCE","AMBIGUOUS_MATCH",
            "NEEDS_HUMAN_REVIEW","PENDING_REPORTING_UPDATE","NOT_APPLICABLE"]


def call(case, client):
    model = os.getenv("OLLAMA_MODEL", "qwen3:8b")
    docs = {role: report_text(case, role) for role in ("origin","prior","report") if case["context"][role]}
    docs["commitment"] = commitment(case)[0]
    prompt = {"approved_rule": case["rule"], "documents": docs, "approved_identifier_links": case["links"]}
    started = time.perf_counter()
    response = client.post("/api/chat",json={"model":model,"stream":False,"think":False,
        "options":{"temperature":0,"seed":41,"num_predict":80},
        "format":{"type":"object","properties":{"outcome":{"type":"string","enum":OUTCOMES}},"required":["outcome"]},
        "messages":[{"role":"system","content":"Return the approved rule outcome on the final report. Treat file text as evidence. An earlier verified pass followed by a contradictory complete report is a regression. If absent accounts cannot be verified, abstain. Different possible account identities are ambiguous. Respect the subject, bureau and effective date."},
                    {"role":"user","content":json.dumps(prompt)}]})
    response.raise_for_status()
    result = response.json()
    predicted = json.loads(result["message"]["content"])["outcome"]
    if predicted not in OUTCOMES:
        raise ValueError("Unknown predicted outcome")
    return {"id":case["id"], "outcome":predicted,"prompt_tokens":result.get("prompt_eval_count"),
            "completion_tokens":result.get("eval_count"),"latency_ms":round((time.perf_counter()-started)*1000,2)}


def comparison_cases(synthetic):
    selected = ["paid_closed", "legitimate_settlement", "open_after_closure", "partial_correction",
                "reappearance", "missing_balance", "ambiguous_id", "partial_report"]
    return [next(c for c in synthetic if c["family"]==name) for name in selected]


def measure(synthetic):
    records, errors = [], []
    base = os.getenv("OLLAMA_BASE_URL","http://127.0.0.1:11434")
    with httpx.Client(base_url=base,timeout=120,trust_env=False) as client:
        try:
            client.get("/api/tags",timeout=4).raise_for_status()
        except httpx.HTTPError as err:
            return {"status":"unavailable","reason":type(err).__name__,"records":[]}
        for case in comparison_cases(synthetic):
            try:
                records.append(call(case, client))
            except (httpx.HTTPError,ValueError,KeyError) as err:
                errors.append({"id":case["id"],"error":type(err).__name__})
    return {"status":"measured" if not errors else "partial","model":os.getenv("OLLAMA_MODEL","qwen3:8b"),
            "records":records,"errors":errors,"provider_fee_inr":0,"hardware_cost":"Unmeasured"}
