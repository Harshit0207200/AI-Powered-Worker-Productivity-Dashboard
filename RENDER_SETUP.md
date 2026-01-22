# 🚀 Manual Render Setup (Recommended)

## Step-by-Step Guide to Deploy on Render

### 1. Create PostgreSQL Database

1. Go to [render.com](https://render.com/dashboard)
2. Click **"New +"** → **"PostgreSQL"**
3. Settings:
   - **Name**: `factory-analytics-db`
   - **Database**: `factory_analytics` (auto-filled)
   - **User**: `factory_analytics` (auto-filled)
   - **Region**: Choose closest to you
   - **PostgreSQL Version**: 15 (or latest)
   - **Plan**: **Free**
4. Click **"Create Database"**
5. Wait ~1 minute for database to provision
6. **COPY** the **"Internal Database URL"** (you'll need this in step 2)
   - It looks like: `postgresql://factory_analytics:xxxxx@dpg-xxxxx/factory_analytics`

---

### 2. Create Web Service

1. In Render dashboard, click **"New +"** → **"Web Service"**
2. Click **"Build and deploy from a Git repository"**
3. Connect your GitHub account if needed
4. Select repository: **`AI-Powered-Worker-Productivity-Dashboard`**
5. Click **"Connect"**

---

### 3. Configure Build Settings

**IMPORTANT**: Fill these in EXACTLY as shown:

| Field | Value |
|-------|-------|
| **Name** | `factory-analytics-api` (or your choice) |
| **Region** | Same as your PostgreSQL database |
| **Branch** | `main` |
| **Root Directory** | (leave blank) |
| **Runtime** | **Python 3** |
| **Build Command** | `cd backend && pip install -r requirements.txt` |
| **Start Command** | `cd backend && uvicorn main:app --host 0.0.0.0 --port $PORT` |

---

### 4. Configure Environment Variables

Click **"Advanced"** → **"Add Environment Variable"**

Add these **3 variables**:

| Key | Value |
|-----|-------|
| `DATABASE_URL` | (paste Internal Database URL from step 1) |
| `DEBUG` | `false` |
| `CORS_ORIGINS` | `["*"]` |

---

### 5. Select Plan

- **Instance Type**: Free
- Click **"Create Web Service"**

---

### 6. Wait for Deployment

Render will now:
1. ✅ Clone your repository
2. ✅ Run build command (install dependencies)
3. ✅ Start your application
4. ✅ Give you a URL

**This takes 2-3 minutes.** Watch the logs in real-time.

---

### 7. Test Your Deployment

Once deployed (you'll see "Live" status), your API will be at:
```
https://factory-analytics-api.onrender.com
```
(Or whatever name you chose)

**Test it**:
```powershell
# Health check
curl https://YOUR-APP-NAME.onrender.com/health

# View API docs
start https://YOUR-APP-NAME.onrender.com/docs
```

---

### 8. Seed Demo Data

```powershell
Invoke-WebRequest -Uri "https://YOUR-APP-NAME.onrender.com/api/v1/admin/seed-data" `
  -Method POST `
  -Body '{"num_days": 7, "num_workers": 5, "num_workstations": 3, "events_per_day": 50}' `
  -ContentType "application/json"
```

---

## ✅ Success Checklist

After deployment:
- [ ] Health endpoint returns: `{"status": "healthy"}`
- [ ] API docs accessible at `/docs`
- [ ] Can seed data without errors
- [ ] Database connection working (check logs)

---

## 🐛 Troubleshooting

### Build Fails

**Check**: Build logs in Render dashboard

**Common issues**:
- Wrong build command → Should be: `cd backend && pip install -r requirements.txt`
- Missing dependencies → All are in `backend/requirements.txt`

### App Crashes on Start

**Check**: Application logs (click "Logs" tab)

**Common issues**:
- Database not connected → Verify `DATABASE_URL` is set
- Wrong start command → Should be: `cd backend && uvicorn main:app --host 0.0.0.0 --port $PORT`
- Port binding → Make sure using `$PORT` (Render provides this automatically)

### Database Connection Error

**Error**: `could not connect to server`

**Fix**:
1. Ensure PostgreSQL database is running (green "Available" status)
2. Copy the **Internal Database URL** (not External)
3. Paste it EXACTLY into `DATABASE_URL` environment variable
4. Restart web service (click "Manual Deploy" → "Clear build cache & deploy")

---

## 🔄 Auto-Deploy on Push

Render will automatically redeploy when you push to GitHub:

```powershell
# Make changes locally
git add .
git commit -m "Your changes"
git push

# Render auto-deploys! 🚀
```

---

## 💰 Free Tier Limits

**Render Free Tier**:
- ✅ 750 hours/month (31 days = 744 hours)
- ✅ Sleeps after 15 min of inactivity
- ✅ 512 MB RAM
- ✅ Shared CPU
- ✅ 1 GB PostgreSQL database

**Perfect for portfolios and demos!**

---

## 📊 Monitoring

**View logs**:
- Render Dashboard → Your service → "Logs" tab
- Real-time streaming logs
- Search and filter

**Metrics**:
- CPU usage
- Memory usage
- Request count
- Response times

---

## Next: Deploy Frontend

Once backend is live, update frontend and deploy to Netlify:

1. Edit `frontend/app.js` line 1:
   ```javascript
   const API_BASE_URL = 'https://YOUR-APP-NAME.onrender.com/api/v1';
   ```

2. Go to [netlify.com](https://netlify.com)
3. Drag and drop `frontend` folder
4. Done! Your dashboard is live

---

**You're ready to deploy!** 🎉

Follow the steps above and your API will be live in ~5 minutes.
