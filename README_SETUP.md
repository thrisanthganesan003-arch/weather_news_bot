# Daily Weather and News Email Reporter

A non-interactive Python reporter designed to run on GitHub Actions.

## What it sends

- Current weather and today's forecast for the configured location.
- Next 12 hours of weather.
- Top 2 international headlines.
- Top 2 Indian headlines.
- One HTML + plain-text email.

Travel guidance, interactive console prompts, and the always-running local scheduler have been removed.

## 1. Add these GitHub repository secrets

Open **GitHub repository → Settings → Secrets and variables → Actions → New repository secret**.

| Secret name | Value |
|---|---|
| `WEATHER_LATITUDE` | Latitude, e.g. `11.0168` |
| `WEATHER_LONGITUDE` | Longitude, e.g. `76.9558` |
| `WEATHER_LOCATION` | `Coimbatore, Tamil Nadu, India` |
| `EMAIL_TO` | Recipient email address |
| `GMAIL_ADDRESS` | Gmail sender address |
| `GMAIL_APP_PASSWORD` | Gmail App Password (not your normal Gmail password) |

Do not put credentials directly in the Python file or workflow YAML.

## 2. Add files to your repository

Keep this structure:

```text
your-repository/
├── weather_news_report.py
├── requirements.txt
└── .github/
    └── workflows/
        └── daily-weather-news.yml
```

## 3. Schedule

The workflow currently runs every day at **07:00 AM India Standard Time**.

GitHub Actions cron uses UTC:
- 07:00 IST = 01:30 UTC
- Current cron: `30 1 * * *`

To change the time, convert the desired IST time to UTC and update the cron expression. You can also run it manually from **Actions → Daily Weather and News Email → Run workflow**.

## 4. Run locally (optional)

PowerShell example:

```powershell
$env:WEATHER_LATITUDE="11.0168"
$env:WEATHER_LONGITUDE="76.9558"
$env:WEATHER_LOCATION="Coimbatore, Tamil Nadu, India"
$env:EMAIL_TO="recipient@example.com"
$env:GMAIL_ADDRESS="your-sender@gmail.com"
$env:GMAIL_APP_PASSWORD="your-16-character-app-password"

python -m pip install -r requirements.txt
python weather_news_report.py
```

The news headlines are retrieved from Google News RSS search feeds. Weather data comes from Open-Meteo.
