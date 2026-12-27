# How to deploy Fleetwatch (Docker Compose on a VM)

← [Documentation hub](../README.md) · [Project README](../../README.md)

Target (decision D10): one Linux VM running the same `docker-compose.yml`, behind a TLS reverse proxy. That is enough for an internal tool with a few reviewers. Scale-out notes are at the end.

```
Internet / intranet ──HTTPS──► reverse proxy (Caddy / nginx, :443)
                                   │ http://127.0.0.1:8080
                                   ▼
                     web (nginx) ──/api──► api (uvicorn) ──► db (PostgreSQL 16, volume pgdata)
```

## 1. Prepare the VM

- Ubuntu 22.04/24.04 LTS (or any distro with Docker Engine 24+ and Compose v2). 2 vCPU and 2 GB RAM is plenty.
- Install Docker: https://docs.docker.com/engine/install/
- Firewall: open **443** (and 80 for the ACME challenge) only. Do **not** expose 5432, 8000 or 8080.

## 2. Get the code and configure

```bash
sudo mkdir -p /opt/fleetwatch && sudo chown $USER /opt/fleetwatch
git clone https://github.com/candy572/pandu-public-repo.git /opt/fleetwatch-repo
ln -s /opt/fleetwatch-repo/Agent-Fleet /opt/fleetwatch && cd /opt/fleetwatch
git checkout v1.0.0                       # deploy a tag, not a moving branch
cp .env.example .env && chmod 600 .env
```

Edit `.env`:

```dotenv
POSTGRES_PASSWORD=<long random value: openssl rand -base64 32>
AS_OF_DATE=2026-12-15            # the review date
LOG_LEVEL=INFO
```

The repo ships `docker-compose.prod.yml`, a production override. It:
- stops publishing the API port, so the API is reachable only through the web container;
- binds the web app to `127.0.0.1`, so only the local reverse proxy can reach it;
- adds `restart: unless-stopped`;
- turns auto-import off.

## 3. Start

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build --wait
docker compose ps                         # all three healthy
curl -fs http://127.0.0.1:8080/api/health # {"status":"ok"}
```

Migrations run automatically when the API container starts (`docker-entrypoint.sh`, `alembic upgrade head`).

## 4. TLS reverse proxy

The simplest option is Caddy, which gets and renews certificates automatically:

```
# /etc/caddy/Caddyfile
fleetwatch.example.com {
    reverse_proxy 127.0.0.1:8080
    request_body { max_size 50MB }
    header Strict-Transport-Security "max-age=31536000; includeSubDomains"
    header Cross-Origin-Opener-Policy same-origin   # only honoured over HTTPS, so set here
}
```

With nginx, use `proxy_pass http://127.0.0.1:8080;`, `client_max_body_size 50m;`, the two `add_header` lines above, and certbot.

⚠ **There is no login in this build.** The spec has no auth story. Restrict access at the proxy: VPN or intranet only, SSO (oauth2-proxy), or at least basic auth. Do this before the app is reachable by anyone who isn't a reviewer.

## 5. Load the data

Open `https://fleetwatch.example.com/import` and upload the four CSVs. Or use the API:

```bash
curl -fs -X POST https://fleetwatch.example.com/api/imports \
  -F agents=@agents.csv -F employees=@employees.csv -F connectors=@connectors.csv -F exemptions=@exemptions.csv
```

## 6. Backups

All state is in PostgreSQL: the register, import runs and the decision history.

```bash
# nightly cron, keep 14 days
docker compose exec -T db pg_dump -U fleetwatch -Fc fleetwatch > /var/backups/fleetwatch/$(date +%F).dump
find /var/backups/fleetwatch -name '*.dump' -mtime +14 -delete
```

Restore:

```bash
docker compose exec -T db pg_restore -U fleetwatch -d fleetwatch --clean --if-exists < 2026-12-20.dump
```

Copy the backups off the VM too.

## 7. Upgrade

```bash
cd /opt/fleetwatch
docker compose exec -T db pg_dump -U fleetwatch -Fc fleetwatch > pre-upgrade.dump    # always
git fetch --tags && git checkout v1.1.0
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build --wait
```

Migrations are forward-only in production.

## 8. Roll back

```bash
git checkout v1.0.0
docker compose exec -T db pg_restore -U fleetwatch -d fleetwatch --clean --if-exists < pre-upgrade.dump
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build --wait
```

## 9. Production checklist

- [ ] `POSTGRES_PASSWORD` changed; `.env` is mode 600 and not in git
- [ ] Only 443/80 open; API and DB ports not published (`docker compose ps` shows no `0.0.0.0:8000`)
- [ ] Access restricted at the proxy (no built-in auth)
- [ ] `AUTO_IMPORT_DIR` empty
- [ ] Nightly `pg_dump` running and copied off-host; one restore tested
- [ ] Logs collected: `docker compose logs` or a log driver (see [operate](operate.md))
- [ ] CI green for the deployed tag

## Scaling beyond one VM (not needed now)

The API is stateless. Run several `api` replicas behind the web container or a load balancer. The import is serialised by a PostgreSQL advisory lock, so concurrent uploads cannot corrupt the register. Then move PostgreSQL to a managed service and point `DATABASE_URL` at it.
