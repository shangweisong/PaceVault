# PaceVault 0.3 user guide

**Mac · uv · Garmin Connect · Codex CLI**

Use this guide from top to bottom for the first run. Each Sunday, return to [the weekly checklist](#8-weekly-checklist). All dates are Singapore dates. The commands use the macOS Terminal. Text in block quotes is a prompt to type inside Codex.

## 1. Install and check the project

1. Extract the ZIP. Keep it in a private folder outside iCloud Drive, Dropbox and shared repositories. Avoid merging it into an older checkout.
2. Open Terminal. Type `cd ` with a trailing space, drag the extracted PaceVault folder onto Terminal, and press Return. Run `ls`. You should see `pv`, `sync.py`, `coach`, `pyproject.toml` and `uv.lock`.
3. Run the commands below. Omit installation commands for tools you already have. Homebrew is required only for the first two lines. See the official [uv installation guide](https://docs.astral.sh/uv/getting-started/installation/) and [Codex CLI guide](https://developers.openai.com/codex/cli/) for alternatives.

```bash
brew install uv
brew install --cask codex
uv --version
codex --version
uv sync --locked --python 3.12 --no-build
./pv --help
```

The install may fetch Python and the pinned Garmin FIT SDK wheel. `./pv` runs the virtual environment's Python in isolated mode, with private file permissions. No shell activation is needed. Never run PaceVault with sudo.

**Upgrading from 0.2** · Close the old version and back up the private directory to encrypted storage. Use the new folder for all commands. Both versions point to the same training database. No migration or repeat backfill is required. The first `prepare` creates the second database.

## 2. Try a complete local demo

```bash
uv run --locked --offline --no-sync python -m unittest discover -v
./pv demo
```

Expect `Ran 17 tests` and `OK`. Demo prints paths in a temporary folder. Open the printed demo.html path with Finder or the Terminal command `open "/path/to/demo.html"`. Open the Run row to see the lap table. The synthetic workout has 12 laps, six efforts of 93 to 98 seconds and six 60-second rests.

To test a query without touching your real database, replace the example path below with the demo-coach/query.py path from the output.

```bash
.venv/bin/python -I "/path/to/demo-coach/query.py" intervals --last 1
```

Expected mean is 95.5 seconds. Last minus first is +5 seconds. No real data enters demo. The real `./pv query` commands require a real snapshot created in step 4.

## 3. Bring in training data

### Option A · One workout, no credentials

In [Garmin Connect Web](https://connect.garmin.com/), open a structured workout, choose the gear menu and **Export Original**. Import the ZIP or its one FIT file. Replace the path with the real file. You can drag the file into Terminal after typing `./pv import-fit `.

```bash
./pv import-fit "$HOME/Downloads/activity.zip"
./pv list
```

The first command prints a local session ID. Check the date, distance in metres and timer seconds against Garmin. For a historical August workout, use its date with `prepare --end` and `report --end`. Keep original exports private because they may contain home coordinates.

### Option B · Garmin Personal API

Use Garmin's [Personal API key page instructions](https://developer.garmin.com/gc-developer-program/personal/personal-api/). Use a short-lived personal key. Keep the key out of chat, code, environment variables and shell history. Run sync in your own Terminal outside Codex. Enter the key only at the hidden prompt. If input echoes, cancel.

```bash
./pv sync --incremental
./pv list
```

The first scan starts 28 days before today. Later scans start 14 days before the last completed checkpoint. It scans seven-day windows and fetches changed or new activity archives. Use the following command once for the August IPPT and later training, subject to Garmin availability.

```bash
./pv sync --from 2026-08-01
```

Repeat the same backfill command after interruption. The newest checkpoint does not prove there are no earlier gaps. Only completed windows advance the checkpoint. Duplicate activity summaries are skipped. Remote deletion does not delete local sessions. An unchanged summary can hide edited details. Some activity formats can stop a scan. Import individual workouts if necessary.

**Optional Keychain** · In macOS Keychain Access, create a generic password with item name PaceVault and account garmin. Use a restricted access policy. Then run `./pv sync --incremental --keychain`. This uses the macOS security utility. No password or key is saved in SQLite. Revoke exposed keys at Garmin. Never give the agent access to Keychain on purpose.

## 4. Record feedback and publish the coaching snapshot

```bash
./pv list
./pv feedback 1
./pv prepare
./pv query overview
```

Replace 1 with the **private session ID** from list, which shows the newest 50 records. Enter effort 1–10, knee discomfort 0–10 and an optional note. A second entry replaces all three. The scores are shared with the coaching snapshot. Private notes are excluded. If climbing or work affected a run, mention that separately in the coaching prompt if you want it considered.

Prepare rebuilds the snapshot locally and prints its date, session count, revision and target Monday. It replaces the snapshot and refreshes the bundled instructions and query files. It never contacts Garmin or Codex. Run it again after each sync, import, feedback change or manual plan import. Interactive acceptance refreshes it automatically.

**Date example** · To review the week ending Sunday 3 January 2027 on Monday 4 January, use the following.

```bash
./pv prepare --end 2027-01-03
./pv query overview
```

The proposed target is Monday 4 January, unless the current accepted plan already points to a later week. Historical views still include the latest accepted plan. Use them for analysis only. Re-run `./pv prepare` for today before planning. Seven-day windows end on the chosen date. A Monday report without --end starts planning for the following Monday.

### Choose the assessment period

For an initial assessment or an extended monthly review, publish the baseline. This historical example covers August 1, 2026 through January 3, 2027.

```bash
./pv prepare --baseline --end 2027-01-03
./pv query baseline
./pv query baseline --month 2026-12
```

The baseline includes five complete calendar months and the current month through `as_of`. Monthly and Monday–Sunday weekly totals count recorded runs, metres and timer seconds. Weeks are clipped to the requested range, including when filtering by month. Compare partial periods with care. Each run includes a summary and any candidate 400 m results. Only runs in the latest 28 days have snapshot numbers for detailed lap queries. Empty periods can indicate missing imports.

For planning, both `coach` and `draft` check that `as_of` equals today's date in Singapore. Earlier and future dates are available for analysis only. A current date cannot establish that imports are complete. Check recent sessions and the API checkpoint in overview.

Run `./pv prepare --baseline` without an end date, inspect `./pv query all`, then use `./pv coach "Assess my initial fitness using the baseline."` For a monthly review ask Codex to compare the latest complete month with earlier training. Use recent effort, knee scores and completed volume to judge current tolerance. Plain `./pv prepare` replaces the extended snapshot with the compact weekly version. Neither mode changes private training records.

## 5. Query the coaching database

From the project folder use the left column. In the Codex working folder the agent uses the equivalent right column. No SQL or database client is required.

| Your Terminal | Command the agent runs | Result |
|---|---|---|
| `./pv query baseline` | `python3 -I query.py baseline` | Six calendar months of running |
| `./pv query baseline --month YYYY-MM` | `python3 -I query.py baseline --month YYYY-MM` | One month within the baseline |
| `./pv query overview` | `python3 -I query.py overview` | Goal, dates, revision, latest plan, 12 weekly totals |
| `./pv query sessions` | `python3 -I query.py sessions` | Last seven days |
| `./pv query sessions --days 28` | `python3 -I query.py sessions --days 28` | Up to 28 days, newest first |
| `./pv query intervals --last 5` | `python3 -I query.py intervals --last 5` | Up to five candidate 400 m sessions in the snapshot |
| `./pv query laps 1` | `python3 -I query.py laps 1` | One session including available lap records |
| `./pv query all` | `python3 -I query.py all` | Full snapshot preview for your own inspection |
| `./pv query --help` | `python3 -I query.py --help` | Options and limits |

**Two number systems** · Use the number from `./pv list` for feedback. Use the `number` field from the latest sessions or intervals query for laps. Snapshot numbers are temporary and may change after prepare. Never assume they match private IDs.

**Reading the numbers** · Distance is metres, timing is seconds and heart rate is bpm. Effort and knee are self-reported. Null means unavailable. Zero sessions may mean missing sync. The interval filter needs two or more active, interval or unknown laps of 390–410 m. It cannot reliably separate every workout. A positive last_minus_first_s means the final rep took longer. Review rests and warm-ups before making comparisons. Summaries use all laps. Compact snapshots display the first 40 laps per run. Baseline snapshots include all filtered laps for runs in the latest 28 days. Raw cadence is not automatically converted to steps per minute. HR drop requires a labelled rest or recovery of at least 60 seconds and heart rate at both boundaries.

## 6. Ask Codex

### Sign in once

```bash
codex login
codex login status
python3 --version
```

Choose **Sign in with ChatGPT** using your Plus account. If status shows API-key authentication, stop and check the account before proceeding. Codex usage limits apply. The local agent needs python3 on PATH for its standard-library queries. Review enabled MCP servers and any global instructions before starting. The coaching workflow needs no external connectors.

### Start a discussion

Review the privacy limits in section 9. From the project folder, run the following.

```bash
./pv query all
./pv coach
```

The launcher changes into the snapshot directory and starts a read-only Codex session with approval escalation disabled. It asks Codex to review the overview and seven days first. If you see a trust prompt, inspect the generated folder before deciding. Do not grant full disk access. Type a request into the Codex session.

> Compare my last three comparable 400 m sessions with 60-second rests. Use intervals and inspect their laps. Show each rep, the mean and slowdown. If fewer than three comparable workouts are available, tell me which are missing.

> Compare my planned and completed sessions. I climbed hard yesterday. Explain what you would keep or change this week. Do not change any files.

To launch with your own question in one step, run this in Terminal instead.

```bash
./pv coach "Run python3 -I query.py sessions --days 14 and compare my last two weeks. Flag missing feedback."
```

### Finish the plan in the same conversation

Use `./pv coach` for this workflow. The launcher registers a local tool called `stage_plan` for that session. A direct Codex launch lacks this tool. Continue from the initial assessment or a routine review, for example with this request.

> Show next week as a dated table. Keep Friday free and include Wednesday and Saturday climbing. Explain the running volume and recovery.

Discuss changes. When satisfied, say **Save this agreed plan**. Wait for confirmation that the plan was staged. If you make further changes, ask to stage the revised plan before exiting. The tool can replace the temporary proposal but cannot accept a plan. If unavailable, check the Codex CLI configuration or use the separate draft workflow below.

1. Type `/exit`. PaceVault displays the proposed week in Terminal. A discussion without a staged plan ends without a prompt.
2. Check dates, workload and recovery. Type `y` to accept. Enter or `n` discards the temporary proposal.
3. PaceVault checks the snapshot date and plan revision, saves the plan, prints the report paths and refreshes the compact snapshot. Use `./pv prepare --baseline` again for another extended assessment.

The dated Markdown file contains the phase, seven sessions, rationale and next review. For example, open `04-10 JAN 2027.md` in the private folder. Weeks spanning months include both months. Revising the same week replaces its Markdown file and preserves accepted revisions in SQLite. Other weeks retain their own files.

```bash
open "$HOME/Library/Application Support/PaceVault"
```

Run `./pv report` to regenerate the latest accepted week and HTML dashboard. Without an accepted plan it writes only the dashboard by default. Choose **Runs** in Activity history to hide other sports. Open a row for heart rate, effort, knee score and up to 40 recorded laps per run across 28 days. The distance chart uses 12 rolling seven-day periods. Open longer planned sessions or Coach’s notes for details. The report end date filters workouts and leaves the latest accepted plan selected.

### Optional separate draft workflow

```bash
./pv draft "Climbing Wednesday and Saturday. Friday completely off. Three evening runs. Repeat the current interval load if justified."
```

This runs Codex exec with the bundled plan schema and saves the final response to a new plan file. It uses read-only model shell permissions, skips the Git check for this local non-repository folder and requests an ephemeral session. The launcher writes the draft. It never auto-imports it. Repeat constraints from the earlier discussion because a fresh session starts. Use short non-sensitive prompt text, which may remain in shell history. Wait for the printed absolute path. No successful draft path means no plan has been accepted.

## 7. Check and import a separate draft

Open the exact printed file with TextEdit. Replace the example filename in both commands. Quotation marks preserve the space in Application Support.

```bash
open -a TextEdit "$HOME/Library/Application Support/PaceVaultCoach/plan.ABC12345.json"
```

Check that parent equals the current revision, week is the intended Monday and the seven sessions are ordered Monday through Sunday. Review the workload and dates yourself. Read reason and next, which preserve the coaching rationale. If you disagree, leave the draft unimported and request a new one with your changes.

```bash
./pv import-plan "$HOME/Library/Application Support/PaceVaultCoach/plan.ABC12345.json"
./pv report
open "$HOME/Library/Application Support/PaceVault/review.html"
./pv prepare
./pv query overview
```

Acceptance increments the revision. Confirm the new revision and Monday. The importer checks structure and stale parents, but it cannot verify authorship, clinical suitability or that the date is the one you intended. Use a single printable line of 1–500 characters for phase and each session and 1–1000 for reason and next. See example-plan.json for the shape. Do not import that example into your real history.

## 8. Weekly checklist

- After each activity, sync or import, then use list and feedback.
- Sunday evening, prepare the snapshot. Verify as_of and recent sessions. Check all before sharing.
- Discuss the week in coach. Ask to save the agreed table, then use /exit and confirm in Terminal.
- Every four weeks, compare 12 weekly totals with the last 28 days of session detail. If you need older laps, prepare a historical snapshot and restore the current one before drafting.

**Without Codex CLI** · Run `./pv report --chatgpt`, open the private data folder and inspect weekly_review.txt. Upload just that file manually to ChatGPT if comfortable. Ask for coaching_update.json. Use `./pv import-plan "$HOME/Downloads/coaching_update.json"` and resume section 7. For data only, `./pv report --export` writes weekly_context.json. These files include 28 days of sessions but only seven days of lap detail. Report also accepts --end. Each output stays on disk until replaced or removed.

## 9. Data and security

| Location under ~/Library/Application Support | Contents |
|---|---|
| PaceVault/training.sqlite | Private records, compressed samples, feedback, sync checkpoints and accepted plans |
| PaceVault/*.md | Dated weekly plans generated locally |
| PaceVault/review.html | Local plan and workout report |
| PaceVaultCoach/coaching.sqlite | Replaceable filtered snapshot, including dates, scores, injury context and latest plan text |
| PaceVaultCoach/query.py, AGENTS.md, plan.schema.json | Copies of the query tool, coaching instructions and output requirements |
| PaceVaultCoach/plan.*.json | Drafts, including rejected drafts. Remove obsolete files after review |

No archive of original FIT files is created. The importer excludes GPS, device serial numbers and titles. The snapshot also excludes private IDs, free-text notes, precise start times and raw samples. Previous plan text is included verbatim. Keep secrets and private notes out of plans. The queries open the snapshot read-only. Both databases, exports and drafts are plaintext. Use FileVault and encrypted backups. Keep the working folders private and separate from sync services.

**Important** · A separate database, AGENTS.md and a read-only shell limit accidental changes. They do not enforce a read boundary against a local agent running as you. Codex may be able to read other local files and earlier drafts. Query results and prompts can be sent to OpenAI. Ephemeral mode limits local session persistence, not cloud processing. For stricter control use the manual reviewed-file workflow or an isolated OS account with only approved data. Do not paste keys into Codex, approve unexpected permissions or disable its sandbox.

## 10. Troubleshooting

| Symptom | What to check |
|---|---|
| pv missing or permission denied | Confirm `pwd` and `ls`. Run `chmod u+x pv` only on the inspected launcher. |
| Missing virtual environment | Run `uv sync --locked --python 3.12 --no-build` in the extracted folder. |
| No snapshot or empty results | Run list, then prepare with the correct date. Demo and personal data are separate. |
| Unrecognised Codex options | Check `codex --version` and `codex exec --help`. Update your CLI or use the manual workflow. |
| Query works locally but fails in Codex | Check python3 on PATH and the working directory. Use the manual packet if access remains blocked. |
| Stale plan | Another plan was accepted. Prepare again and draft from the latest revision. Do not simply edit the parent. |
| Invalid week or format | Confirm Monday, exact fields, seven printable single-line strings and no Markdown fences. |
| FIT decoding failed | Use an original single-session FIT or ZIP with one FIT, at most 12 MiB each before and after decompression. |
| HTTP 401, 403 or 429 | Check API access and key expiry privately. For rate limiting, wait and retry later. |
| Unsafe directory or database | Check ownership, symlinks and permissions. Expected modes are 0700 on private folders and 0600 on data files. Never use chmod 777. |

Official references · [Codex CLI](https://developers.openai.com/codex/cli/) · [CLI flags](https://developers.openai.com/codex/cli/reference/) · [Non-interactive mode](https://developers.openai.com/codex/noninteractive/) · [Garmin Personal API](https://developer.garmin.com/gc-developer-program/personal/personal-faq/) · [Garmin FIT activity records](https://developer.garmin.com/fit/articles/file-types/activity.html)
