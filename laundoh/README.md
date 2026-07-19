# laundoh

## Requirements

- Docker + Docker Compose

All development is done through Docker — Postgres and the app both run as containers, so no local Python environment is required.

## Build & run

```bash
docker compose up -d --build
```

This starts:
- `postgres` — Postgres 15, exposed on `localhost:5432` (user/password/db: `laundoh`)
- `app` — the FastAPI app, exposed on `localhost:8000`, running with `--reload`

On startup, the `app` container automatically runs `alembic upgrade head` before starting the server (see `entrypoint.sh`), so the database schema is always brought up to date.

Code under `app/` is bind-mounted into the container, so edits on your host are picked up live by `--reload` — no rebuild needed. Rebuild (`--build`) only when you change dependencies (`pyproject.toml`) or the Dockerfile.

To follow logs:
```bash
docker compose logs -f app
```

To stop:
```bash
docker compose down
```

## Database migrations

`alembic/` is also bind-mounted into the `app` container, so migration files generated inside the container appear directly on your host and can be committed to git.

**Create a migration** (after changing a model under `app/models/`):
```bash
docker compose exec app alembic revision --autogenerate -m "describe your change"
```
Review the generated file under `alembic/versions/` before applying — autogenerate can miss things like column renames.

**Apply migrations:**
```bash
docker compose exec app alembic upgrade head
```
(Restarting the `app` container also applies pending migrations automatically, via the entrypoint script.)

**Roll back the last migration:**
```bash
docker compose exec app alembic downgrade -1
```

Commit a model change and its corresponding migration file together in the same commit.
