# MECognito

**Stay unknown. Feel connected.**

Anonymous, real-time 1-to-1 chat platform built for the Mymensingh Engineering College (MEC) community.

## Structure

- `frontend/` — Next.js (App Router, TypeScript, Tailwind CSS)
- `backend/` — FastAPI (REST + WebSockets)

## Quick Start

### Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```
