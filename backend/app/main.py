import os, uuid, math
from pathlib import Path
from datetime import datetime
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from sqlalchemy import desc
from dotenv import load_dotenv
from .database import Base, engine, get_db
from .models import Report, ReportEvent
from .schemas import StatusUpdate, ReportOut
from .ai import analyze_issue, priority_score

load_dotenv()
Base.metadata.create_all(bind=engine)
UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

app = FastAPI(title="CivicLens AI API", version="1.0.0")
origin = os.getenv("FRONTEND_ORIGIN", "https://civiclens-ai-ozyj.onrender.com/")
app.add_middleware(CORSMiddleware, allow_origins=[origin, "https://civiclens-ai-ozyj.onrender.com/"],
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")

def distance_km(a, b):
    if None in (a.latitude, a.longitude, b.latitude, b.longitude): return 999
    r = 6371
    p1, p2 = math.radians(a.latitude), math.radians(b.latitude)
    dp = math.radians(b.latitude-a.latitude)
    dl = math.radians(b.longitude-a.longitude)
    x = math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2*r*math.asin(math.sqrt(x))

@app.get("/")
def health():
    return {"message": "CivicLens AI API is running", "docs": "/docs"}

@app.get("/api/reports", response_model=list[ReportOut])
def list_reports(status: str | None = None, category: str | None = None, db: Session = Depends(get_db)):
    q = db.query(Report)
    if status and status != "All": q = q.filter(Report.status == status)
    if category and category != "All": q = q.filter(Report.category == category)
    return q.order_by(desc(Report.created_at)).all()

@app.get("/api/reports/{report_id}", response_model=ReportOut)
def get_report(report_id: int, db: Session = Depends(get_db)):
    report = db.get(Report, report_id)
    if not report: raise HTTPException(404, "Report not found")
    return report

@app.post("/api/reports", response_model=ReportOut)
async def create_report(title: str = Form(...), description: str = Form(...),
                        location: str = Form(...), latitude: float | None = Form(None),
                        longitude: float | None = Form(None),
                        image: UploadFile | None = File(None), db: Session = Depends(get_db)):
    image_url = None
    if image:
        if image.content_type not in ["image/jpeg", "image/png", "image/webp"]:
            raise HTTPException(400, "Upload a JPG, PNG or WEBP image")
        suffix = Path(image.filename or "image.jpg").suffix.lower() or ".jpg"
        filename = f"{uuid.uuid4().hex}{suffix}"
        path = UPLOAD_DIR / filename
        content = await image.read()
        if len(content) > 8 * 1024 * 1024: raise HTTPException(400, "Image must be under 8 MB")
        path.write_bytes(content)
        image_url = f"/uploads/{filename}"
    ai = await analyze_issue(description, str(UPLOAD_DIR / image_url.split("/")[-1]) if image_url else None)
    candidate = db.query(Report).filter(Report.category == ai["category"]).all()
    duplicate = None
    nearby_count = 0
    for old in candidate:
        if distance_km(old, type("Loc", (), {"latitude": latitude, "longitude": longitude})()) <= 0.5:
            nearby_count += 1
            if duplicate is None: duplicate = old.id
    score = priority_score(ai["severity"], nearby_count)
    report = Report(title=title, description=description, location=location,
                    latitude=latitude, longitude=longitude, image_url=image_url,
                    category=ai["category"], severity=ai["severity"], priority=score,
                    duplicate_of=duplicate, ai_note=f'{ai["summary"]} ({ai["mode"]}, confidence {ai["confidence"]:.0%})')
    db.add(report); db.commit(); db.refresh(report)
    db.add(ReportEvent(report_id=report.id, status="Reported", note="Complaint submitted")); db.commit()
    return report

@app.patch("/api/reports/{report_id}/status", response_model=ReportOut)
def update_status(report_id: int, payload: StatusUpdate, db: Session = Depends(get_db)):
    allowed = ["Reported", "Acknowledged", "In Progress", "Resolved", "Rejected"]
    if payload.status not in allowed: raise HTTPException(400, "Invalid status")
    report = db.get(Report, report_id)
    if not report: raise HTTPException(404, "Report not found")
    report.status = payload.status
    db.add(ReportEvent(report_id=report.id, status=payload.status, note=payload.note or f"Status changed to {payload.status}"))
    db.commit(); db.refresh(report)
    return report

@app.get("/api/reports/{report_id}/history")
def report_history(report_id: int, db: Session = Depends(get_db)):
    if not db.get(Report, report_id): raise HTTPException(404, "Report not found")
    events = db.query(ReportEvent).filter(ReportEvent.report_id == report_id).order_by(ReportEvent.created_at).all()
    return [{"id": e.id, "status": e.status, "note": e.note, "created_at": e.created_at} for e in events]

@app.get("/api/stats")
def stats(db: Session = Depends(get_db)):
    reports = db.query(Report).all()
    return {"total": len(reports), "pending": sum(r.status in ["Reported", "Acknowledged"] for r in reports),
            "in_progress": sum(r.status == "In Progress" for r in reports),
            "resolved": sum(r.status == "Resolved" for r in reports),
            "high_priority": sum(r.priority >= 80 for r in reports),
            "categories": {c: sum(r.category == c for r in reports) for c in
                           ["Road damage", "Garbage", "Streetlight", "Water leakage", "Drainage", "Other"]}}

@app.get("/api/events")
def events(db: Session = Depends(get_db)):
    return [{"id": e.id, "report_id": e.report_id, "status": e.status, "note": e.note,
             "created_at": e.created_at} for e in db.query(ReportEvent).order_by(desc(ReportEvent.created_at)).limit(20).all()]
