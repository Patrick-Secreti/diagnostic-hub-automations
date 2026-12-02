# Automation operations

Configuration snapshot: December 2, 2026. This public guide excludes private infrastructure details and credential values. The [OEM monitor README](../README.md) contains detailed source coverage, research limits and local testing instructions.

## Workflow inventory

| Workflow | Entry point | Dispatch options | State branch |
| --- | --- | --- | --- |
| [OEM Service Monitor](../.github/workflows/daily.yml) | `monitor.py`, `research.py`, `sources.json` | `dry_run`, `ai_research` | `monitor-state`, `monitor-research-budget` |
| [Automotive News](../.github/workflows/automotive-news.yml) | `automotive_news.py` | `publish`, `rss_only` | `news-state` |
| [ASE Question of the Day](../.github/workflows/ase-question.yml) | `ase_question.py` | `mode` (question/answer), `publish` | `ase-state` |
| [Weekly Diagnostic Challenge](../.github/workflows/diagnostic-challenge.yml) | `diagnostic_challenge.py` | `mode` (case/hint/resolution), `publish` | `challenge-state` |
| [YouTube Activity Monitor](../.github/workflows/youtube-activity.yml) | `youtube_activity.py` | Dispatch; may deliver immediately | `youtube-state` |
| [YouTube Morning Brief](../.github/workflows/youtube-morning-brief.yml) | `youtube_morning_brief.py` | Dispatch; may deliver immediately | None declared in workflow |
| [Earnings Calendar](../.github/workflows/earnings-calendar.yml) | `scripts/earnings_calendar.py` | Dispatch; may deliver immediately | None declared in workflow |

The OEM workflow currently gates daily delivery to weekdays 07:30–09:15 America/New_York, with a separate three-hour official-alert trigger. This differs from the older 07:00 README description. The other listed workflows declare manual dispatch; external scheduler configuration must be checked separately. A dispatch trigger does not prove automatic scheduling is configured.

## Troubleshooting

1. Check the destination before retrying; a remote post may have succeeded before state was saved.
2. In [Actions](../actions), inspect the latest workflow run, job summary, trigger, branch and failed step. If no run exists, check the scheduler and authentication.
3. Check time gates and existing state before diagnosing a skip as a failure.
4. Fix failing tests before publishing. Use supported preview options and inspect output. AI previews can still cost money; workflows without previews may post immediately.
5. Check source availability, API quota, configured secret names and delivery receipt. A source fetch failure is not evidence of an OEM outage or restoration.
6. Preserve state branches; do not reset them to force a delivery. Confirm destination and state before manual reruns.

## Security and change control

This repository is public, including state branches. Never commit credentials, private email content, personal subscriber information, customer identifiers or private infrastructure configuration. Use secret storage and least-privilege access. Consult each workflow YAML for its required secret names. Review actual provider billing; workflow-level research reservations do not cap all account charges.

For changes, record purpose, workflow, trigger, inputs/outputs, test result, delivery verification, cost impact and rollback commit. Verify external scheduler changes separately. Update this guide whenever workflow interfaces change. To stop delivery, disable the applicable trigger(s) and cancel active runs as needed. Revert code changes without deleting delivery history.
