# Operations

This repo owns deterministic operational helpers only. They do not train models,
change scoring, alter physics, update validation metrics, or modify data contents.

## Doctor

Run the local health check:

```sh
make doctor
```

`make doctor` reads `ops/doctor_config.json`, prints `PASS` or `FAIL` per item,
and exits nonzero if any required check fails. Machine-specific values can be
overridden with documented environment variables such as `DOCTOR_CONFIG`,
`DOCTOR_GATEWAY_HOST`, `DOCTOR_GATEWAY_PORT`, `DOCTOR_HEARTBEAT_DIR`, and
`DOCTOR_CANARY_PATH`.

The data check is structure-only. It parses the camp2018 event-pack manifest
(`data/events/camp2018/MANIFEST.sha256`, falling back to the legacy
`data/MANIFEST.sha256` on an unmigrated tree) and checks the manifest shape and
required paths. It does not hash full data or run data audits.

## Heartbeats

Repo-owned long-running jobs can write `/tmp/heartbeat-<job>.txt` with:

```sh
python scripts/heartbeat.py backup-data running
scripts/with_heartbeat.sh backup-data -- scripts/backup_data.sh
```

The file contains epoch seconds plus a plain status line. Doctor flags heartbeat
files older than 20 minutes as stalled. This repo does not own the OpenClaw agent
dispatcher itself; wrap any external dispatcher command with
`scripts/with_heartbeat.sh <job> -- <command...>` at the dispatcher integration
point.

## Canary

Run the deterministic canary manually:

```sh
python scripts/canary_probe.py
```

It checks GitHub auth, Notion API auth, and Discord webhook reachability, then
writes `/tmp/canary-status.json` for doctor. It does not print raw secrets.
Configure credentials through `gh auth`, `NOTION_TOKEN` or `NOTION_CONFIG`, and
`DISCORD_WEBHOOK_URL` or `AGENT_RUNS_WEBHOOK_URL`. Set `CANARY_DISCORD_SEND=1`
only when a real webhook post is desired. For deterministic local tests, use
`python scripts/canary_probe.py --mock-pass --output /tmp/canary-status.json`.

## Backup

Run a local snapshot backup:

```sh
scripts/backup_data.sh
```

The default destination is `~/backups/agent-fire-physicist/`. Override with
`BACKUP_DEST=/path/to/backups`. The script copies `data/`, receipts,
`REPRODUCTION.md`, and the camp2018 event-pack manifest
(`data/events/camp2018/MANIFEST.sha256`, with the legacy `data/MANIFEST.sha256`
as a fallback), verifies copied files against the manifest, and prunes to the
last 3 snapshots.

Cloud backup destinations can be configured later by setting `BACKUP_DEST` to a
mounted or synced path chosen by the founder. This repo does not buy, provision,
or configure cloud services.

## Daily Fail-Only Report

Print the canary and daily doctor cron lines without installing them:

```sh
scripts/install_ops_crons.sh --print
```

Install explicitly:

```sh
scripts/install_ops_crons.sh --install
```

`scripts/daily_doctor.sh` posts to the agent-runs webhook only when doctor fails.
Set `AGENT_RUNS_WEBHOOK_URL`, or set `AGENT_RUNS_CHANNEL_ID` when using the
OpenClaw CLI fallback. Tests and normal script inspection do not mutate real
crontabs.
