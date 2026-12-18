"""Case transaction helpers. Ingestion commits extracted evidence once, before human review."""
import hashlib
import secrets
import sqlite3
from contextlib import closing, contextmanager
from typing import TypedDict
from uuid import uuid4
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command, interrupt

from . import storage
from .extraction import extract
from .proposals import propose
from .engine import canon, match, verify, RULE_FIELDS


class IngestState(TypedDict,total=False):
    blob: bytes
    name: str
    key: bytes
    external: bool
    offline: bool
    document: dict
    proposals: list


def _extract(state):
    return {"document":extract(state["blob"],state["name"],state["key"])}


def _propose(state):
    doc=state["document"]
    rows,warning=propose(doc,state["external"],offline=state["offline"])
    if warning:
        doc["warning"]=warning
    return {"proposals":rows,"document":doc}


builder=StateGraph(IngestState)
builder.add_node("extract",_extract)
builder.add_node("propose",_propose)
builder.add_edge(START,"extract")
builder.add_edge("extract","propose")
builder.add_edge("propose",END)
ingest_graph=builder.compile()


class ReviewState(TypedDict,total=False):
    rule_id: str
    version: int
    decision: dict


def _advisor_review(state):
    # Pauses here; the checkpoint survives restarts until an advisor decision resumes it.
    return {"decision":interrupt({"rule_id":state["rule_id"],"version":state["version"]})}


review=StateGraph(ReviewState)
review.add_node("advisor_review",_advisor_review)
review.add_edge(START,"advisor_review")
review.add_edge("advisor_review",END)


@contextmanager
def review_graph():
    with closing(sqlite3.connect(storage.checkpoint_path(),timeout=40,check_same_thread=False)) as con:
        con.execute("PRAGMA secure_delete=ON")
        yield review.compile(checkpointer=SqliteSaver(con))


def _thread(c,rule):
    return {"configurable":{"thread_id":f"{c['id']}:{rule['review_id']}"}}


def open_review(c,rule):
    """Start a new review cycle for a pending rule and pause it at the advisor checkpoint."""
    rule["review_id"]=uuid4().hex
    with review_graph() as graph:
        graph.invoke({"rule_id":rule["id"],"version":rule["version"]},_thread(c,rule))


def resume_review(c,rule,decision):
    """Resume the paused review with a decision and return the decision the checkpoint recorded.
    After a restart or retry the review is already complete, so the first decision is returned."""
    if not rule.get("review_id"):
        open_review(c,rule)
    with review_graph() as graph:
        config=_thread(c,rule)
        if graph.get_state(config).next:
            graph.invoke(Command(resume=decision),config)
        return graph.get_state(config).values["decision"]


def ingest(con,c,data,name,external=False,offline=False):
    digest=storage.digest(data)
    existing=con.execute("SELECT id FROM documents WHERE case_id=? AND digest=?",(c["id"],digest)).fetchone()
    if existing:
        return
    key=c.setdefault("_key",secrets.token_hex(32))
    state=ingest_graph.invoke({"blob":data,"name":name,"key":bytes.fromhex(key),
                              "external":external,"offline":offline})
    doc=state["document"]
    c["documents"].append(doc)
    con.execute("INSERT INTO documents VALUES(?,?,?,?)",(doc["id"],c["id"],digest,data))
    for row in state["proposals"]:
        rule=dict(**row,id=uuid4().hex,doc_id=doc["id"],status="pending",version=1,
                  source_date=doc.get("date"),effective_date=None,bureau=doc.get("bureau"),
                  borrower=doc.get("borrower"),approval=None)
        open_review(c,rule)
        c["rules"].append(rule)
    storage.audit(c,"Document processed",doc_id=doc["id"],consent="synthetic demo" if offline else "user",
                  external_opt_in=external,proposed=len(state["proposals"]))
    recompute(c)


def origin_for(rule,docs):
    reports=sorted((d for d in docs if d["kind"]=="report" and d.get("date") and
             (not rule.get("source_date") or d["date"]<=rule["source_date"]) and
             (not rule.get("bureau") or canon(d.get("bureau"))==canon(rule["bureau"])) and
             (not rule.get("borrower") or canon(d.get("borrower"))==canon(rule["borrower"]))),key=lambda d:d["date"],reverse=True)
    target=canon(rule.get("account"))
    for d in reports:
        rows=[a for a in d["accounts"] if target and (
            canon(a.get("identifier")) == target or len(target)==4 and canon(a.get("identifier")).endswith(target))]
        if len(rows)==1:
            return d,rows[0]
        if len(rows)>1:
            break
    return None,{}


def cite(d,page,quote,kind):
    return dict(doc_id=d["id"],name=d["name"],page=page,quote=quote,kind=kind)


def recompute(c):
    runs=[]
    docs=c["documents"]
    for rule in c["rules"]:
        if rule["status"]!="approved":
            continue
        prior=None
        origin_doc,origin=origin_for(rule,docs)
        for d in sorted((d for d in docs if d["kind"]=="report"),key=lambda x:(x.get("date") or "",x["id"])):
            result=verify(rule,d,origin,c["links"],prior)
            if result["outcome"]=="NOT_APPLICABLE":
                continue
            run_id=hashlib.sha256(f"{rule['id']}:{rule['version']}:{d['id']}".encode()).hexdigest()[:24]
            evidence=[dict(doc_id=rule["doc_id"],page=rule["page"],quote=rule["quote"],kind="commitment")]
            if origin_doc:
                field=next((f for f in origin_doc["fields"] if f["key"]=="identifier" and f["value"]==origin.get("identifier")),None)
                if field:
                    evidence.append(cite(origin_doc,field["page"],field["quote"],"original account"))
            account,_=match(origin,d["accounts"],c["links"]) if origin else (None,False)
            idx=d["accounts"].index(account) if account else -1
            field_keys={"identifier","lender",RULE_FIELDS.get(rule["type"],rule.get("field"))}
            if rule["type"]=="ACCOUNT_MUST_BE_ABSENT":
                field_keys.update({"balance","overdue"})
            header_keys={"count","coverage_marker"}
            if rule["type"]=="INCORRECT_ENQUIRY_MUST_BE_ABSENT":
                header_keys={"enquiry_count","enquiry_coverage","enquiry"}
            for f in d["fields"]:
                if (idx>=0 and f["account_index"]==idx and f["key"] in field_keys) or (idx<0 and f["key"] in header_keys):
                    evidence.append(cite(d,f["page"],f["quote"],"report"))
            if d.get("coverage_confirmation"):
                a=d["coverage_confirmation"]
                evidence.append(cite(d,a["page"],a["quote"],"advisor coverage"))
            if prior and result["outcome"]=="REGRESSION_DETECTED":
                evidence+= [dict(e,kind="earlier pass") for e in prior["evidence"] if e["doc_id"]==prior["doc_id"]]
                for complaint in (x for x in docs if x["kind"]=="complaint"):
                    evidence.append(cite(complaint,1,complaint["pages"][0]["text"][:450],"customer statement"))
            linked=[link for link in c["links"] if account and canon(link["old_identifier"])==canon(origin.get("identifier"))
                    and canon(link["new_identifier"])==canon(account.get("identifier"))]
            evidence.extend(dict(doc_id=x["doc_id"],page=x["page"],quote=x["quote"],kind="identifier link") for x in linked)
            run=dict(**result,id=run_id,rule_id=rule["id"],doc_id=d["id"],date=d["date"],prior_pass_id=prior["id"] if prior else None,
                     evidence=evidence,rule_version=rule["version"])
            runs.append(run)
            if result["outcome"]=="PASS" and d["coverage"]=="complete":
                prior=run
    c["runs"]=runs


def report_text(c):
    lines=["Case "+c["reference"]+" | "+c["name"],"",c["summary"] or "Investigation summary",""]
    for run in c["runs"]:
        lines+= [f"{run['date']}  {run['outcome']}",run["reason"]]
        for e in run["evidence"]:
            doc=next((d for d in c["documents"] if d["id"]==e["doc_id"]),None)
            lines.append(f"  {doc['name'] if doc else e['doc_id']}, p.{e['page']}: {e['quote']}")
        lines.append("")
    lines+=["Advisor notes",*c["notes"],"","Next action: review the cited evidence and confirm any missing information."]
    return lines

