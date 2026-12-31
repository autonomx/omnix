# Running Omnix on a rented server (cloud profile)

One server, many accounts, each with its own OpenRouter key. The server runs no model and no GPU: chat, speech and
transcription go to OpenRouter with the key of the account they are for. Why it is built this way, and what each
account keeps to itself: [the cloud hosting plan](../roadmap/CLOUD_HOSTING_PLAN_2026-12-17.md).

## What runs

`docker-compose.yml` with `docker-compose.cloud.yml` on top: PostgreSQL, a migration step, the gateway worker, one API
process, the job worker and the web front end. Not the `gpu` profile (TTS, STT and image services): the cloud profile
refuses those engines.

A small CPU server is enough to start: 2 to 4 vCPU, 4 to 8 GB of RAM (Hetzner or similar). Put Cloudflare in front for
DNS and TLS. The web container listens on `127.0.0.1:8080` only; publish it through a Cloudflare Tunnel or a reverse
proxy on the same host (`deploy/nginx/omnix.conf`). Cloudflare Access can stand in front while the users are people
you know.

## Set up

1. Copy `.env.example` to `.env` and set what `docker-compose.yml` asks for (`OMNIX_POSTGRES_PASSWORD`,
   `OMNIX_APP_DB_PASSWORD`, `OMNIX_SERVICE_TOKEN`, `OMNIX_RUN_TOKEN_KEY`), then:
   - `OMNIX_SECRET_KEY`: base64 of 32 random bytes
     (`python -c "import base64,os; print(base64.b64encode(os.urandom(32)).decode())"`). It seals every account's
     OpenRouter key. **Keep a copy off the server**, apart from the backups: without it no stored key opens, and with it
     and a backup anyone can open them. To rotate it, put the old value in `OMNIX_SECRET_KEYS_PREVIOUS` (comma
     separated) and the new one in `OMNIX_SECRET_KEY`, restart, run `reseal-keys` (below), and once it reports
     `"unreadable": 0` remove the old value.
   - `OMNIX_ALLOWED_HOSTS` and `OMNIX_ALLOWED_ORIGINS`: the server's name and address
     (`omnix.example.com`, `https://omnix.example.com`).
2. Copy the shared voices, and only those, into the server's `resources/voice_clones`:

       python scripts/cloud_shared_voices.py --source resources/voice_clones --target <empty folder>

   It stages the voices `casting.json` marks castable and designed, and a `casting.json` listing just them. Never copy
   the whole library: it holds the owner's own clones and clones of real people (CH-11). The server would not offer
   them, but they must not be on it.
3. Start it:

       docker compose -f docker-compose.yml -f docker-compose.cloud.yml up -d --build

   It refuses to start, and says why, when the profile is contradicted: sign-in off or OIDC (each account needs its
   own workspace), a closed feature switched on, no `OMNIX_SECRET_KEY`, or a database role that bypasses row-level
   security (it must be `omnix_app`, which `deploy/postgres/initdb` creates).

   The job worker runs the `cpu`, `llm`, `tts`, `stt` and `research` pools (`OMNIX_JOB_WORKER_POOLS`): on this server
   each is OpenRouter calls, not a GPU. Jobs that need a local model (Voice Studio's audio tools, images) are refused
   when submitted.

## Accounts

Sign-up is by invite only and there are no guests. The operator's commands run inside the API container:

    docker compose -f docker-compose.yml -f docker-compose.cloud.yml exec api \
        python -m app.composition.operator_cli <command>

| Command | What it does |
|---|---|
| `invite --note "Sam" --site https://omnix.example.com` | Prints a sign-up link, good for a week and for one account. The first account, yours, joins this way too. Signed-in owners can also invite from their account page. |
| `grant-operator EMAIL`, `revoke-operator EMAIL` | The operator role holds the server's own settings (providers, features). Nobody has it until granted; grant it to your own account only. |
| `reset-password EMAIL --site …` | Prints a one-time link (a day) that sets a new password and signs the account out everywhere. The server sends no email: pass the link on yourself. |
| `reseal-keys` | Seals every stored key with the current `OMNIX_SECRET_KEY`, after a rotation. |
| `delete-account EMAIL --confirm EMAIL` | Run it in the `migrate` container (below). Deletes the account: every row of its workspace in every app, its files and voices, its sealed key, then the user. It cannot be undone. A workspace the account shares with someone else keeps its rows; the account only leaves it. |

`delete-account` also removes the account's audit events, which the server's own database role may not do, so it runs
with the migration role:

    docker compose -f docker-compose.yml -f docker-compose.cloud.yml run --rm migrate \
        python -m app.composition.operator_cli delete-account EMAIL --confirm EMAIL

Run in the API container it changes nothing and answers `migration_role_required`.

Each account adds its own OpenRouter key under Settings, and checks it there. Without a key an account cannot call
any model; the server has no key to lend (CH-1). The free chat model needs data collection allowed, which each account
decides for itself (CH-3).

The RPG is off on the cloud (`rpg` in `OMNIX_FEATURES_DISABLED`): on the free chat model it read 46 of 100 typed actions
right against Haiku's 82 in 100, so it waits for a chat model that passes its gates (plan CH-4). To try another model,
run the intent eval with `OMNIX_RPG_GATE_PROVIDER=openrouter --provider route --model <model>` on a disposable
database; once one passes, take `rpg` out of the list and tell accounts which model to choose.

## Backups

[Backup, restore and disaster recovery](BACKUP_RESTORE.md) sets the hosted targets (an hour of data at most). The
gateway image carries no PostgreSQL tools, so on the server a backup is the database from its own container and the
resources volume (blobs, uploaded voices) beside it, on a schedule (cron or a systemd timer):

    docker compose exec -T postgres pg_dump -U omnix --format=custom omnix > omnix-<time>.dump
    docker run --rm -v <project>_omnix-resources:/r:ro -v "$PWD":/out alpine \
        tar czf /out/resources-<time>.tgz -C /r data

(`docker volume ls` names the volume; the user and database are `OMNIX_POSTGRES_USER` and `OMNIX_POSTGRES_DB`.)
Where Python and `pg_dump` are installed and the database is reachable, `scripts/backup_omnix.py` does both and
writes a manifest. Copy each backup off the server, encrypted: it holds every account's data. The accounts' keys in it are sealed with
`OMNIX_SECRET_KEY`, which is why that key is kept somewhere else. Rehearse a restore before opening the server, and once a quarter after that: `pg_restore` the dump into a
disposable database on another machine, run `python -m app.persistence verify` against it, and sign in to a copy of
the server running on it (`scripts/restore_rehearsal.py` does the database part from a `backup_omnix.py` backup).

A deleted account stays in backups taken before its deletion until they age out. Keep backups no longer than you
need them.

## Before opening it to anyone

The plan's gates that need the real server (section 6): the two-account test against it, a restore from a real
backup, and the latency of a live call there. Until they pass, keep the server behind Cloudflare Access.
