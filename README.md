# Pulse

Pulse is a modular workspace for companies. Teams can invite members, manage permissions, enable modules, and track subscriptions. The Django backend discovers plugins at startup and registers their API routes under `/api/plugins/`. The web client uses React, TypeScript, and Vite.

## Local development

Install Python 3.12+, Node.js 22.12+ with npm, and PostgreSQL. Create a PostgreSQL database and a role that owns it. The commands below use PowerShell and start in the repository root.

### Backend

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt -e packages/pulse-plugin-sdk
```

Add these values to the root `.env`, using your local database credentials and a unique Django secret. Django loads this file with precedence over shell variables.

```dotenv
SECRET_KEY=replace-with-a-random-secret
DB_NAME=pulse
DB_USER=pulse
DB_PASSWORD=replace-with-your-local-password
DB_HOST=localhost
DB_PORT=5432
FRONTEND_URL=http://localhost:5173
CELERY_TASK_ALWAYS_EAGER=true
```

Apply migrations and start Django.

```powershell
.\.venv\Scripts\python.exe backend/manage.py migrate
.\.venv\Scripts\python.exe backend/manage.py runserver
```

The API runs at http://localhost:8000/api/. To access [Django admin](http://localhost:8000/admin/), run `.\.venv\Scripts\python.exe backend/manage.py createsuperuser` in another terminal.

### Frontend

Set `VITE_API_BASE_URL=http://localhost:8000/api` in `frontend/.env`. Open a second terminal at the repository root.

```powershell
cd frontend
npm ci
npm run dev
```

Open [Pulse](http://localhost:5173).

## Integrations

- **Google sign-in** uses the same OAuth client ID in the root `GOOGLE_CLIENT_ID` and the frontend `VITE_GOOGLE_CLIENT_ID`.
- **Email verification and password resets** use `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, and `DEFAULT_FROM_EMAIL` in the root environment file.
- **Razorpay** reads `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, and `RAZORPAY_WEBHOOK_SECRET` from the root environment file.

## Background tasks

The local configuration above runs tasks immediately. To process queued and scheduled jobs, start Redis at `redis://localhost:6379/0`, set `CELERY_TASK_ALWAYS_EAGER=false`, and restart Django. Run each command in a separate terminal from `backend/`.

```powershell
..\.venv\Scripts\celery.exe -A config worker --pool=solo --loglevel=info
```

```powershell
..\.venv\Scripts\celery.exe -A config beat --loglevel=info
```

## Development checks

Run the Django tests from `backend/`. The PostgreSQL role needs permission to create a test database.

```powershell
..\.venv\Scripts\python.exe manage.py test
```

Run linting and the production build from `frontend/`.

```powershell
npm run lint
npm run build
```
