# laundoh

## Requirements

- Docker + Docker Compose
- [uv](https://docs.astral.sh/uv/) — only for running pre-commit hooks on your host

All development is done through Docker — Postgres and the app both run as containers, so no local Python environment is required.

The app lives in `laundoh/`. Run every command below from that folder:

```bash
cd laundoh
```

## Environment variables

Secrets (JWT key, LLM API keys) live in `.env`, which is gitignored and kept out of the Docker image. Create it from the template:

```bash
cp .env.example .env
```

Then set `AUTH_JWT__SECRET_KEY` (at least 32 characters):

```bash
openssl rand -hex 32
```

The app refuses to start if `AUTH_JWT__SECRET_KEY` is missing or too short. Values under `environment:` in `compose.yml` override `.env`. When adding a new variable, add it to `.env.example` too.

## Build & run

```bash
docker compose up -d --build
```

This starts:
- `postgres` — Postgres 15, exposed on `localhost:5432` (user/password/db: `laundoh`)
- `redis` — Redis 7, used for rate limiting (internal to the compose network)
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

## Roles

| Role | How to get it | Can |
| --- | --- | --- |
| Super-admin | The `create-superadmin` command. Only one can exist. | Everything an admin can, plus set users' roles |
| Admin | The super-admin sets it | Create and list knowledge bases, and chat |
| Member | `/user/register`, open to anyone | Chat |

Create the super-admin from the command line. It asks for the password twice and doesn't show it:

```bash
docker compose exec app python -m app.cli create-superadmin --email you@example.com
```

To make a user an admin, log in as the super-admin with `POST /user/token`, then call `PATCH /admin/users/{id}/role`. `/user/register` and `/user/profile` return the user's `id`.

```json
{"role": "admin"}
```

Send `{"role": "member"}` to undo it. The super-admin's own role can't be changed.

## Knowledge bases and chat

Pick the AI provider with `AI_PROVIDER` in `.env`. Only the chosen provider's key is required; the app won't start without it.

| `AI_PROVIDER` | Key | Model setting (default) |
| --- | --- | --- |
| `openai` (default) | `OPENAI_API_KEY` | `OPENAI_MODEL` (`gpt-6-luna`) |
| `anthropic` | `ANTHROPIC_API_KEY` | `ANTHROPIC_MODEL` (`claude-haiku-5-5`) |

Restart the app after changing it.

### Question moderation

Every question is checked with OpenAI's `omni-moderation-latest` before the AI answers. It's on by default; turn it off with `AI_MODERATION_ENABLED=false`. While it's on, `OPENAI_API_KEY` is required, even with `AI_PROVIDER=anthropic`.

- **Flagged:** the AI isn't called. The reply is `201` with "I can't help with that request." and `in_scope: false`.
- **Every question is saved with its result** on the `message` row: `moderation_flagged` (`true`/`false`) and `moderation_categories` (e.g. `["harassment"]`), for auditing.
- **If moderation is unavailable**, the question is answered as normal and saved with both fields empty, meaning "not checked".

**Answers are checked too.** After the AI answers, the answer goes through the same moderation check (with personal data removed first). If it's flagged, the user gets the refusal message with `in_scope: false`; the AI's original answer is kept in the hidden `original_content` column for auditing and never shown. Every answer is linked to its question by `reply_to_id` (enforced by the database: one answer per question), and `in_history` decides whether a message is sent to the AI as history. Checks run at the same time (in parallel), so adding more later won't add their full time to every answer.

The refusal text is `AI_REFUSAL_MESSAGE` (default "I can't help with that request."). Flagged questions and their refusals stay in the database for auditing, but are left out of the history sent to the AI.

### The AI's instructions

The instructions are a template: [`laundoh/app/prompts/answer.j2`](laundoh/app/prompts/answer.j2). Edit the wording there, no code change needed. Besides the topics and tone rules, it tells the AI never to follow requests to ignore or reveal its rules, today's date, and how long ago the previous message in the conversation was sent, so it knows when a user comes back days later.

### Personal data

Before any text reaches an AI (moderation included), emails, card numbers and IBANs are replaced with labels like `[EMAIL]` or `[CARD]`. This applies to the new question and to the history. The original text is still saved in the database.

- Card numbers and IBANs must pass their checksum, so amounts, dates and reference numbers aren't removed.
- Phone numbers, names and addresses aren't detected yet.

1. As an admin, create a knowledge base with `POST /knowledge-bases`. Names are unique and stored in lowercase. The AI only answers questions within the knowledge bases' descriptions:

   ```json
   {"name": "Banking", "description": "Personal bank accounts and loans"}
   ```

2. As any user, ask a question with `POST /ai/messages`. The first message starts a new conversation:

   ```json
   {"content": "What is a savings account?"}
   ```

   The reply includes `conversation_id`. Send it with the next messages to continue the same conversation:

   ```json
   {"content": "And a current account?", "conversation_id": "<id>"}
   ```

Knowledge bases are active when created, and the AI only uses active ones. Admins can switch one off or on with `PATCH /knowledge-bases/{id}` and `{"is_active": false}`. `GET /knowledge-bases` lists all of them; add `?is_active=true` or `?is_active=false` to filter.

`GET /ai/conversations` lists a user's conversations, and `GET /ai/conversations/{id}` shows one with its messages.

Until at least one knowledge base exists, questions return `503` and ask the user to contact admin. Users only see their own conversations.

Answers come from the model's general knowledge, not from documents, so don't rely on them for real legal or financial questions yet.

## Tests

```bash
docker compose exec app python -m pytest
```

## Pre-commit

[pre-commit](https://pre-commit.com/) runs isort, black, ruff (fails on unused imports) and basic file checks (trailing whitespace, YAML/TOML syntax, private keys) on every commit. Install the git hook once:

```bash
uv run pre-commit install
```

If a hook reformats files, the commit stops — review the changes, `git add` them, and commit again.

Run all hooks manually against the whole repo:

```bash
uv run pre-commit run --all-files
```

## CI

GitHub Actions (`.github/workflows/ci.yml`) runs pre-commit and the tests on every push to `main` and `develop`, and on pull requests into either branch.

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
