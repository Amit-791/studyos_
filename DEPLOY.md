# Putting StudyOS online (free)

You need three free accounts. Do the steps in this order. Take your time; each step is small.

| Part | Service | Why |
|---|---|---|
| Database | **Neon** (neon.tech) | Free Postgres, no 30-day expiry |
| Backend | **Render** (render.com) | Runs the FastAPI server |
| Website | **Vercel** (vercel.com) | Hosts the React app |

Put the project on GitHub first (a private repo is fine). Do **not** upload `.env` or `studyos.db`.

## 1. Database (Neon)
1. Sign up at neon.tech and create a project (any name, nearest region).
2. Copy the **connection string** (starts with `postgresql://`). Keep it secret.

## 2. Backend (Render)
1. Render → New → **Blueprint** → pick your GitHub repo. It reads `render.yaml`.
2. When asked, fill in:
   - `DATABASE_URL` = the Neon string
   - `ALLOWED_ORIGINS` and `FRONTEND_URL` = leave a placeholder for now (`https://example.com`), we fix it in step 4
3. Deploy. When it is live, open `https://<your-service>.onrender.com/health`. You should see `{"status":"ok"}`.
   Database tables are created automatically on every start (`alembic upgrade head`).

## 3. Website (Vercel)
1. Vercel → Add New → Project → same repo. Set **Root Directory** to `frontend`.
2. Add environment variable `VITE_API_URL` = your Render address (no trailing slash).
3. Deploy. Note your address, e.g. `https://studyos.vercel.app`.

## 4. Connect them
In Render → your service → Environment, set both `ALLOWED_ORIGINS` and `FRONTEND_URL` to your Vercel address (no trailing slash). Save; Render redeploys. Open the site and sign up.

## 5. Accounts (no email needed)
StudyOS uses a **username and password**. There is no email to verify. When someone signs up they get a one-time **recovery code**; it is the only way to reset a forgotten password. Tell your classmates to save it (a screenshot is fine). If a classmate loses both the password and the code, you can reset their account yourself in the database.

## 6. Install as an app (PWA)
Open the Vercel site on your phone in Chrome → menu → **Install app** / **Add to Home screen**. On a laptop, use the install icon in the address bar.

## Free-tier limits to know
- Render free server **sleeps after 15 minutes idle**; the first visit afterwards takes about a minute. 750 free hours per month.
- Neon free: 1 GB, database pauses after 5 minutes idle and wakes on the next request.
- Rate limits are kept in memory, so keep a single backend instance.

## Before inviting classmates
- Never reuse the `SECRET_KEY` from your laptop; Render generates a new one.
- Try signup (save the recovery code), the forgot-password page, and the plan page yourself on the live site first.
