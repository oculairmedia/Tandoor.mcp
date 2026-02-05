# Tandoor iCal Feed Service

Publishes your Tandoor meal plans as an iCalendar (.ics) feed that you can subscribe to in any calendar app.

## Features

- 📅 Subscribe to meal plans in Google Calendar, Apple Calendar, Outlook, etc.
- 🔄 Auto-updates when you modify your meal plan in Tandoor
- ⏰ Smart timing: Breakfast at 8am, Lunch at 12pm, Dinner at 6pm, Snacks at 3pm
- 📝 Includes servings, notes, and recipe descriptions
- 🔗 Works with any calendar app that supports iCal subscriptions

## Quick Start

The service is running at: **http://localhost:8090**

### Subscribe to Your Meal Plan

**iCal Feed URL:**
```
http://localhost:8090/calendar.ics
```

Or with your public domain (recommended):
```
https://recipes.oculair.ca:8090/calendar.ics
```

### In Google Calendar:

1. Open Google Calendar
2. Click the **+** next to "Other calendars"
3. Select **"From URL"**
4. Paste: `http://localhost:8090/calendar.ics` (or your public URL)
5. Click **Add calendar**

### In Apple Calendar (macOS/iOS):

1. Open Calendar app
2. Go to **File → New Calendar Subscription** (macOS)
   Or **Settings → Accounts → Add Account → Other → Add Subscribed Calendar** (iOS)
3. Paste the URL
4. Set refresh interval (recommended: Every hour)
5. Click **Subscribe**

### In Outlook:

1. Go to **Calendar**
2. Click **Add calendar → Subscribe from web**
3. Paste the URL
4. Click **Import**

## API Endpoints

### `GET /`
Returns service information and available endpoints.

### `GET /calendar.ics`
Returns the iCalendar feed.

**Query Parameters:**
- `days_ahead` - Days to include in future (default: 30)
- `days_behind` - Days to include in past (default: 7)

**Examples:**
```bash
# Get next 60 days
http://localhost:8090/calendar.ics?days_ahead=60

# Get only upcoming meals (no past)
http://localhost:8090/calendar.ics?days_behind=0&days_ahead=30
```

### `GET /health`
Health check endpoint.

## Environment Variables

Set in `docker-compose.yml`:

- `TANDOOR_URL` - Internal Tandoor URL (default: `http://web_recipes`)
- `TANDOOR_API_TOKEN` - Your Tandoor API token (required)

## Development

### Test Locally
```bash
# Install dependencies
pip install -r requirements.txt

# Set environment variables
export TANDOOR_URL="http://localhost:8081"
export TANDOOR_API_TOKEN="your-token-here"

# Run
python app.py
```

### View in Browser
Open http://localhost:8090/calendar.ics to download the .ics file.

## How It Works

1. Fetches meal plans from Tandoor API
2. Converts each meal plan entry to an iCal event
3. Sets event times based on meal type:
   - Breakfast/Brunch: 8:00 AM
   - Lunch: 12:00 PM
   - Dinner: 6:00 PM
   - Snack: 3:00 PM
4. Includes recipe details in event description
5. Returns in standard iCal format

## Calendar Refresh Rate

Most calendar apps refresh subscribed calendars every 1-24 hours. To see updates faster:
- **Google Calendar**: Syncs every ~24 hours (cannot be changed)
- **Apple Calendar**: Set to 15 minutes or 1 hour
- **Outlook**: Set to hourly

## Troubleshooting

### Calendar not updating?
- Wait for the next automatic sync (can take hours)
- Force refresh: Remove and re-add the subscription
- Check the `/health` endpoint returns `{"status":"healthy"}`

### No events showing?
- Verify meal plans exist in Tandoor for the date range
- Check `days_ahead` and `days_behind` parameters
- Test the feed: `curl http://localhost:8090/calendar.ics`

### Events missing details?
- Ensure recipes have descriptions in Tandoor
- Add notes to meal plan entries for custom info

## Port Configuration

Default: **8090**

To change, edit `docker-compose.yml`:
```yaml
ical_service:
  ports:
    - "YOUR_PORT:8000"
```

## Security Note

This service uses your Tandoor API token. If exposing publicly:
1. Use HTTPS (reverse proxy with SSL)
2. Consider adding authentication
3. Restrict access via firewall/proxy rules
