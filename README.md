# Approval log checker

> **Paused.** This project is not for sale and gets no regular updates. The code stays here as an example.
>
> **Correction, December 2026:** earlier versions said this tool showed compliance with the EU AI Act, GDPR and NIST guidance, and that a 2,500 ms review time was a legal rule. Both claims were wrong. Please don't rely on an earlier result as proof of compliance.

When a person must approve an AI decision, do they look at it or just click? This small Python tool reads a log of approvals and points out records that need a closer look.

## What it checks

| Check | House rule |
| --- | --- |
| Subject ID | Looks like a SHA-256 value, not a name or email address |
| Review time | At least 2,500 ms, or the minimum you choose |
| Record hash | A SHA-256 value that isn't an obvious placeholder |

## What it can't tell you

- **Whether you follow the law.** Article 14 of the EU AI Act asks for effective human oversight. It doesn't set a minimum number of seconds.
- Whether the person read or understood the decision.
- Whether a hash is genuine. It only checks the format.
- Whether personal information is truly anonymous. Hashed personal data can still be personal data.

## Run it

You need Python 3.9 or newer, and nothing else.

```bash
git clone https://github.com/jayvion-Strata/veritas-article14-scanner.git
cd veritas-article14-scanner
python3 article14_scanner.py --sample
python3 article14_scanner.py your-log.json --min-review-ms 4000
```

| Exit code | Meaning |
| --- | --- |
| 0 | Checked, no issues |
| 1 | Checked, issues found |
| 2 | Nothing was checked, for example because the file is missing |

## Log format

```json
[
  {
    "task_id": "TASK-1",
    "oversight_mode": "HITL",
    "subject_hash": "sha256:9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08",
    "risk_score": 0.94,
    "operator_dwell_ms": 3120,
    "record_hash": "sha256:60303ae22b998861bce3b28f33eec1be758a213c86c93c076dbe9f558c11c752"
  }
]
```

The review time is checked when `oversight_mode` is `HITL` (a person must approve), or when `risk_score` is missing or 0.75 or higher.

## Pause before approving

`frontend/hitl-guard.js` keeps a button locked for a short time while the page is open. It slows down quick clicks. A user can bypass it in their own browser, so check approvals on your server too.

```html
<script src="hitl-guard.js" defer></script>
<button data-review-guard data-review-ms="2500" data-review-task="TASK-1">Approve</button>
```

## Test it

```bash
pip install pytest
python -m pytest
```
