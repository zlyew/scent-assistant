# scent-assistant fork — working notes

## What this is
Fork of mr-sparks/scent-assistant (Home Assistant BLE scent diffuser integration).
Remote: `zlyew` (https://github.com/zlyew/scent-assistant.git). Branch `scentmate-ascii`
and `main` point at the same tip. Upstream base: `82eee4c`.

## Read first
- `D:\Gitsource\HomeAssistantScratch\scent-diffusers-investigation.md` — protocol
  findings, device identities, dialect discoveries, probe-toolkit notes.

## Protocol testing
- Wire parsers: test ≥2 observed frame shapes per parse branch (variable-length fields
  bit us twice: a 3-digit-only percent slice passed every test while the live device
  sent 2 digits). Slice to the terminator, never fixed-width.
- Live evidence: capture and record raw frames (ascii/hex) in the investigation notes,
  not just conclusions, so parsers can be tested against observed reality.

## Repo mechanics
- Tests: `python -m unittest discover -s tests` (offline harness, stubbed HA modules in
  `tests/offline.py`). Always capture the exit code explicitly — piping into `tail`
  masks it, and that has let failing suites land twice.
- Releases: GitHub release + `scent_assistant.zip` asset whose contents are
  `custom_components/scent_assistant/` at the zip ROOT (match upstream's zip layout).
  The HA Marketplace installs by release asset
  (`releases/download/<tag>/scent_assistant.zip`); a branch install 404s without one.
  No CHANGELOG.md on purpose: release notes carry the narrative.
- Release zip convention: the integration's FILES go at the ZIP ROOT (the Marketplace
  extracts root contents into `custom_components/<domain>/`). Nesting a `<domain>/`
  folder at the root lands everything one level deep and HA fails with
  "no usable manifest.json ... /config/custom_components/<domain>/manifest.json".
- Release policy: one release once the code is live-verified; commits stay local until a
  milestone the owner names.

## Protocol one-liners (details in the investigation notes)
- Hone Aroma family: Purohouse "Scent Mate" app; plain ASCII `@BLE<code>*` frames,
  write on ff02 / notify on ff01, company id 1494, BLE name prefix `Diffuser-`.
  Battery is query-only (`@BLE05*`); schedules are read-only
  (`supports_schedule_write = False`); `periodic_refresh = True` (connect-read-release
  ticks so the phone app stays usable between them).
- Scent Marketing AK CY: the secondary login carries the CY tag; V2 vs V3 dialects;
  the schedule-enabled→power mirror is V2-only; schedule writes get read-back
  verification with a V2-dialect retry (`_ak_verify_pending`).
- Device identity: `PRODUCT_NAMES` maps BLE-name model codes to owner-known product
  names; schedule plumbing entities are CONFIG-category (hidden by default).
- Per-entry options: refresh interval, oil estimation, `hold_connection` (Yale-style
  keep-alive; the toggle applies live through an update listener).

## Hardware cautions
- Diffusers are single-connection: a held or stray BLE link (bleak probe, vendor phone
  app) blocks everything else. Device tests need owner approval plus a watch-list;
  units beep on every accepted command.

## Release gates
- Stages: plan → implement → fresh-context review → fix loop (stop at zero blockers or
  3 rounds) → verify → human OK → commit/push → tag + release asset. Full procedure:
  the `release-pipeline` skill.
- Hard gate: no push, no tag, no release without explicit owner OK after seeing the
  verify evidence. A worker's "review passed" is not approval.
- Verify for this repo: `python -m unittest discover -s tests` with the exit code
  captured explicitly, plus the live HA pass (deploy folder, restart, device
  watch-list) before tagging.
- Release asset: `scent_assistant.zip` = contents of `custom_components/scent_assistant/`
  at the zip root (the Marketplace installs by release asset; branch installs 404).