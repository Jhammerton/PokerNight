# Deployment rehearsal

The [Dockerfile](../Dockerfile) builds the client with Node 24 and packages the Python application as a wheel. The runtime serves the client and API from one origin. It runs under UID 10001 and accepts a read-only root filesystem. PostgreSQL holds persistent state. The build context excludes local databases, credentials, training runs and Git history.

| Runtime setting | Purpose |
| --- | --- |
| `POKERNIGHT_DATABASE_URL` | Required PostgreSQL connection string supplied at runtime. The role needs permission to run the numbered SQL migrations. |
| `PORT` | Listener port, default 10000 in the image. |
| `POKERNIGHT_SECURE_COOKIES` | The image sets this to 1 so device cookies require HTTPS even when a proxy terminates TLS. For a loopback HTTP rehearsal only, set it to 0. |
| `GET /healthz` | Returns 200 when the client entry point exists and PostgreSQL can read the migration table. Returns 503 on failure. |

## Disposable test

The [container job](../.github/workflows/engine.yml) builds from a clean checkout against PostgreSQL 17. It checks the frontend assets, cookie attributes, an adaptive hand, a saved review, analytics and readiness after a restart. The job builds and runs a local image on the GitHub runner. It has no publish step.

To reproduce the test with Docker on a POSIX shell, run from the repository root. The commands use a private Docker network, a generated disposable password and a loopback-only web port. The [test client](../scripts/check_container.py) creates test data and explicitly forwards its device cookie on loopback. Use a fresh test database.

```sh
set -eu
docker build -t pokernight:test .
docker network create pn-rehearsal
export POSTGRES_PASSWORD="$(openssl rand -hex 24)"
docker run -d --rm --name pn-db --network pn-rehearsal -e POSTGRES_PASSWORD postgres:17
until docker exec pn-db pg_isready -h 127.0.0.1 -U postgres; do sleep 1; done
export POKERNIGHT_DATABASE_URL="postgresql://postgres:$POSTGRES_PASSWORD@pn-db/postgres"
docker run -d --name pn-web --network pn-rehearsal --read-only -p 127.0.0.1:18144:10000 -e POKERNIGHT_DATABASE_URL pokernight:test
python3 scripts/check_container.py
docker restart pn-web
python3 scripts/check_container.py --ready
docker rm -f pn-web pn-db
docker network rm pn-rehearsal
unset POSTGRES_PASSWORD POKERNIGHT_DATABASE_URL
```

## Hosting configuration

The optional [Render Blueprint](../render.yaml) specifies a Docker web service on `main`, automatic deployments disabled, and a PostgreSQL 17 instance in the same region. Render supplies the internal connection string. An empty database IP allowlist blocks external database connections. [Blueprint reference](https://render.com/docs/blueprint-spec)

The selected free plans are for a short demo. The database expires after 30 days and the web service can sleep after 15 idle minutes. For durable history, choose persistent storage and verify backup restoration before accepting long-lived data. [Free service limits](https://render.com/docs/free)

An actual hosted test would still need to verify the assigned HTTPS domain, device cookies across reloads, phone camera capture and two-device joining over separate networks. Each origin has its own browser identity. The host's local browser cookie and local PostgreSQL history stay on the original installation.
