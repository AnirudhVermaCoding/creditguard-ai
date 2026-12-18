"""Local HTTP API. Start with python -m uvicorn backend.main:app."""
import hashlib
import json
import os
import re
import secrets
from contextlib import contextmanager
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from . import storage
from .documents import demo_sources, pdf_bytes
from .engine import TYPES,FIELDS,canon,compare
from .extraction import InputError, MAX_BYTES, normalize, refresh_coverage
from .workflow import ingest,open_review,origin_for,recompute,report_text,resume_review

app=FastAPI(title="CreditGuard AI",version="1.0.0")


class Payload(BaseModel):
    model_config=ConfigDict(extra="forbid")


class NewCase(Payload):
    name: str=Field(min_length=1,max_length=120)
    reference: str | None=Field(default=None,max_length=50)


class Citation(Payload):
    page: int=Field(ge=1)
    quote: str=Field(min_length=3,max_length=1500)


class Link(Citation):
    old_identifier: str=Field(min_length=1,max_length=80)
    new_identifier: str=Field(min_length=1,max_length=80)
    doc_id: str


class RulePatch(Payload):
    status: Literal["pending","approved","rejected"] | None=None
    type: str | None=None
    expected: str | int | float | None=None
    field: str | None=None
    effective_date: str | None=None
    bureau: str | None=Field(default=None,max_length=80)
    borrower: str | None=Field(default=None,max_length=120)


class Edit(Payload):
    value: str | int | float=Field()


class Note(Payload):
    text: str=Field(min_length=1,max_length=4000)


class ReportPatch(Payload):
    summary: str | None=Field(default=None,max_length=16000)
    letter: str | None=Field(default=None,max_length=16000)
    follow_up: bool | None=None


class FindingDecision(Payload):
    status: Literal["confirmed","rejected","request_evidence","pending"]
    note: str=Field(default="",max_length=2000)


@app.middleware("http")
async def session(request, call_next):
    if request.method in {"POST","PUT","DELETE","PATCH"}:
        origin=request.headers.get("origin")
        if request.headers.get("sec-fetch-site")=="cross-site" or origin and urlsplit(origin).hostname not in {request.url.hostname,"localhost","127.0.0.1","::1"}:
            return JSONResponse({"detail":"Cross-site changes are blocked."},status_code=403)
        length=request.headers.get("content-length")
        if length and (not length.isdigit() or int(length)>MAX_BYTES+32768):
            return JSONResponse({"detail":"Upload exceeds the 12 MiB limit."},status_code=413)
        if not length and request.headers.get("transfer-encoding"):
            return JSONResponse({"detail":"A content length is required for uploads."},status_code=411)
    token=request.cookies.get("cg_session","")
    fresh=not re.fullmatch(r"[a-f0-9]{64}",token)
    if fresh:
        token=secrets.token_hex(32)
    request.state.owner=hashlib.sha256(token.encode()).hexdigest()
    result=await call_next(request)
    if fresh:
        result.set_cookie("cg_session",token,httponly=True,samesite="strict",secure=request.url.scheme=="https",
                          max_age=60*60*24*30,path="/")
    result.headers["Cache-Control"]="no-store"
    result.headers["X-Content-Type-Options"]="nosniff"
    return result


@app.exception_handler(InputError)
async def bad_input(request,exc):
    return JSONResponse({"detail":str(exc)},status_code=422)


def need(ok,message,code=422):
    if not ok:
        raise HTTPException(code,message)


@contextmanager
def load_case(request,case_id,write=False):
    with storage.database() as con:
        row=con.execute("SELECT state FROM cases WHERE owner=? AND id=?",(request.state.owner,case_id)).fetchone()
        need(row,"Case not found in this session.",404)
        c=json.loads(row[0])
        yield con,c
        if write:
            storage.save(con,c)


def find(items,key):
    item=next((x for x in items if x["id"]==key),None)
    need(item,"Record not found in this case.",404)
    return item


def public(c):
    out={k:v for k,v in c.items() if not k.startswith("_")}
    if not out["letter"]:
        relevant=[r for r in c["runs"] if r["outcome"] in {"FAIL","REGRESSION_DETECTED"}]
        if relevant:
            r=relevant[-1]
            out["letter"]=(f"Regarding case {c['reference']}, please review the report dated {r['date']}. "
                           +r["reason"]+" Please confirm the account details and your next steps in writing.")
    return out


def decide_rule(c,r,status,by):
    """Resume the rule's LangGraph review and apply the decision it recorded, exactly once."""
    decision=resume_review(c,r,{"status":status,"by":by})
    if r["status"]!=decision["status"]:
        r.update(status=decision["status"],approval=decision["by"] if decision["status"]=="approved" else None)
        storage.audit(c,"Rule "+r["status"],rule_id=r["id"],version=r["version"],review_id=r["review_id"])


def cited(doc,p):
    need(1<=p.page<=len(doc["pages"]) and p.quote in doc["pages"][p.page-1]["text"],
         "Select an exact passage from the cited page.")


@app.get("/api/health")
def health():
    with storage.database() as con:
        con.execute("SELECT 1")
    return {"status":"ok"}


@app.get("/api/evaluation")
def evaluation():
    target=Path(__file__).resolve().parents[1]/"evaluation"/"results.json"
    if target.is_file():
        return json.loads(target.read_text(encoding="utf-8-sig"))
    return {"status":"pending"}


@app.get("/api/cases")
def list_cases(request:Request):
    with storage.database() as con:
        rows=con.execute("SELECT state FROM cases WHERE owner=? ORDER BY touched DESC",(request.state.owner,))
        return {"cases":[public(json.loads(row[0])) for row in rows]}


@app.post("/api/cases")
def create(body:NewCase,request:Request):
    with storage.database() as con:
        return public(storage.init_case(con,request.state.owner,body.name,body.reference))


@app.post("/api/demo")
def demo(request:Request):
    with storage.database() as con:
        rows=con.execute("SELECT state FROM cases WHERE owner=?",(request.state.owner,))
        for (raw,) in rows:
            c=json.loads(raw)
            if c["demo"]:
                return public(c)
        c=storage.init_case(con,request.state.owner,"Aarav Sharma","CG-1042",True)
        for name,blob in demo_sources():
            ingest(con,c,blob,name,offline=True)
        for rule in c["rules"]:
            rule["reporting_window_days"]=0
            decide_rule(c,rule,"approved","Fictional advisor • seeded demonstration")
        storage.audit(c,"Synthetic advisor approved the lender commitment")
        recompute(c)
        storage.save(con,c)
        return public(c)


@app.get("/api/cases/{case_id}")
def get_case(case_id:str,request:Request):
    with load_case(request,case_id) as (_,c):
        return public(c)


@app.delete("/api/cases/{case_id}")
def delete_case(case_id:str,request:Request):
    with load_case(request,case_id) as (con,c):
        con.execute("DELETE FROM cases WHERE id=?",(case_id,))
        storage.purge_checkpoints(con)
        return {"deleted":True}


@app.post("/api/cases/{case_id}/demo-reset")
def rewind(case_id:str,request:Request):
    with load_case(request,case_id,True) as (_,c):
        need(c["demo"],"Only a fictional demo case can be rewound.")
        for r in c["rules"]:
            r.update(status="pending",approval=None)
            open_review(c,r)
        c["summary"]=c["letter"]=""
        c["decisions"]={}
        storage.audit(c,"Demo approval rewound")
        recompute(c)
        return public(c)


@app.post("/api/cases/{case_id}/documents")
def upload(case_id:str,request:Request,file:UploadFile=File(...),consent:bool=Form(False),external:bool=Form(False)):
    need(consent,"Consent is required to process this file.")
    with load_case(request,case_id,True) as (con,c):
        need(not c["demo"],"Create a separate case to upload your documents.")
        blob=file.file.read(MAX_BYTES+1)
        ingest(con,c,blob,file.filename or "",external)
        return public(c)


@app.get("/api/cases/{case_id}/documents/{doc_id}/file")
def file_response(case_id:str,doc_id:str,request:Request):
    with load_case(request,case_id) as (con,c):
        doc=find(c["documents"],doc_id)
        blob=con.execute("SELECT content FROM documents WHERE case_id=? AND id=?",(case_id,doc_id)).fetchone()[0]
        return Response(blob,media_type="application/pdf" if doc["method"]=="pdf_text" else "text/plain",
                        headers={"Content-Security-Policy":"sandbox"})


@app.post("/api/cases/{case_id}/documents/{doc_id}/coverage")
def confirm_coverage(case_id:str,doc_id:str,body:Citation,request:Request):
    with load_case(request,case_id,True) as (_,c):
        doc=find(c["documents"],doc_id)
        cited(doc,body)
        need(doc["kind"]=="report" and not doc.get("error") and not doc.get("coverage_error"),"Resolve partial coverage or extraction errors first.")
        need(doc["accounts"] or doc.get("count")==0,"Provide a report with a readable account section.")
        doc.update(coverage="complete",coverage_confirmation=body.model_dump())
        storage.audit(c,"Advisor confirmed all-account coverage",doc_id=doc_id,**body.model_dump())
        recompute(c)
        return public(c)


@app.patch("/api/cases/{case_id}/documents/{doc_id}/fields/{index}")
def edit_field(case_id:str,doc_id:str,index:int,body:Edit,request:Request):
    with load_case(request,case_id,True) as (_,c):
        doc=find(c["documents"],doc_id)
        need(0<=index<len(doc["fields"]),"Field not found.",404)
        f=doc["fields"][index]
        need(f["key"] not in {"identifier","enquiry"},"Use documentary account linkage for identifier changes.")
        val=normalize(f["key"],body.value)
        need(val is not None,"Enter a supported value for this field.")
        before=f["value"]
        f.update(value=val,status="advisor_corrected")
        target=doc if f["account_index"]<0 else doc["accounts"][f["account_index"]]
        target[f["key"]]=val
        if doc["kind"]=="report":
            doc.pop("coverage_confirmation",None)
            refresh_coverage(doc)
        storage.audit(c,"Corrected extracted field",doc_id=doc_id,field=f["key"],before=before,after=val,page=f["page"])
        recompute(c)
        return public(c)


@app.patch("/api/cases/{case_id}/rules/{rule_id}")
def edit_rule(case_id:str,rule_id:str,body:RulePatch,request:Request):
    with load_case(request,case_id,True) as (_,c):
        r=find(c["rules"],rule_id)
        changes=body.model_dump(exclude_unset=True)
        need(bool(changes),"No rule changes supplied.")
        if "type" in changes:
            need(changes["type"] in TYPES,"Unsupported rule type.")
        if "field" in changes:
            need(changes["field"] in FIELDS,"Unsupported account field.")
        if changes.get("effective_date"):
            changes["effective_date"]=normalize("date",changes["effective_date"])
            need(changes["effective_date"],"Enter a valid date.")
        if changes.get("bureau"):
            changes["bureau"]=normalize("bureau",changes["bureau"])
        target=changes.pop("status",None)
        revised=any(r.get(k)!=v for k,v in changes.items())
        if revised:
            storage.audit(c,"Rule revised",prior_version=dict(r),previous_runs=[run for run in c["runs"] if run["rule_id"]==r["id"]])
            r["version"]+=1
        r.update(changes)
        if revised or (target and r["status"] not in {"pending",target}):
            r.update(status="pending",approval=None)
            open_review(c,r)
            storage.audit(c,"Rule pending",rule_id=rule_id,version=r["version"],review_id=r["review_id"])
        if target=="approved":
            need(r.get("source_date"),"A dated supporting document is required. Correct the extracted date first.")
            original,account=origin_for(r,c["documents"])
            need(original or r["type"].startswith("INCORRECT_ENQUIRY"),"The prior report must establish an unambiguous original account.")
            if original:
                r["bureau"]=r.get("bureau") or original.get("bureau")
                r["borrower"]=r.get("borrower") or original.get("borrower")
            need(r.get("bureau") and r.get("borrower"),"The rule needs borrower and bureau scope.")
            r["policy_version"]="review-window-v1"
            r["reporting_window_days"]=max(0,int(os.getenv("CG_REPORTING_WINDOW_DAYS","0")))
        if target in {"approved","rejected"}:
            decide_rule(c,r,target,"Advisor")
        recompute(c)
        return public(c)


@app.post("/api/cases/{case_id}/links")
def link(case_id:str,body:Link,request:Request):
    with load_case(request,case_id,True) as (_,c):
        d=find(c["documents"],body.doc_id)
        cited(d,body)
        need(d["kind"] in {"noc","lender_letter"},"Cite a lender document that links the two identifiers.")
        old,new=canon(body.old_identifier),canon(body.new_identifier)
        need(old and new and old!=new and old in canon(body.quote) and new in canon(body.quote),
             "A cited passage must explicitly include both different identifiers.")
        ref=body.model_dump()
        if ref not in c["links"]:
            c["links"].append(ref)
            storage.audit(c,"Advisor confirmed identifier linkage",**ref)
        recompute(c)
        return public(c)


@app.post("/api/cases/{case_id}/notes")
def note(case_id:str,body:Note,request:Request):
    with load_case(request,case_id,True) as (_,c):
        c["notes"].append(body.text)
        storage.audit(c,"Advisor added a note")
        return public(c)


@app.patch("/api/cases/{case_id}/report")
def edit_report(case_id:str,body:ReportPatch,request:Request):
    with load_case(request,case_id,True) as (_,c):
        c.update(body.model_dump(exclude_none=True))
        storage.audit(c,"Advisor updated investigation")
        return public(c)


@app.post("/api/cases/{case_id}/findings/{run_id}")
def decide(case_id:str,run_id:str,body:FindingDecision,request:Request):
    with load_case(request,case_id,True) as (_,c):
        find(c["runs"],run_id)
        c["decisions"][run_id]=body.model_dump()
        storage.audit(c,"Advisor reviewed finding",run_id=run_id,**body.model_dump())
        return public(c)


@app.get("/api/cases/{case_id}/report.pdf")
def report_pdf(case_id:str,request:Request):
    with load_case(request,case_id) as (_,c):
        return Response(pdf_bytes("Investigation report",report_text(c),case_ref=c["reference"],synthetic=c["demo"]),
                        media_type="application/pdf",headers={"Content-Disposition":'attachment; filename="creditguard-investigation.pdf"'})


@app.get("/api/cases/{case_id}/compare")
def diff(case_id:str,left:str,right:str,request:Request):
    with load_case(request,case_id) as (_,c):
        a,b=find(c["documents"],left),find(c["documents"],right)
        need(a["kind"]==b["kind"]=="report","Select two credit reports.")
        need(left!=right,"Select different snapshots.")
        changes=compare(a,b,c["links"])
        for run in c["runs"]:
            if run["doc_id"]==right and run["outcome"]=="REGRESSION_DETECTED":
                rule=find(c["rules"],run["rule_id"])
                for change in changes:
                    if canon(change["identifier"])==canon(rule["account"]):
                        change.update(category="regression",reason=run["reason"])
        return {"left":left,"right":right,"changes":changes}

