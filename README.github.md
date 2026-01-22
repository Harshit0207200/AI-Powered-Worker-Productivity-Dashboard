# Manufacturing Analytics System

> **Production-grade analytics backend for AI-powered manufacturing productivity**

[![Backend CI](https://github.com/YOUR_USERNAME/YOUR_REPO/workflows/Backend%20CI/badge.svg)](https://github.com/YOUR_USERNAME/YOUR_REPO/actions)

## 🚀 Quick Start

```powershell
# Clone and setup
git clone https://github.com/YOUR_USERNAME/YOUR_REPO.git
cd YOUR_REPO

# Start backend
cd backend
pip install -r requirements.txt
python run.py

# Open dashboard
start frontend/index.html
```

## 📊 Live Demo

- **API Docs**: http://localhost:8000/docs
- **Dashboard**: Open `frontend/index.html` in browser
- **Health Check**: http://localhost:8000/health

## 🏗️ Architecture

Two-layer data model ensuring correctness:
- **Raw Events** (immutable): Append-only source of truth
- **Event Durations** (derived): Optimized for metrics queries

All metrics computed from derived timelines with O(log n) indexed lookups.

## 📖 Documentation

- [**Deployment Guide**](DEPLOYMENT.md) - Deploy to Render, Railway, or Heroku
- [**Full Documentation**](README.md) - Complete system docs
- [**API Reference**](http://localhost:8000/docs) - Interactive Swagger docs

## 🎯 Key Features

✅ Event ingestion with out-of-order handling
✅ Real-time timeline reconstruction
✅ Worker, workstation, and factory-level metrics
✅ Confidence-based filtering
✅ Docker + Postgres ready
✅ Production-grade error handling

## 🔧 Tech Stack

- **Backend**: FastAPI, SQLAlchemy, Pydantic
- **Database**: SQLite (dev) / Postgres (prod)
- **Frontend**: Vanilla JS (no bloat)
- **Deploy**: Docker, Render, Railway, Heroku

## 📦 Project Structure

```
biz tech/
├── backend/
│   ├── api/          # FastAPI routes
│   ├── engine/       # Ingestion + metrics logic
│   ├── database/     # SQLAlchemy models
│   ├── config.py     # Environment config
│   └── main.py       # App entry point
├── frontend/
│   ├── index.html    # Dashboard
│   ├── app.js        # API integration
│   └── styles.css    # Styling
├── .github/          # CI/CD workflows
├── DEPLOYMENT.md     # Deployment guide
└── README.md         # This file
```

## 🚢 Deploy to Production

See [DEPLOYMENT.md](DEPLOYMENT.md) for step-by-step guides.

**Quick Deploy to Render** (Free Tier):
1. Push to GitHub
2. Connect at [render.com](https://render.com)
3. Add Postgres database
4. Deploy!

## 📝 License

MIT License - feel free to use for interviews, portfolios, or production.

---

**Built with**: Production-grade patterns, interview-ready explanations, zero AI smell 🎯
