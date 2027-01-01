# PaceVault 0.3

![Status: experimental](https://img.shields.io/badge/status-experimental-b45309?style=flat)
[![License: MIT](https://img.shields.io/badge/license-MIT-006e53?style=flat)](LICENSE)
![Platform: macOS](https://img.shields.io/badge/platform-macOS-343d46?style=flat)
![Python 3.11 to 3.13](https://img.shields.io/badge/Python-3.11%20to%203.13-3776ab?style=flat)
![Storage: SQLite](https://img.shields.io/badge/storage-SQLite-006e53?style=flat)

I built PaceVault to try out a weekly routine with Garmin workouts, a local training log and Codex. It keeps the full history in a private SQLite database and creates a filtered snapshot for coaching.

> [!CAUTION]
> PaceVault is a personal experiment. Its examples, reports and AI-generated plans are not sports coaching, medical advice or health guidance.

![PaceVault HTML dashboard showing weekly running distance, past activities and a seven-day plan](docs/dashboard.png)

*Dashboard preview generated entirely from synthetic workouts and a fictional plan.*

**Start here** · [User guide](USER_GUIDE.md) · [Query commands](USER_GUIDE.md#5-query-the-coaching-database) · [Codex prompts](USER_GUIDE.md#6-ask-codex) · [Troubleshooting](USER_GUIDE.md#10-troubleshooting)

## First five minutes

Already have PaceVault? Open Terminal in your existing checkout and skip the clone step. To get a fresh copy, use a GitHub account with repository access and run these commands from a private working directory.

```bash
git clone https://github.com/shangweisong/PaceVault.git
cd PaceVault
```

Run the following from the project root, where `pv`, `pyproject.toml` and `uv.lock` live. Skip either Homebrew command if the tool is already installed. Review the scripts before entering credentials.

```bash
brew install uv
brew install --cask codex
uv sync --locked --python 3.12 --no-build
uv run --locked --offline --no-sync python -m unittest discover -v
./pv demo
```

Expect 17 tests and a synthetic workout with six 400 m efforts averaging 95.5 seconds. Open the printed demo.html file. Demo data stays separate. The demo requires no Garmin or OpenAI credentials. If the shell says “permission denied” for pv, run `chmod u+x pv`.

## First real workout

Replace the example filename with your Garmin Connect **Export Original** ZIP or FIT. Choose a recent run. For an old activity, add `--end YYYY-MM-DD` using the workout date to the prepare command.

```bash
./pv import-fit "$HOME/Downloads/activity.zip"
./pv list
./pv prepare
./pv query overview
./pv query sessions --days 7
./pv query intervals --last 5
```

Review `./pv query all` before using a cloud model. No data is sent by those commands. Sign in via `codex login` using your ChatGPT account, then check `codex login status`. The interactive session starts with `./pv coach`. Read [the security limits](USER_GUIDE.md#9-data-and-security) first.

## Initial and monthly assessments

Run `./pv prepare --baseline` for an initial fitness assessment or a deeper monthly review. Inspect `./pv query baseline` for the previous five complete calendar months and the current month through the snapshot date. Use `./pv query baseline --month YYYY-MM` for one covered month. Review `./pv query all` before starting `./pv coach "Assess my initial fitness using the baseline."`

Both `coach` and `draft` require today's Singapore snapshot. Historical snapshots remain queryable. Preparing reads local records only, so check for missing imports. Return to `./pv prepare` for compact weekly reviews.

## Sunday routine

| Step | In Terminal, from the project folder |
|---|---|
| Bring in new activities | `./pv sync --incremental` or import individual files |
| Log effort and knee score | `./pv list`, then `./pv feedback 1` using the actual private ID |
| Refresh the snapshot | `./pv prepare` |
| Check what will be available | `./pv query all` |
| Discuss the week and review a dated table | `./pv coach` |
| Request the agreed plan in that chat | “Save this week’s plan.” |
| Once staged, exit and confirm in Terminal | `/exit`, then `y` |
| Regenerate Markdown and HTML later if needed | `./pv report` |

Confirmation saves the revision, writes a file such as `04-10 JAN 2027.md` and `review.html` under `~/Library/Application Support/PaceVault/`, then refreshes the compact snapshot. The same steps work in your initial assessment chat. Pressing Enter at confirmation discards the proposal. The shell stays read-only during coaching. A local tool stages only the proposed plan.

The separate `./pv draft` and `./pv import-plan` commands remain available. If you prefer to avoid local agent access, use `./pv report --chatgpt` and manually share only the reviewed text file.

## Scope and verification

- The launcher uses the uv environment directly. There is no installed `pacevault` command. `./pv --help` lists the available commands.
- New filtered snapshot and query commands ship with this release. Existing 0.2 users keep the same private data path. Refresh the snapshot after each change.
- Original FIT archives are discarded by the importer after processing. There is no Bronze archive. Sleep, HRV, automated scheduling, injury prediction and workout uploads are outside this version.
- Synthetic FIT, privacy checks, plan validation and local query tests ran on Linux with Python 3.12. The CLI flags were checked locally. Your Mac, Garmin account, Keychain and a signed-in Codex plan generation still need a real-world trial.
- The databases are plaintext. Read-only shell settings reduce write risk but don't guarantee that an agent can only read this snapshot. Do not use the CLI on sensitive data without understanding this limitation.

## License

PaceVault is available under the [MIT License](LICENSE).
