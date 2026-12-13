import os, json, re
import httpx

CATEGORIES = ["Road damage", "Garbage", "Streetlight", "Water leakage", "Drainage", "Other"]

def _fallback(text: str):
    t = text.lower()
    rules = [
        (["pothole", "road", "crack", "hole", "broken road"], "Road damage", "High"),
        (["garbage", "waste", "rubbish", "trash", "dump"], "Garbage", "Medium"),
        (["streetlight", "street light", "lamp", "dark road"], "Streetlight", "Medium"),
        (["water", "leak", "pipe", "overflow"], "Water leakage", "High"),
        (["drain", "sewage", "blocked"], "Drainage", "High"),
    ]
    for words, category, severity in rules:
        if any(w in t for w in words):
            return {"category": category, "severity": severity,
                    "summary": f"Possible {category.lower()} issue detected from the submitted description.",
                    "confidence": 0.72, "mode": "Demo analysis"}
    return {"category": "Other", "severity": "Low",
            "summary": "Issue needs manual review by the civic team.",
            "confidence": 0.50, "mode": "Demo analysis"}

async def analyze_issue(text: str, image_path: str | None = None):
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        return _fallback(text)
    # Gemini REST API; image is optional.
    model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
    parts = [{"text": "Classify this civic complaint. Return ONLY JSON with keys category, severity, summary. "
                       "category must be one of Road damage, Garbage, Streetlight, Water leakage, Drainage, Other. "
                       "severity must be Low, Medium, or High. Complaint: " + text}]
    if image_path and os.path.exists(image_path):
        import base64, mimetypes
        mime = mimetypes.guess_type(image_path)[0] or "image/jpeg"
        with open(image_path, "rb") as f:
            encoded = base64.b64encode(f.read()).decode()
        parts.append({"inline_data": {"mime_type": mime, "data": encoded}})
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
    try:
        async with httpx.AsyncClient(timeout=25) as client:
            response = await client.post(url, json={"contents": [{"parts": parts}]})
            response.raise_for_status()
            raw = response.json()["candidates"][0]["content"]["parts"][0]["text"]
            match = re.search(r"\{.*\}", raw, re.S)
            data = json.loads(match.group(0) if match else raw)
            category = data.get("category", "Other")
            severity = data.get("severity", "Low")
            if category not in CATEGORIES: category = "Other"
            if severity not in ["Low", "Medium", "High"]: severity = "Low"
            return {"category": category, "severity": severity,
                    "summary": data.get("summary", "AI analysis completed."),
                    "confidence": 0.90, "mode": "Gemini AI"}
    except Exception:
        result = _fallback(text)
        result["mode"] = "Fallback analysis (AI service unavailable)"
        return result

def priority_score(severity: str, duplicate_count: int):
    base = {"Low": 25, "Medium": 55, "High": 80}.get(severity, 25)
    return min(100, base + min(duplicate_count * 5, 20))
