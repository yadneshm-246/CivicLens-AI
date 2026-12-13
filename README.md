# CivicLens AI

A clean, full-stack civic issue reporting and management MVP for hackathons.

## Features
- Citizen issue reporting with photo upload and GPS coordinates
- AI-assisted category/severity analysis (Gemini Vision when configured; safe demo fallback otherwise)
- Duplicate issue detection by nearby location and category
- Automatic priority scoring
- Citizen and authority dashboards
- Complaint status updates and activity history
- Interactive issue map (OpenStreetMap via Leaflet)
- SQLite database by default; PostgreSQL can be configured later

## Run locally

### 1. Backend
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```
Backend: http://127.0.0.1:8000  
API docs: http://127.0.0.1:8000/docs

### 2. Frontend
Open a second terminal:
```bash
cd frontend
npm install
npm run dev
```
Frontend: http://localhost:5173

## Optional AI setup
Copy `backend/.env.example` to `backend/.env` and add a Gemini API key:
```env
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-2.0-flash
```
Without a key, the app uses a clearly labelled demo analysis mode so the complete workflow remains testable.

## Demo flow for judges
1. Open the app and select **Report an issue**.
2. Upload a road/garbage/streetlight image and submit a location.
3. Show the generated category, severity, priority and possible duplicate match.
4. Open **Authority dashboard**, update status to In Progress or Resolved.
5. Return to **Overview** and show the updated metrics and map.

## Important
This is a hackathon MVP, not an official municipal service. Reports are stored locally in the backend database. Verify AI classifications and do not use this prototype for emergency dispatch.
