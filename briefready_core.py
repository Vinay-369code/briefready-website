from __future__ import annotations
import json
import os
import re
from typing import Any
import requests

STATUSES = ("Confirmed", "Unclear", "Missing")
VAGUE_TERMS = {
    "modern": "What visual style or reference examples define “modern” for this project?",
    "quickly": "What is the exact deadline or delivery date?",
    "asap": "What date and time should the work be delivered?",
    "simple": "What does “simple” mean in terms of scope, features and design?",
    "user-friendly": "Which user tasks should be especially easy to complete?",
    "professional": "Can you share examples of the professional look and tone you expect?",
    "high quality": "What measurable quality or acceptance criteria should the deliverable meet?",
    "cheap": "What is the approved budget or budget range?",
    "soon": "What is the exact target date?",
    "nice": "What visual or functional qualities would make the result “nice”?",
}

def normalise_text(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def phrase_in_text(phrase: str, source: str) -> bool:
    if not phrase or not source:
        return False
    return re.search(re.escape(phrase.strip()), source, flags=re.IGNORECASE) is not None


def _extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE)
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("The AI provider did not return a JSON object.")
    return json.loads(text[start:end + 1])


def call_llm(request_text: str) -> dict[str, Any]:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not configured.")
    base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    prompt = f"""Analyse the project request below. Do not invent requirements.
Return ONLY valid JSON with this schema:
{{
 "items":[{{"label":"short requirement","status":"Confirmed|Unclear|Missing","evidence":"exact source phrase or empty string","explanation":"brief reason","category":"scope|deadline|features|content|budget|style|other"}}],
 "questions":[{{"question":"one concise client question","priority":"High|Medium|Low","reason":"why it matters"}}],
 "summary":"one sentence based only on explicit facts"
}}
Rules:
- Confirmed only if evidence is an exact phrase in the request.
- Unclear when a detail is mentioned but ambiguous.
- Missing when an important detail is not stated.
- Missing items must have empty evidence.
- Do not claim a feature exists just because it is common.
- Include relevant scope, deliverables, deadline, budget, features, content/ownership and acceptance criteria.
- Keep questions useful and non-duplicative.
PROJECT REQUEST:
{request_text}"""
    response = requests.post(
        f"{base_url}/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": model,
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": "You are a careful requirements analyst. Evidence must come from the user's exact text."},
                {"role": "user", "content": prompt},
            ],
        },
        timeout=(10, 60),
    )
    response.raise_for_status()
    data = response.json()
    return _extract_json(data["choices"][0]["message"]["content"])


def fallback_analysis(source: str) -> dict[str, Any]:
    """Transparent no-key fallback. It never pretends to be an LLM analysis."""
    items: list[dict[str, str]] = []
    lower = source.lower()
    known = [
        ("Project type / deliverable", r"\b(website|web app|mobile app|application|logo|poster|dashboard|software|event|presentation|pcb|robot)\b", "scope"),
        ("Business / project context", r"\b(clothing business|e-commerce|school|college|hospital|restaurant|startup|business|company)\b", "other"),
        ("Deadline", r"\b(by|before|on)\s+(monday|tuesday|wednesday|thursday|friday|saturday|sunday|\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?)\b|\b(within \d+ (?:days?|weeks?))\b", "deadline"),
        ("Budget", r"(?:₹|rs\.?\s*)\s?\d[\d,]*(?:\s*(?:to|-)\s*(?:₹|rs\.?\s*)?\d[\d,]*)?", "budget"),
        ("Page count", r"\b\d+\s+pages?\b", "scope"),
        ("Content owner", r"\b(client|we|our team|you)\s+(?:will|shall)\s+(?:provide|supply|write|create)\s+(?:the )?(?:content|text|photos|images)\b", "content"),
    ]
    for label, pattern, category in known:
        match = re.search(pattern, source, re.I)
        if match:
            items.append({"label": label, "status": "Confirmed", "evidence": match.group(0), "explanation": "Explicitly stated in the request.", "category": category})
    for term, question in VAGUE_TERMS.items():
        m = re.search(r"\b" + re.escape(term) + r"\b", lower)
        if m:
            items.append({"label": f"Ambiguous term: {term}", "status": "Unclear", "evidence": source[m.start():m.end()], "explanation": "The term is present, but its intended meaning is not defined.", "category": "style" if term in ("modern", "nice", "professional") else "deadline"})
    missing_labels = [
        ("Exact scope / deliverables", "scope"),
        ("Deadline / milestones", "deadline"),
        ("Budget", "budget"),
        ("Required features and integrations", "features"),
        ("Content and asset owner", "content"),
        ("Acceptance criteria / final approver", "other"),
    ]
    present_categories = {x["category"] for x in items if x["status"] == "Confirmed"}
    for label, category in missing_labels:
        if category not in present_categories and not any(x["label"] == label for x in items):
            items.append({"label": label, "status": "Missing", "evidence": "", "explanation": "No explicit detail was found in the request.", "category": category})
    questions = [
        {"question": "What are the exact deliverables and required scope?", "priority": "High", "reason": "Defines what must be produced."},
        {"question": "What is the target deadline and are there milestones?", "priority": "High", "reason": "Prevents timing assumptions."},
        {"question": "What is the approved budget or budget range?", "priority": "High", "reason": "Sets practical constraints."},
        {"question": "Which features, integrations or user roles are required?", "priority": "Medium", "reason": "Avoids scope gaps."},
        {"question": "Who will provide content, images and other assets?", "priority": "Medium", "reason": "Clarifies responsibilities."},
        {"question": "Who approves the final deliverable, and what are the acceptance criteria?", "priority": "Medium", "reason": "Makes completion measurable."},
    ]
    for term, question in VAGUE_TERMS.items():
        if re.search(r"\b" + re.escape(term) + r"\b", lower):
            questions.insert(0, {"question": question, "priority": "High" if term in ("quickly", "asap", "soon") else "Medium", "reason": f"Clarifies the vague term “{term}”."})
    return {"items": items, "questions": questions[:8], "summary": "A structured review of the details explicitly present and the decisions still open."}


def validate_analysis(data: dict[str, Any], source: str) -> dict[str, Any]:
    clean_items = []
    for raw in data.get("items", []) if isinstance(data.get("items", []), list) else []:
        if not isinstance(raw, dict):
            continue
        status = str(raw.get("status", "Missing")).title()
        if status not in STATUSES:
            status = "Missing"
        evidence = normalise_text(str(raw.get("evidence", "")))
        label = normalise_text(str(raw.get("label", "Unspecified requirement")))[:160]
        explanation = normalise_text(str(raw.get("explanation", "")))[:500]
        category = str(raw.get("category", "other")).lower()
        if category not in {"scope", "deadline", "features", "content", "budget", "style", "other"}:
            category = "other"
        if status == "Confirmed" and not phrase_in_text(evidence, source):
            status = "Unclear"
            explanation = (explanation + " Evidence phrase could not be verified in the original request; downgraded to Unclear.").strip()
        if status == "Missing":
            evidence = ""
        if status == "Confirmed" and not evidence:
            status = "Unclear"
            explanation = (explanation + " No source phrase supplied; downgraded to Unclear.").strip()
        clean_items.append({"label": label, "status": status, "evidence": evidence, "explanation": explanation, "category": category})
    clean_questions = []
    for q in data.get("questions", []) if isinstance(data.get("questions", []), list) else []:
        if not isinstance(q, dict):
            continue
        question = normalise_text(str(q.get("question", "")))[:300]
        if not question:
            continue
        priority = str(q.get("priority", "Medium")).title()
        if priority not in {"High", "Medium", "Low"}:
            priority = "Medium"
        clean_questions.append({"question": question, "priority": priority, "reason": normalise_text(str(q.get("reason", "")))[:300]})
    return {
        "items": clean_items,
        "questions": clean_questions[:12],
        "summary": normalise_text(str(data.get("summary", "")))[:500],
    }


def make_brief(items: list[dict[str, Any]], summary: str) -> str:
    sections = {s: [x for x in items if x["status"] == s] for s in STATUSES}
    lines = ["PROJECT BRIEF — DRAFT FOR REVIEW", "", "PROJECT OVERVIEW", summary or "Prepared from the supplied project request.", ""]
    lines += ["CONFIRMED DETAILS"]
    lines += [f"- {x['label']} | Evidence: “{x['evidence']}”" for x in sections["Confirmed"]] or ["- None verified."]
    lines += ["", "UNCLEAR DETAILS"]
    lines += [f"- {x['label']} | {x['explanation']}" for x in sections["Unclear"]] or ["- None identified."]
    lines += ["", "MISSING INFORMATION"]
    lines += [f"- {x['label']}" for x in sections["Missing"]] or ["- No missing items identified."]
    lines += ["", "REVIEW NOTE", "This is a draft. The client and project owner must review and approve all requirements before work begins."]
    return "\n".join(lines)


