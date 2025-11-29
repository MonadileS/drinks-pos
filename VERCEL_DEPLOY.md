# Vercel Deployment Guide

## 🚀 Deploy to Vercel

### Option 1: Using Vercel CLI (Recommended)

1. **Install Vercel CLI**
```bash
npm install -g vercel
```

2. **Login to Vercel**
```bash
vercel login
```

3. **Deploy**
```bash
vercel
```

4. **Deploy to Production**
```bash
vercel --prod
```

### Option 2: Using Vercel Dashboard

1. Go to [vercel.com](https://vercel.com)
2. Click "Add New Project"
3. Import your Git repository
4. Vercel will auto-detect settings
5. Click "Deploy"

## ⚙️ Important Configuration

### Environment Variables (Optional)
If you need to set environment variables:

```bash
vercel env add FLASK_ENV
# Enter: production
```

### Database Note
- SQLite doesn't work on Vercel (serverless resets)
- For production, use **PostgreSQL** or **MySQL**
- Data will reset on each deployment with SQLite

### Static Files
All files in `/static/` and `/lcbo_data_instant/` are included.

## 📦 What's Included in Deployment

- ✅ Flask app (app.py)
- ✅ All templates (templates/)
- ✅ Static files (static/)
- ✅ LCBO data (lcbo_data_instant/)
- ✅ Hardware module (pos_hardware.py)
- ✅ Auto-import script (import_lcbo_data.py)
- ✅ All dependencies (requirements.txt)

## 🔧 After Deployment

### First Time Setup
1. Visit your Vercel URL
2. Database will be created automatically
3. LCBO data imports automatically on first run
4. Default login: `admin` / `admin123`

### Custom Domain (Optional)
```bash
vercel domains add yourdomain.com
```

## 🐛 Troubleshooting

**Issue: No products showing**
- SQLite resets on Vercel (serverless)
- Solution: Use PostgreSQL

**Issue: Images not loading**
- Check `/static/img/` folder exists
- Ensure images are in git

**Issue: Build fails**
- Check `vercel.json` is present
- Verify `requirements.txt` is valid
- Check Python version in `runtime.txt`

## 📱 Testing Deployment

After deployment:
```bash
curl https://your-project.vercel.app
```

## 🔄 Update Deployment

```bash
git add .
git commit -m "Update"
git push
vercel --prod
```

---

**Need Help?** Check [Vercel Python docs](https://vercel.com/docs/functions/serverless-functions/runtimes/python)

