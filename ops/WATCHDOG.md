# Independent Paris edition watchdog

## Scope and status

A standard-library Python oneshot on the existing Contabo VPS independently checks Pages. GitHub still performs all aggregation/selection and protected deployment; no new subscriptions, containers, packages, listening ports or persistent application processes. LifePlan, Caddy, SSH/firewall settings and VPS timezone are not changed.

The `homepage-watchdog.timer` is enabled and persistent. The owner provisioned the dedicated credential on January 2; permissions 0600 and successful systemd credential loading were verified. The helper tested authenticated read access; an actual dispatch with the new token was not triggered solely for testing. Actions write must be granted in GitHub token settings. The desktop credential was deliberately not copied. Use the secure instructions below for renewal/replacement.

## Schedule and restart behaviour

- 06:30, 06:45, then every 15 minutes from 07:00 through 09:00 inclusive; final check at 12:00, all explicitly `Europe/Paris`.
- `Persistent=true` catches missed calendar events after downtime; `OnBootSec=2min` independently checks after boot. This may perform a catch-up outside the regular window after a reboot, but never before 06:00.
- OS timezone database handles CET/CEST; no host timezone modification. Clock synchronization was verified active. Timer accuracy is 15 seconds plus up to five seconds jitter, not an exact publication guarantee.
- Confirmation is persisted per Paris day, so all later same-day starts exit without network requests, including after service/host restart. The next day is checked normally.
- No VPS reboot is needed or performed to test this. Enablement symlink, persistent calendar definitions and timer restart verify startup configuration; an actual host reboot remains untested to avoid disturbing existing applications.

## Decision and load bounds

The indicator is the public `aggregator/data/latest-edition.json`: today's edition ID, generated status, valid generation timestamp, consistent nonempty Culture/Literature/Politics groups, unique flattened selected IDs. Missing/partial sections are not silently accepted as published. Short sections can be genuine literary scarcity and do not cause repeated dispatches.

1. If already confirmed today, no HTTP.
2. Otherwise GET the public indicator, bypassing caches using headers and a query parameter. A public network/JSON failure fails safely and retries at the next timer, not a blind dispatch.
3. If stale, GET workflow runs; queued/running/waiting/pending/requested all suppress dispatch.
4. Observe a 30-minute persisted dispatch cooldown, then recheck public data and workflow activity to close ordinary races. Existing workflow-wide `publication-production` concurrency serializes any residual race with GitHub's scheduler.
5. Dispatch with `due_only=true, watchdog=true`; do not treat HTTP acceptance or a successful workflow exit as publication. A later check must see the actual live date.
6. At most four morning dispatch attempts plus one reserved noon/post-noon catch-up per Paris day. Failed or ambiguous POST acceptance is recorded before sending. POSTs are not blindly retried; GETs retry three times with exponential jitter and bounded Retry-After (maximum 30 seconds; longer delays defer to next timer). Per-request timeout 15 seconds; systemd runtime bound 180 seconds.

Healthy day: one public GET, no GitHub API calls, all later starts zero requests. An idle stale check before dispatch uses two public and two GitHub GETs, then one POST. No publishers are ever contacted by the VPS. Local file flock plus systemd oneshot serialization prevents overlapping checks. Token headers are never sent on public requests or redirected to other hosts. Request bodies/credentials are never journaled.

## Secure credential provisioning — owner action required

Create a **fine-grained personal access token** in GitHub Settings → Developer settings → Personal access tokens → Fine-grained tokens:

- Resource owner: `abaste89`.
- Repository access: **only `homepage`**.
- Repository permissions: **Actions: read and write**; Metadata read is automatic.
- Do not grant Contents write, Administration or account-wide scopes. Choose an expiration and renew before expiry. The token can dispatch workflows in this one repository, not just this individual workflow; GitHub does not provide narrower workflow-only PAT scoping.

Open your already trusted SSH connection and run:

```sh
python3 /opt/homepage-watchdog/provision-token.py
systemctl start homepage-watchdog.service
journalctl -u homepage-watchdog.service -n 10 --no-pager
```

The helper prompts without echo, performs a read-only authentication test, and atomically writes `/etc/homepage-watchdog/credentials/github-token` root-only (0600 in a 0700 directory). It never dispatches just to test access. Paste the token only into this SSH prompt—not chat, a Git commit, an environment variable or a shell command argument. The helper confirms read access; verify Actions write was granted in GitHub settings. systemd loads a protected credential directory for the DynamicUser oneshot. Empty directory installation is intentional until provisioning; a new service start picks up a rotated token without daemon reload. No token is in the repository or deployment archive.

## Install and verification

Stage [`homepage_watchdog.py`](homepage_watchdog.py), the two [unit files](systemd/), and [installer](systemd/install-watchdog.sh) together in a fresh root-only VPS directory; compare SHA-256 hashes after transfer. Run `sh install-watchdog.sh`. The installer rejects pre-existing watchdog paths instead of overwriting them, validates units, and enables only the new timer. Separately install [the prompt helper](systemd/provision-token.py) as `/opt/homepage-watchdog/provision-token.py` mode 0755.

```sh
systemctl is-enabled homepage-watchdog.timer
systemctl list-timers homepage-watchdog.timer --no-pager
systemctl show homepage-watchdog.timer -p Persistent -p TimersCalendar -p TimersMonotonic
journalctl -u homepage-watchdog.service --since today --no-pager
systemctl is-active lifeplan caddy
```

Tests (no production dispatch): `python -m unittest discover -s ops -p 'test_*.py' -v`, plus existing aggregator/Node tests. Linux has system tzdata. On Windows without tzdata, point `PYTHONTZPATH` at a temporary copy of the VPS `Europe/Paris` zone file; this does not change host settings. Dry-run: `homepage_watchdog.py --dry-run --state <new-test-state>` performs reads only and does not change state or dispatch.

## GitHub idempotence and release override

The existing schedule is retained unchanged. Before setup/tests/polling/build, `ops.publication_gate` checks live edition metadata under existing workflow concurrency. If today's edition is live, aggregation, data persistence, artifact upload and deployment all skip. If the public check is unavailable/stale but today's validated durable snapshot exists, scheduled/due-only `refresh` reuses it **without publisher polling or writes** and republishes that exact edition. This repairs failed deployment without regenerating picks. Tests verify file bytes remain identical.

Watchdog dispatches respect the existing `PUBLICATION_SCHEDULE_ENABLED` kill switch. To publish deliberate frontend/code/profile changes after today's edition is already live, manually select **force_publish=true**. That is an explicit release override, never sent by the watchdog. Normal daily catches do not override the edition. Source polling intervals and editorial selection logic are unchanged.

## Rollback

Stop only the watchdog:

```sh
systemctl disable --now homepage-watchdog.timer
systemctl stop homepage-watchdog.service
```

GitHub's original schedule remains. Keep files/state for diagnosis; no host/app/proxy settings require restoration. Revoke the fine-grained token in GitHub if retiring the watchdog. For all automatic publishing, setting `PUBLICATION_SCHEDULE_ENABLED=false` also causes watchdog requests to skip preparation; stop the VPS timer too to avoid futile API requests.

Code rollback uses forward commits, never force-push. Reverting the watchdog workflow/gate integration restores the prior pipeline; keep v4 edition validation support when durable data contains v4. Do not remove/rewrite durable snapshots. See [production operations](PUBLICATION-UPDATES.md) for deployment/data rollback.
