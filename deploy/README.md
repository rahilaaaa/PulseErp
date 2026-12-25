# Deploying Pulse ERP

Everything needed to run Pulse is in this folder. The application itself is downloaded as two container images from GitHub's registry (`ghcr.io`).

## Requirements

- A Linux server (amd64) with Docker Engine 25 or newer and Docker Compose 2.24 or newer
- A domain name and an HTTPS reverse proxy or load balancer, which you provide
- A GitHub account with read access to the `pulse-backend` and `pulse-web` packages
- An SMTP account. New users must confirm their email address before they can log in.

## What runs

| Service | Purpose |
|---|---|
| `web` | Website, and the only service with an open port. Passes API and WebSocket traffic to `backend`. |
| `backend` | API and live notifications. Applies database migrations when it starts. |
| `worker` | Background jobs and emails |
| `beat` | Job scheduler |
| `db` | PostgreSQL 18 |
| `redis` | Job queue and live notifications |

Run one `backend` and one `beat` only. Two backends could apply migrations at the same time, and two schedulers would send jobs twice.

## First start

1. Log in to the registry with a GitHub personal access token (classic) that has only the `read:packages` scope. Paste the token when asked for a password.

   ```sh
   docker login ghcr.io -u YOUR_GITHUB_USERNAME
   ```

2. Create the settings file and fill it in. Each setting is explained inside.

   ```sh
   cp .env.example .env
   chmod 600 .env
   ```

3. Start Pulse. The first start takes a few minutes.

   ```sh
   docker compose up -d
   docker compose ps
   ```

   `web`, `backend`, `db` and `redis` should show `healthy`. `worker` and `beat` show `Up`.

4. Create the first administrator.

   ```sh
   docker compose exec backend python manage.py createsuperuser
   ```

5. Set up the HTTPS proxy (next section), then open your domain and log in. The Django admin is at `/admin/`.

## HTTPS proxy

Pulse serves plain HTTP on `PULSE_PORT`. **Logging in works only through HTTPS**, because its cookies are HTTPS-only.

The proxy must:

- Forward everything to `PULSE_PORT` and keep the original `Host` header
- Set `X-Forwarded-Proto` to `https`, replacing any value sent by the client
- Support WebSockets on `/ws/`
- Allow request bodies of 160 MB and requests that take up to 5 minutes

Example for nginx, inside your HTTPS `server` block:

```nginx
client_max_body_size 160m;

location / {
    proxy_pass http://127.0.0.1:8080;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto https;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_read_timeout 300s;
}
```

Do not expose `PULSE_PORT` to the internet. If the proxy is on the same server, set `PULSE_PORT=127.0.0.1:8080`. Otherwise, allow only the proxy through the firewall.

## Daily job

Paid subscriptions expire only when this command runs. Add it to the server's cron, using your own path:

```cron
15 0 * * * cd /opt/pulse && docker compose exec -T backend python manage.py expire_subscriptions
```

Do not schedule `cleanup_pm_evidence`. It currently deletes comment attachments that are still in use.

## Backup

Back up the database **and** the uploaded files together. Stopping the application first keeps the two consistent.

```sh
mkdir -p backups
STAMP=$(date +%Y%m%d-%H%M%S)
docker compose stop web backend worker beat
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB"' > backups/db-$STAMP.dump
docker compose run --rm --no-deps -T backend tar -C /data/evidence -cf - . > backups/files-$STAMP.tar
docker compose up -d
```

Check that both files were created without errors, then copy them off the server. Keep a secure copy of `.env` too, and practise a restore before you need one.

## Restore

**This replaces all current data.** Take a backup of the current state first. Set `PULSE_VERSION` in `.env` to the version that was running when the backup was made.

```sh
STAMP=20260101-000000   # the backup to restore
docker compose stop web backend worker beat
docker compose exec -T db sh -c 'dropdb -U "$POSTGRES_USER" --force "$POSTGRES_DB" && createdb -U "$POSTGRES_USER" "$POSTGRES_DB"'
docker compose exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --exit-on-error' < backups/db-$STAMP.dump
docker compose run --rm --no-deps -T backend sh -c 'find /data/evidence -mindepth 1 -delete && tar -C /data/evidence -xf -' < backups/files-$STAMP.tar
docker compose up -d
```

## Update

1. **Take a backup.**
2. Change `PULSE_VERSION` in `.env`.
3. Run:

   ```sh
   docker compose pull
   docker compose up -d
   ```

Users see a short interruption while the backend applies database changes.

## Roll back

Going back to an older image does **not** undo database changes. Set `PULSE_VERSION` to the old version and restore the backup taken before the update.

## If something is wrong

```sh
docker compose ps
docker compose logs --tail 100 backend
```

| Problem | Likely cause |
|---|---|
| `backend` keeps restarting | A migration or the billing check failed, so Pulse refused to start. The reason is in the backend log. |
| Log says "Billing authorization is not ready" | A company or an `ADMIN` membership was created by hand in Django admin. Create companies through the website instead, and contact the Pulse developers to repair the record. |
| `password authentication failed` | `DB_PASSWORD` was changed after the first start. Use the original value. |
| "Bad Request (400)" | The domain is missing from `ALLOWED_HOSTS`. |
| "CSRF verification failed" | `FRONTEND_URL` does not match the address in the browser. |
| Users are logged out on refresh | The site is not opened through HTTPS. |
| Notifications arrive late | The proxy does not pass WebSockets on `/ws/`. |
| Emails are not sent | Check the `EMAIL_` settings and `docker compose logs worker`. |

After changing `.env`, run `docker compose up -d` again.

## Security notes

- Uploaded files are checked for type and size but are **not scanned for malware**.
- `docker compose down -v` permanently deletes the database and all uploaded files.
