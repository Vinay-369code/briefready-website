import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from briefready_core import phrase_in_text, validate_analysis, fallback_analysis, make_brief

def test_phrase_match_case_insensitive():
    assert phrase_in_text("Build a modern website", "Please BUILD A MODERN WEBSITE today")

def test_confirmed_without_evidence_is_downgraded():
    result = validate_analysis({"items":[{"label":"Payments","status":"Confirmed","evidence":"online payments","category":"features"}]}, "Build a website")
    assert result["items"][0]["status"] == "Unclear"

def test_missing_evidence_is_cleared():
    result = validate_analysis({"items":[{"label":"Deadline","status":"Missing","evidence":"tomorrow"}]}, "Build a website")
    assert result["items"][0]["evidence"] == ""

def test_fallback_flags_vague_terms():
    result = fallback_analysis("Build a modern website quickly for my clothing business.")
    statuses = {(x["label"], x["status"]) for x in result["items"]}
    assert any("modern" in label and status == "Unclear" for label, status in statuses)
    assert any("quickly" in label and status == "Unclear" for label, status in statuses)

def test_brief_has_review_warning():
    brief = make_brief([], "A project request.")
    assert "DRAFT FOR REVIEW" in brief
    assert "must review and approve" in brief
