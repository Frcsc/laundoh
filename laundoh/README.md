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

## Alembic & DB management

Recommendations for handling migrations safely:

- **Never delete a migration file that's already been applied** — even an empty one. Alembic tracks the current schema state in the database's `alembic_version` table by revision ID only; deleting the file it points to breaks that link, and every subsequent `alembic upgrade head` (which runs automatically on every `app` container start, via `entrypoint.sh`) fails with `Can't locate revision identified by '<rev>'`.
  - If a migration hasn't been applied yet and you don't want it: just delete the file.
  - If it's already been applied: run `docker compose exec app alembic downgrade -1` first to unstamp it cleanly, *then* delete the file.

- **Autogenerate skips no-op migrations.** `alembic/env.py` hooks `process_revision_directives` so that `alembic revision --autogenerate` prints `No changes in schema detected, skipping migration file generation.` and writes nothing when there's no actual schema diff — matching Django's `makemigrations` "No changes detected" behavior, rather than Alembic's default of generating an empty file.

- **Always review autogenerate output before applying.** It can miss things like column renames (seen as a drop + add instead) and won't always name constraints (see below) — check the diff in `alembic/versions/<rev>_*.py` before running `upgrade head`.

- **Name constraints explicitly in generated migrations.** `Base` (`app/models/base.py`) has no `naming_convention` configured, so autogenerate often emits unnamed constraints (e.g. `op.create_unique_constraint(None, ...)`). That's fine for `upgrade()`, but `downgrade()`'s matching `op.drop_constraint(None, ...)` needs a real name to find what to drop. Give it one explicitly in both directions, e.g. `op.create_unique_constraint('uq_user_profile_user_id', ...)` / `op.drop_constraint('uq_user_profile_user_id', ..., type_='unique')`.

- **Recovering from a DB/migration-file mismatch** (`Can't locate revision identified by '<rev>'`): the `app` container will crash-loop since `entrypoint.sh` runs `alembic upgrade head` before starting the server, so `docker compose exec` won't work against a dead container. Bypass the entrypoint and re-stamp the DB to the actual current head on disk:

  ```bash
  docker compose run --rm --entrypoint alembic app stamp --purge <correct-head-revision>
  ```

  `--purge` clears the version table first instead of trying to compute a path from the unknown revision. This only corrects Alembic's bookkeeping — it doesn't touch schema or data.
