"""
Tandoor iCal Feed Service

Generates iCalendar feeds from Tandoor meal plans using ics.py.
"""

import os
from datetime import datetime, timedelta
from typing import Optional
from zoneinfo import ZoneInfo

import httpx
from fastapi import FastAPI, Query
from fastapi.responses import PlainTextResponse
from ics import Calendar, Event

app = FastAPI(title="Tandoor iCal Feed")

# Configuration
TANDOOR_URL = os.environ.get("TANDOOR_URL", "http://web_recipes")
TANDOOR_API_TOKEN = os.environ.get("TANDOOR_API_TOKEN")
TANDOOR_PUBLIC_URL = os.environ.get("TANDOOR_PUBLIC_URL", "")
TIMEZONE = os.environ.get("TIMEZONE", "America/Toronto")  # Default to EST


def get_client() -> httpx.Client:
    """Create HTTP client for Tandoor API."""
    if not TANDOOR_API_TOKEN:
        raise ValueError("TANDOOR_API_TOKEN environment variable is required")

    return httpx.Client(
        base_url=TANDOOR_URL.rstrip("/"),
        headers={
            "Authorization": f"Bearer {TANDOOR_API_TOKEN}",
            "Content-Type": "application/json",
            "Host": "localhost",
        },
        timeout=30.0,
    )


def fetch_meal_plans(days_ahead: int = 30, days_behind: int = 7) -> list:
    """Fetch meal plans from Tandoor."""
    with get_client() as client:
        # Calculate date range
        today = datetime.now().date()
        from_date = (today - timedelta(days=days_behind)).isoformat()
        to_date = (today + timedelta(days=days_ahead)).isoformat()

        # Query meal plans
        response = client.get(
            "/api/meal-plan/",
            params={"from_date": from_date, "to_date": to_date},
        )
        response.raise_for_status()
        data = response.json()

        # Extract results from paginated response
        if isinstance(data, dict) and "results" in data:
            return data["results"]
        return data if isinstance(data, list) else []


def create_ical_feed(meal_plans: list) -> Calendar:
    """Convert meal plans to iCal format using ics.py."""
    cal = Calendar()
    local_tz = ZoneInfo(TIMEZONE)

    for plan in meal_plans:
        event = Event()

        # Get recipe name and meal type
        recipe = plan.get("recipe", {})
        recipe_id = recipe.get("id")
        recipe_name = recipe.get("name", "Unknown Recipe")
        meal_type = plan.get("meal_type", {}).get("name", "Meal")

        # Event name
        event.name = f"{meal_type}: {recipe_name}"

        # Parse date and set time based on meal type
        from_date_str = plan.get("from_date", "")
        if from_date_str:
            # Parse the datetime and convert to local timezone
            event_date = datetime.fromisoformat(from_date_str.replace("Z", "+00:00"))
            event_date = event_date.astimezone(local_tz)

            # Set time based on meal type (in local timezone)
            meal_type_lower = meal_type.lower()
            if "breakfast" in meal_type_lower or "brunch" in meal_type_lower:
                hour = 8
            elif "lunch" in meal_type_lower:
                hour = 12
            elif "dinner" in meal_type_lower:
                hour = 18
            elif "snack" in meal_type_lower:
                hour = 15
            else:
                hour = 12

            # Set start time in local timezone
            event_date = event_date.replace(hour=hour, minute=0, second=0, microsecond=0)
            event.begin = event_date
            event.duration = timedelta(hours=1)

        # Build description
        description_parts = []

        # Add Tandoor recipe URL and Kitshn mobile app URL
        if TANDOOR_PUBLIC_URL and recipe_id:
            recipe_url = f"{TANDOOR_PUBLIC_URL.rstrip('/')}/recipe/{recipe_id}"
            kitshn_url = f"https://x.kitshn.app/#{TANDOOR_PUBLIC_URL.rstrip('/')}/recipe/{recipe_id}"
            description_parts.append(f"Recipe: {recipe_url}")
            description_parts.append(f"Kitshn (Mobile): {kitshn_url}")

        if plan.get("servings"):
            description_parts.append(f"Servings: {plan['servings']}")
        if plan.get("note"):
            description_parts.append(f"Note: {plan['note']}")

        # Add recipe description
        if recipe.get("description"):
            description_parts.append(f"\n{recipe['description']}")

        if description_parts:
            event.description = "\n".join(description_parts)

        # Set event URL to Tandoor recipe page
        if TANDOOR_PUBLIC_URL and recipe_id:
            event.url = f"{TANDOOR_PUBLIC_URL.rstrip('/')}/recipe/{recipe_id}"

        # Add event to calendar
        cal.events.add(event)

    return cal


@app.get("/")
async def root():
    """API information."""
    return {
        "service": "Tandoor iCal Feed",
        "endpoints": {
            "calendar": "/calendar.ics - Get meal plan calendar feed",
            "health": "/health - Health check",
        },
        "usage": "Subscribe to /calendar.ics in your calendar app",
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    try:
        with get_client() as client:
            response = client.get("/api/meal-type/")
            response.raise_for_status()
        return {"status": "healthy", "tandoor": "connected"}
    except Exception as e:
        return {"status": "unhealthy", "error": str(e)}


@app.get("/calendar.ics", response_class=PlainTextResponse)
async def get_calendar(
    days_ahead: int = Query(30, description="Days to include in future"),
    days_behind: int = Query(7, description="Days to include in past"),
):
    """
    Generate iCal feed from Tandoor meal plans.

    Subscribe to this URL in your calendar app (Google Calendar, Apple Calendar, etc.)

    Args:
        days_ahead: Number of days ahead to include (default: 30)
        days_behind: Number of days behind to include (default: 7)

    Returns:
        iCalendar feed in .ics format
    """
    try:
        # Fetch meal plans
        meal_plans = fetch_meal_plans(days_ahead=days_ahead, days_behind=days_behind)

        # Generate calendar
        cal = create_ical_feed(meal_plans)

        # Return as iCal format
        return PlainTextResponse(
            content=cal.serialize(),
            media_type="text/calendar",
            headers={
                "Content-Disposition": 'inline; filename="tandoor-meals.ics"',
                "Cache-Control": "private, max-age=3600",
            },
        )
    except Exception as e:
        return PlainTextResponse(
            content=f"Error generating calendar: {str(e)}",
            status_code=500,
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
