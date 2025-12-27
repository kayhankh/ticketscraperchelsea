# 🎫 Chelsea vs Man United Ticket Price Monitor

Automatically monitors ticket prices on livefootballtickets.com and sends email alerts when prices drop.

## Features

- **Daily price checks** - Runs twice daily (9 AM & 6 PM UTC) via GitHub Actions
- **Price drop alerts** - Email notification when the cheapest ticket price decreases
- **Price history** - SQLite database tracks all prices over time
- **Free hosting** - Uses GitHub Actions free tier (2,000 minutes/month)
- **Debug artifacts** - Screenshots saved for troubleshooting

## Quick Setup

### 1. Fork/Clone this repository

```bash
git clone <your-repo-url>
cd ticket-monitor
```

### 2. Set up Gmail App Password

You need a Gmail App Password (not your regular password):

1. Go to [Google Account Security](https://myaccount.google.com/security)
2. Enable 2-Step Verification if not already enabled
3. Go to [App Passwords](https://myaccount.google.com/apppasswords)
4. Select "Mail" and your device
5. Copy the 16-character password generated

### 3. Add GitHub Secrets

In your GitHub repo, go to **Settings → Secrets and variables → Actions** and add:

| Secret Name | Value |
|-------------|-------|
| `EMAIL_SENDER` | Your Gmail address (e.g., `you@gmail.com`) |
| `EMAIL_PASSWORD` | The 16-character App Password from step 2 |
| `EMAIL_RECIPIENT` | Where to send alerts (can be same as sender) |

### 4. Enable GitHub Actions

1. Go to the **Actions** tab in your repo
2. Click "I understand my workflows, go ahead and enable them"
3. Click on "Ticket Price Monitor" workflow
4. Click "Run workflow" to test manually

## Configuration

### Change Check Frequency

Edit `.github/workflows/check-prices.yml`:

```yaml
schedule:
  - cron: '0 9 * * *'   # 9 AM UTC daily
  - cron: '0 18 * * *'  # 6 PM UTC daily
  - cron: '0 */4 * * *' # Every 4 hours (example)
```

### Monitor Different Tickets

Edit `scraper.py` and change the `URL` constant:

```python
URL = "https://www.livefootballtickets.com/fixtures/your-match-here.html?qty=2&seatedTogether=true"
```

## Local Testing

```bash
# Install dependencies
pip install -r requirements.txt

# Install Chrome and ChromeDriver locally
# macOS: brew install chromedriver
# Ubuntu: sudo apt install chromium-chromedriver

# Run with environment variables
EMAIL_SENDER="you@gmail.com" \
EMAIL_PASSWORD="your-app-password" \
EMAIL_RECIPIENT="you@gmail.com" \
python scraper.py
```

## How It Works

```
┌─────────────────┐
│  GitHub Actions │
│  (Scheduled)    │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Selenium       │
│  (Headless)     │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  livefootball   │
│  tickets.com    │
└────────┬────────┘
         │
         ▼
┌─────────────────┐     ┌─────────────────┐
│  SQLite DB      │────▶│  Compare Prices │
│  (price.db)     │     └────────┬────────┘
└─────────────────┘              │
                                 │ Price dropped?
                                 ▼
                        ┌─────────────────┐
                        │  Gmail SMTP     │
                        │  (Email Alert)  │
                        └─────────────────┘
```

## Troubleshooting

### No prices found
- Check the debug screenshot artifact in Actions
- The site may have updated their HTML structure
- Site might be blocking GitHub's IP range

### Email not sending
- Verify Gmail App Password is correct
- Check that secrets are properly set in GitHub
- Look at Actions logs for SMTP errors

### Database issues
- Delete the `price-database` artifact to reset
- Check file permissions in workflow

## Cost

**$0** - This uses:
- GitHub Actions free tier (2,000 min/month for private repos, unlimited for public)
- Gmail SMTP (free)
- No external services required

## Files

```
ticket-monitor/
├── .github/
│   └── workflows/
│       └── check-prices.yml  # GitHub Actions workflow
├── scraper.py                # Main scraping script
├── requirements.txt          # Python dependencies
└── README.md                 # This file
```

## License

MIT - Do whatever you want with it!
