# Job Hunt Agent — Setup Guide

## Quick Start

### 1. Install Python dependencies
```bash
pip install -r requirements.txt
playwright install chromium
```

### 2. Add your resume
Copy your PDF resume into the `resume/` folder and name it `resume.pdf`:
```
resume/resume.pdf
```

### 3. Configure credentials
```bash
cp .env.example .env
```
Open `.env` and fill in:
- `ANTHROPIC_API_KEY` — get from https://console.anthropic.com
- `LINKEDIN_EMAIL` / `LINKEDIN_PASSWORD`
- `NAUKRI_EMAIL` / `NAUKRI_PASSWORD`

### 4. Run the agent

**Single run (apply to jobs once, then stop):**
```bash
python main.py
```

**Continuous mode (runs every 3 hours automatically):**
```bash
python main.py --loop
```

**Check stats:**
```bash
python main.py --stats
```

---

## Configuration (`.env`)

| Variable | Default | Description |
|---|---|---|
| `CHECK_INTERVAL_HOURS` | `3` | Hours between search cycles in `--loop` mode |
| `MAX_APPLICATIONS_PER_RUN` | `15` | Max jobs to apply to per cycle |
| `MIN_MATCH_SCORE` | `0.65` | Claude's minimum fit score (0-1) to apply |
| `EXPERIENCE_YEARS` | `0` | Your years of experience (used in form fields) |
| `PREFERRED_LOCATIONS` | `Remote,Bangalore,...` | Comma-separated preferred locations |
| `HEADLESS` | `false` | Set `true` to run browser invisibly |

---

## How It Works

```
1. Resume PDF  →  Claude Opus  →  Structured Profile (name, skills, experience...)
2. Search LinkedIn & Naukri for new job postings
3. For each new job:
   a. Claude scores job fit (0-1) against your profile
   b. If score ≥ MIN_MATCH_SCORE:
      → Claude generates a tailored cover letter
      → Playwright fills and submits the application
4. All results saved to applications.db (SQLite)
5. Wait CHECK_INTERVAL_HOURS, repeat
```

---

## Files

```
job hunt/
├── main.py                 # Entry point
├── config.py               # All settings (reads from .env)
├── models.py               # Job and UserProfile data classes
├── requirements.txt
├── .env                    # Your secrets (create from .env.example)
├── resume/
│   └── resume.pdf          # Put your resume here
├── applications.db         # Auto-created SQLite database
├── browser_data/           # Auto-created browser session storage
├── agent/
│   ├── profile_extractor.py   # PDF → structured profile via Claude
│   ├── job_matcher.py         # Job fit scoring via Claude
│   └── cover_letter.py        # Cover letter generation via Claude
├── scrapers/
│   ├── base.py                # Shared scraper logic
│   ├── linkedin.py            # LinkedIn Easy Apply automation
│   └── naukri.py              # Naukri apply automation
└── utils/
    ├── browser.py             # Playwright setup + human-like delays
    └── logger.py              # Rich logging
```

---

## Notes

- **First run**: The browser will open visibly so you can complete any CAPTCHA or OTP verification. Once logged in, the session is saved in `browser_data/` and reused.
- **LinkedIn Easy Apply**: Only jobs with the "Easy Apply" button are targeted — no external redirects.
- **Rate limiting**: The agent uses random delays between actions to mimic human behaviour.
- **Prompt caching**: Your profile and system prompts are cached with Claude, reducing API costs on repeated calls.
