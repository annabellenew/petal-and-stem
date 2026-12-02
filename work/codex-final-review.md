# Petal & Stem final independent re-review

December 1, 2026

The three approved fixes pass independent re-review. The saved week 03 forecast, purchasing plan, and SQLite results reconcile. The remaining submission gates are the owner-approved delivery of the working tree and confirmation that the workflow passes on GitHub. The workflow still references two actions that declare the retired Node 20 runtime.

## Approved fixes

I reviewed the implementation against the original Codex findings, errors E6–E8, and Decisions 59–61. I ran `checks/test_codex_fixes.py` on Windows with Python 3.15.2. All 20 checks passed, including confirmation that project data and outputs were unchanged.

| Finding | Confirmed behavior |
| --- | --- |
| E6 · Conflicting sales with an invalid row | Cleaning removes exact copies under C3, then groups rows with a usable flower and date before applying C10. In the mixed-validity fixture, both rows are excluded. The valid row gets a C4 exception for owner review, and the invalid row keeps its C10 reason with the conflict noted. Each contributes one unresolved exception. The existing raw sales files contain no mixed-validity group of this kind. |
| E7 · False shelf-life gap | The gap comes from unmet demand in the final FEFO allocation after the new stock’s last usable date. The original case orders one 10-bunch pack and reports zero gap and zero remaining shortage. Raising day-three demand produces a genuine 5.00-bunch gap. |
| E8 · Restore point removed too early | The restore point survives through the final raw-file comparison and successful run-log write. Scratch tests passed for a post-load failure, changed raw-file fingerprint, log-write failure, failed restore, and success. The failure tests confirmed rollback where restoration succeeded, explicit reporting and backup retention where it failed, and lock release. |

The E8 tests simulate failures by substituting the workflow steps in a scratch copy. The dashboard can still briefly read the updated database before the dashboard check completes. Staging the database remains a pending decision. The older `test_workflow_order.py` assumes the week 01 starting state and is intentionally outside final-state CI. The current evaluation exercises chronological stops and validation rollback using the real workflow in a scratch copy.

## Current results

All checks below exited 0 in this review.

| Check | Result |
| --- | --- |
| `validate_clean_data.py` | 28/28 |
| `verify_forecast.py` | 35 forecasts, zero mismatches. I also confirmed 35 distinct date-and-flower keys. |
| `verify_orders.py` | 92/92 |
| `verify_database.py` | 22/22 |
| `verify_dashboard.py` | 31/31 via Streamlit AppTest |
| `test_codex_fixes.py` | 20/20 |
| `evaluate_scenarios.py` | 30/30 |

The latest run uses synthetic sales and inventory through December 21, 2026, and plans for December 22–28. All three current output CSVs match the archived week 03 copies byte for byte. Summing the five purchase rows gives **375.66 bunches of forecast demand, 291 bunches recommended, $1,467.25 in estimated cost, and 0.59 bunches of projected waste**. All projected waste is from the new Tulip order. The plan reports zero pre-delivery shortage and zero shelf-life gap during the planning window. The separate between-delivery alerts concern days after December 28. The Christmas forecast retains the documented holiday limitations.

SQLite returned `ok` on a read-only integrity check. A new database built in a temporary copy reproduced the current 1,008 cleaned sales rows, five supplier rows, five inventory rows, 35 forecast rows, five purchasing rows, and 70 daily allocation rows. The fresh build contains the latest run. The working database also retains three earlier runs, whose archived evidence remains in the repository. A separate seed-42 regeneration produced nine byte-identical raw CSVs.

## Evaluation score

**32/32 counts expected outcomes in the evaluation report. 30/30 counts assertions printed by the evaluation script.** The report scores six scenarios using 5 + 6 + 6 + 4 + 6 + 5 outcome rows. It combines archived runs, the evaluation script, and other verifiers. For example, the five S1 outcomes use the saved week 01 run, S5.5 uses order and regression checks, and S6.3–S6.4 use the recovery regressions. The script also splits some outcomes into multiple assertions, such as the two S4.1 checks, and counts scratch cleanup and project preservation. Both counts already appear together in the original evaluation report. The final cleanup reran the script and reported its assertion count. No loss of two passing outcomes is indicated.

## GitHub Actions and submission

1. **Update the action versions before relying on hosted CI.** The workflow uses `actions/checkout@v4` and `actions/setup-python@v5`, both of which declare Node 20. GitHub removed Node 20 on September 23, 2026, runs JavaScript actions on Node 24, and directs users to Node 24-compatible action releases. This is a compatibility risk with the configured tags, and a hosted failure has yet to be observed. Use supported Node 24 releases and verify the first owner-approved run. [GitHub runtime notice](https://github.blog/changelog/2026-09-23-node-20-is-no-longer-available-in-github-actions/), [checkout v4 metadata](https://github.com/actions/checkout/blob/v4/action.yml), [setup-python v5 metadata](https://github.com/actions/setup-python/blob/v5/action.yml), [checkout v5 metadata](https://github.com/actions/checkout/blob/v5/action.yml), [setup-python v6 metadata](https://github.com/actions/setup-python/blob/v6/action.yml)
2. **Python 3.15 is available for the target runner.** GitHub lists Ubuntu 26.04 x64 for `ubuntu-latest`. The setup-python build manifest has stable 3.15.2 x64 builds for Ubuntu 26.04 and 24.04. The pandas pin offers a CPython 3.15 manylinux x86-64 wheel, and Streamlit and Altair offer platform-independent wheels for the pinned releases. The actual Ubuntu pip resolution and full workflow remain unverified. [Python release schedule](https://peps.python.org/pep-0790/), [runner images](https://github.com/actions/runner-images), [Python build manifest](https://github.com/actions/python-versions/blob/main/versions-manifest.json), [pandas files](https://pypi.org/project/pandas/3.1.2/#files), [Streamlit files](https://pypi.org/project/streamlit/1.67.0/#files), [Altair files](https://pypi.org/project/altair/6.3.0/#files)
3. **Submit the working tree after owner approval.** Git currently tracks only `.gitignore` and `README.md`. The implementation, workflow, required CSVs, and evidence are still untracked in the primary workspace. Submitting the current commit alone would omit them. The local SQLite file, virtual environment, and standard credential paths are ignored. The handoff’s successful Windows Git Bash rehearsal is separate from hosted Ubuntu verification.
4. **Clarify the submission narrative.** Label the evaluation score and script assertion count wherever both are cited. The evaluation report still describes the earlier dashboard testing state, including pending MCP and outside-user testing. The handoff and later testing reports document their completion. The README also describes cleaned data and outputs as committed, while that is still pending in this workspace.

The saved evidence includes three successful weekly runs with screenshots, owner hand checks, six evaluation scenarios, Chrome DevTools MCP testing, outside-user feedback, and the independent reviews. I found no further blocker in the local results or the recorded core project requirements.

## Review scope

I used the prior review, error log, decisions, data definitions, and handoff to resume the review and recorded the new findings here. I used temporary copies for regeneration and database rebuilding. The application, source data, live database, and historical run evidence were preserved. No Git commit, push, or publication was performed.
