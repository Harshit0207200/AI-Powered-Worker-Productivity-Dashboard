# Deployment Guide

## Quick Deploy Options

### Option 1: Render (Recommended - Free Tier Available)

**Steps**:
1. Push code to GitHub
2. Go to [render.com](https://render.com)
3. Click "New +" → "Web Service"
4. Connect your GitHub repo
5. Configure:
   - **Name**: `factory-analytics-api`
   - **Environment**: `Python 3`
   - **Build Command**: `pip install -r backend/requirements.txt`
   - **Start Command**: `cd backend && uvicorn main:app --host 0.0.0.0 --port $PORT`
   - **Environment Variables**:
     ```
     DATABASE_URL=your_postgres_url_here
     DEBUG=false
     ```
6. Click "Create Web Service"

**Get Free Postgres**:
- In Render dashboard, click "New +" → "PostgreSQL"
- Copy the "Internal Database URL"
- Add to your web service as `DATABASE_URL`

---

### Option 2: Railway

**Steps**:
1. Go to [railway.app](https://railway.app)
2. Click "Start a New Project" → "Deploy from GitHub repo"
3. Select your repo
4. Railway auto-detects Python
5. Add Postgres: Click "New" → "Database" → "PostgreSQL"
6. Set environment variables in dashboard:
   ```
   DATABASE_URL=${{Postgres.DATABASE_URL}}
   ```
7. Deploy automatically happens

---

### Option 3: Heroku

**Steps**:
1. Install Heroku CLI: `winget install Heroku.HerokuCLI`
2. Login: `heroku login`
3. Create app:
   ```powershell
   cd "C:\Users\asus\Desktop\biz tech"
   heroku create your-app-name
   heroku addons:create heroku-postgresql:mini
   ```
4. Deploy:
   ```powershell
   git push heroku main
   ```

**Create Procfile** (already included):
```
web: cd backend && uvicorn main:app --host 0.0.0.0 --port $PORT
```

---

## Environment Configuration

### Production Environment Variables

Set these in your deployment platform:

```env
# Database (provided by platform)
DATABASE_URL=postgresql://user:password@host:5432/dbname

# App Settings
DEBUG=false
APP_NAME=Manufacturing Analytics API
APP_VERSION=1.0.0

# API Configuration
API_PREFIX=/api/v1
CORS_ORIGINS=["https://your-frontend-domain.com"]

# Event Processing
LATE_ARRIVAL_WINDOW_HOURS=24
MAX_SEGMENT_DURATION_HOURS=2
DEFAULT_CONFIDENCE_THRESHOLD=0.5
TIMELINE_REBUILD_BATCH_SIZE=1000
```

---

## Database Migration

Before first deploy, initialize the database:

```python
# This runs automatically in main.py lifespan
init_db()  # Creates all tables from SQLAlchemy models
```

For production, add Alembic migrations:
```powershell
pip install alembic
alembic init migrations
alembic revision --autogenerate -m "Initial schema"
alembic upgrade head
```

---

## Frontend Deployment

### Option 1: Netlify (Static Hosting)

1. Go to [netlify.com](https://netlify.com)
2. Drag and drop the `frontend` folder
3. Update `frontend/app.js`:
   ```javascript
   const API_BASE_URL = 'https://your-backend-url.onrender.com/api/v1';
   ```

### Option 2: Vercel

```powershell
npm install -g vercel
cd frontend
vercel deploy
```

### Option 3: GitHub Pages

1. In your repo, go to Settings → Pages
2. Set source to `main` branch, `/frontend` folder
3. Update API URL in `app.js`

---

## Pre-Deployment Checklist

- [ ] Push code to GitHub
- [ ] Remove debug mode (`DEBUG=false`)
- [ ] Set proper CORS origins (remove `*`)
- [ ] Use Postgres instead of SQLite
- [ ] Set secure environment variables
- [ ] Test health endpoint: `GET /health`
- [ ] Verify API docs are accessible: `GET /docs`
- [ ] Add authentication to admin endpoints
- [ ] Set up monitoring (optional)

---

## Testing Production Deployment

After deployment:

```powershell
# Health check
curl https://your-app.onrender.com/health

# Seed data
curl -X POST https://your-app.onrender.com/api/v1/admin/seed-data `
  -H "Content-Type: application/json" `
  -d '{"num_days": 7, "num_workers": 5, "num_workstations": 3, "events_per_day": 50}'

# Get metrics
curl https://your-app.onrender.com/api/v1/metrics/factory?start_time=2024-01-01T00:00:00&end_time=2024-12-31T23:59:59
```

---

## Troubleshooting

### Port Binding Issues
- Use `$PORT` environment variable (platforms provide this)
- Command: `uvicorn main:app --host 0.0.0.0 --port $PORT`

### Database Connection Errors
- Ensure `DATABASE_URL` is set correctly
- Postgres URL format: `postgresql://user:pass@host:5432/dbname`
- Check SSL settings if required

### CORS Errors
- Update `CORS_ORIGINS` in environment variables
- Format: `["https://frontend-domain.com"]`

---

## Cost Estimates

| Platform | Free Tier | Postgres | Monthly Cost |
|----------|-----------|----------|--------------|
| Render | 750 hrs | 1GB free | $0 |
| Railway | $5 credit | Included | $0-5 |
| Heroku | No (paid) | $5/mo | $12+ |

**Recommendation**: Start with Render free tier, upgrade as needed.
