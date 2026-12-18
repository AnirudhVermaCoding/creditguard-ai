import json
import pytest
from benchmark.scenarios import suites
from evaluation.metrics import scores
from evaluation.private import evaluate_manifest


def test_precision_and_abstention_denominators():
    rows=[{"gold":g,"system":s} for g,s in [
        ("FAIL","FAIL"),("PASS","FAIL"),("REGRESSION_DETECTED","INSUFFICIENT_EVIDENCE"),("PASS","PASS")]]
    result=scores(rows)
    assert result["discrepancy"]["precision"] == result["discrepancy"]["recall"] == .5
    assert result["regression"]["precision"] is None
    assert result["regression"]["recall"] == 0
    assert result["abstention_rate"] == .25


def test_splits_exclude_family_and_layout_overlap():
    groups=suites()
    main,held=groups["synthetic_stress"],groups["held_out_templates"]
    for key in ["family","layout","id"]:
        assert not {c[key] for c in main} & {c[key] for c in held}
    assert len(main)>=100


def test_private_data_stays_out_of_aggregates(tmp_path):
    text="Consumer credit report\nBureau: CIBIL\nBorrower: Fictional Private Example\nReport date: 2025-10-01\nCoverage: All accounts\nTotal accounts: 1\nLender: Imaginary Bank\nAccount number: XX1111\nAccount type: Personal loan\nCurrent balance: INR 0"
    (tmp_path/"example.txt").write_text(text, encoding="utf-8")
    manifest={"consent":True,"reports":[{"file":"example.txt","expected_fields":[
        {"field":"balance","account_index":0,"value":0},{"field":"bureau","value":"CIBIL"}]}],
        "checks":[{"source_report_index":0,"origin_account_index":0,"report_indices_in_date_order":[0],
                   "approved_rule":{"type":"OUTSTANDING_BALANCE_EQUALS","expected":0,"bureau":"CIBIL",
                      "borrower":"Fictional Private Example"},"expected_final_outcome":"PASS"}]}
    path=tmp_path/"labels.json"
    path.write_text(json.dumps(manifest),encoding="utf-8")
    output=evaluate_manifest(path)
    assert output["verification"]["outcome_accuracy"]==1
    assert output["field_extraction"]["balance"]["correct"]==1
    assert "Private Example" not in json.dumps(output)
    manifest["consent"]=False
    path.write_text(json.dumps(manifest),encoding="utf-8")
    with pytest.raises(ValueError):
        evaluate_manifest(path)
