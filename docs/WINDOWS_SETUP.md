# Windows PowerShell Setup Guide (`docs/WINDOWS_SETUP.md`)

## 1. Python Virtual Environment & Backend Dependencies
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

## 2. Frontend Dependencies
```powershell
Set-Location frontend
npm install
Set-Location ..
```

## 3. Environment Configuration
```powershell
Copy-Item .env.example .env
```

## 4. Start PostgreSQL & Redis (Optional via Docker)
```powershell
docker compose up -d postgres redis
```

## 5. Run Database Migrations
```powershell
Set-Location backend
alembic upgrade head
Set-Location ..
```

## 6. Start Services
- **FastAPI Backend**:
```powershell
uvicorn app.main:app --app-dir backend --reload --port 8000
```
- **Next.js Frontend**:
```powershell
Set-Location frontend
npm run dev
```
- **Legacy Streamlit UI (still operational)**:
```powershell
streamlit run blog_agent_frontend.py
```

## 7. Run Tests & Production Build
```powershell
pytest -v
Set-Location frontend
npm run typecheck
npm test
npm run build
```
