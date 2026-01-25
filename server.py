#!/usr/bin/env python3
"""
Tandoor MCP Server - FastMCP implementation with HTTP transport.

A Model Context Protocol server for interacting with Tandoor Recipe Manager.
Provides tools for recipe management, meal planning, and shopping lists.
"""

import os
import httpx
from datetime import datetime
from typing import Optional
from fastmcp import FastMCP

# Configuration
TANDOOR_URL = os.environ.get("TANDOOR_URL", "http://web_recipes")
TANDOOR_API_TOKEN = os.environ.get("TANDOOR_API_TOKEN") or os.environ.get("TANDOOR_API_KEY")

if not TANDOOR_API_TOKEN:
    raise ValueError("TANDOOR_API_TOKEN or TANDOOR_API_KEY environment variable is required")

# Initialize FastMCP server
mcp = FastMCP("Tandoor Recipes")

# HTTP client setup
def get_client() -> httpx.Client:
    return httpx.Client(
        base_url=TANDOOR_URL.rstrip("/"),
        headers={
            "Authorization": f"Bearer {TANDOOR_API_TOKEN}",
            "Content-Type": "application/json",
        },
        timeout=30.0
    )


# Helper functions
def format_date(date_str: str) -> str:
    """Ensure date has time component for Tandoor API."""
    if "T" not in date_str:
        return f"{date_str}T00:00:00"
    return date_str


async def resolve_recipe_id(client: httpx.Client, recipe_ref: str) -> Optional[int]:
    """Resolve recipe name or ID to an ID."""
    if recipe_ref.isdigit():
        return int(recipe_ref)

    response = client.get("/api/recipe/", params={"query": recipe_ref})
    response.raise_for_status()
    recipes = response.json()

    if recipes and len(recipes) > 0:
        return recipes[0]["id"]
    return None


async def resolve_food_id(client: httpx.Client, food_ref: str) -> Optional[int]:
    """Resolve food name or ID to an ID."""
    if food_ref.isdigit():
        return int(food_ref)

    response = client.get("/api/food/", params={"query": food_ref})
    response.raise_for_status()
    foods = response.json()

    if foods and len(foods) > 0:
        return foods[0]["id"]
    return None


async def resolve_unit_id(client: httpx.Client, unit_ref: str) -> Optional[int]:
    """Resolve unit name or ID to an ID."""
    if unit_ref.isdigit():
        return int(unit_ref)

    response = client.get("/api/unit/", params={"query": unit_ref})
    response.raise_for_status()
    units = response.json()

    if units and len(units) > 0:
        return units[0]["id"]
    return None


# Recipe Management Tools
@mcp.tool
def get_recipes(
    query: Optional[str] = None,
    keywords: Optional[str] = None,
    foods: Optional[str] = None,
    rating: Optional[int] = None,
    limit: int = 10
) -> dict:
    """
    Search for recipes in Tandoor.

    Args:
        query: Search text for recipe names
        keywords: Comma-separated keyword IDs to filter by
        foods: Comma-separated food IDs to filter by
        rating: Minimum rating (1-5)
        limit: Maximum number of results (default 10)

    Returns:
        List of matching recipes with basic info
    """
    with get_client() as client:
        params = {"limit": limit}
        if query:
            params["query"] = query
        if keywords:
            params["keywords"] = keywords
        if foods:
            params["foods"] = foods
        if rating:
            params["rating"] = rating

        response = client.get("/api/recipe/", params=params)
        response.raise_for_status()
        recipes = response.json()

        return {
            "count": len(recipes),
            "recipes": [
                {
                    "id": r["id"],
                    "name": r["name"],
                    "rating": r.get("rating"),
                    "keywords": [k["name"] for k in r.get("keywords", [])],
                }
                for r in recipes
            ]
        }


@mcp.tool
async def get_recipe_details(recipe: str) -> dict:
    """
    Get complete details for a specific recipe.

    Args:
        recipe: Recipe ID or name to look up

    Returns:
        Full recipe details including ingredients and instructions
    """
    with get_client() as client:
        recipe_id = await resolve_recipe_id(client, recipe)
        if not recipe_id:
            return {"error": f"Recipe not found: {recipe}"}

        response = client.get(f"/api/recipe/{recipe_id}/")
        response.raise_for_status()
        r = response.json()

        ingredients = []
        for step in r.get("steps", []):
            for ing in step.get("ingredients", []):
                ingredients.append({
                    "amount": ing.get("amount"),
                    "unit": ing.get("unit", {}).get("name") if ing.get("unit") else None,
                    "food": ing.get("food", {}).get("name") if ing.get("food") else None,
                    "note": ing.get("note"),
                })

        return {
            "id": r["id"],
            "name": r["name"],
            "description": r.get("description"),
            "servings": r.get("servings"),
            "servings_text": r.get("servings_text"),
            "working_time": r.get("working_time"),
            "waiting_time": r.get("waiting_time"),
            "rating": r.get("rating"),
            "keywords": [k["name"] for k in r.get("keywords", [])],
            "ingredients": ingredients,
            "steps": [
                {
                    "order": s.get("order"),
                    "name": s.get("name"),
                    "instruction": s.get("instruction"),
                    "time": s.get("time"),
                }
                for s in r.get("steps", [])
            ],
        }


@mcp.tool
def create_recipe(
    name: str,
    description: Optional[str] = None,
    servings: int = 4,
    working_time: int = 0,
    waiting_time: int = 0,
    ingredients: Optional[str] = None,
    instructions: Optional[str] = None,
) -> dict:
    """
    Create a new recipe in Tandoor.

    Args:
        name: Recipe name
        description: Brief description
        servings: Number of servings (default 4)
        working_time: Active preparation time in minutes
        waiting_time: Passive waiting time in minutes
        ingredients: Ingredients text (one per line, format: "amount unit food")
        instructions: Step-by-step instructions

    Returns:
        Created recipe details
    """
    with get_client() as client:
        recipe_data = {
            "name": name,
            "description": description or "",
            "servings": servings,
            "servings_text": str(servings),
            "working_time": working_time,
            "waiting_time": waiting_time,
            "internal": False,
        }

        response = client.post("/api/recipe/", json=recipe_data)
        response.raise_for_status()
        recipe = response.json()
        recipe_id = recipe["id"]

        # Add step with ingredients and instructions if provided
        if ingredients or instructions:
            step_data = {
                "recipe": recipe_id,
                "instruction": instructions or "",
                "order": 0,
            }

            step_response = client.post("/api/step/", json=step_data)
            step_response.raise_for_status()
            step = step_response.json()
            step_id = step["id"]

            # Parse and add ingredients
            if ingredients:
                for line in ingredients.strip().split("\n"):
                    if not line.strip():
                        continue

                    parts = line.strip().split(None, 2)
                    amount = None
                    unit_name = None
                    food_name = line.strip()

                    if len(parts) >= 3:
                        try:
                            amount = float(parts[0])
                            unit_name = parts[1]
                            food_name = parts[2]
                        except ValueError:
                            pass
                    elif len(parts) == 2:
                        try:
                            amount = float(parts[0])
                            food_name = parts[1]
                        except ValueError:
                            pass

                    ing_data = {
                        "step": step_id,
                        "amount": amount,
                        "food": {"name": food_name},
                    }
                    if unit_name:
                        ing_data["unit"] = {"name": unit_name}

                    client.post("/api/ingredient/", json=ing_data)

        return {
            "success": True,
            "id": recipe_id,
            "name": name,
            "message": f"Recipe '{name}' created successfully",
        }


# Meal Planning Tools
@mcp.tool
def get_meal_types() -> dict:
    """
    Get available meal types from Tandoor.

    Returns:
        List of meal types with IDs and names
    """
    with get_client() as client:
        response = client.get("/api/meal-type/")
        response.raise_for_status()
        types = response.json()

        return {
            "count": len(types),
            "meal_types": [
                {"id": t["id"], "name": t["name"], "order": t.get("order", 0)}
                for t in types
            ]
        }


@mcp.tool
def get_meal_plans(
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    meal_type: Optional[int] = None,
) -> dict:
    """
    Get meal plans from Tandoor.

    Args:
        from_date: Start date (YYYY-MM-DD format)
        to_date: End date (YYYY-MM-DD format)
        meal_type: Filter by meal type ID

    Returns:
        List of meal plan entries
    """
    with get_client() as client:
        params = {}
        if from_date:
            params["from_date"] = format_date(from_date)
        if to_date:
            params["to_date"] = format_date(to_date)
        if meal_type:
            params["meal_type"] = meal_type

        response = client.get("/api/meal-plan/", params=params)
        response.raise_for_status()
        plans = response.json()

        return {
            "count": len(plans),
            "meal_plans": [
                {
                    "id": p["id"],
                    "date": p.get("from_date", "").split("T")[0] if p.get("from_date") else None,
                    "meal_type": p.get("meal_type", {}).get("name") if p.get("meal_type") else None,
                    "recipe": p.get("recipe", {}).get("name") if p.get("recipe") else None,
                    "recipe_id": p.get("recipe", {}).get("id") if p.get("recipe") else None,
                    "servings": p.get("servings"),
                    "note": p.get("note"),
                }
                for p in plans
            ]
        }


@mcp.tool
async def create_meal_plan(
    recipe: str,
    date: str,
    meal_type: int,
    servings: int = 4,
    note: Optional[str] = None,
) -> dict:
    """
    Add a recipe to the meal plan.

    Args:
        recipe: Recipe ID or name
        date: Date for the meal (YYYY-MM-DD format)
        meal_type: Meal type ID (use get_meal_types to see options)
        servings: Number of servings (default 4)
        note: Optional note

    Returns:
        Created meal plan entry
    """
    with get_client() as client:
        recipe_id = await resolve_recipe_id(client, recipe)
        if not recipe_id:
            return {"error": f"Recipe not found: {recipe}"}

        meal_data = {
            "recipe": recipe_id,
            "from_date": format_date(date),
            "meal_type": meal_type,
            "servings": str(servings),
            "note": note or "",
        }

        response = client.post("/api/meal-plan/", json=meal_data)
        response.raise_for_status()
        plan = response.json()

        return {
            "success": True,
            "id": plan["id"],
            "message": f"Added to meal plan for {date}",
        }


# Shopping List Tools
@mcp.tool
def get_shopping_list(checked: Optional[bool] = None) -> dict:
    """
    Get shopping list items.

    Args:
        checked: Filter by checked status (True, False, or None for all)

    Returns:
        List of shopping list items
    """
    with get_client() as client:
        params = {}
        if checked is not None:
            params["checked"] = str(checked).lower()

        response = client.get("/api/shopping-list-entry/", params=params)
        response.raise_for_status()
        items = response.json()

        return {
            "count": len(items),
            "items": [
                {
                    "id": i["id"],
                    "amount": i.get("amount"),
                    "unit": i.get("unit", {}).get("name") if i.get("unit") else None,
                    "food": i.get("food", {}).get("name") if i.get("food") else None,
                    "checked": i.get("checked", False),
                    "recipe": i.get("recipe_mealplan", {}).get("recipe_name") if i.get("recipe_mealplan") else None,
                }
                for i in items
            ]
        }


@mcp.tool
async def add_shopping_list_item(
    food: str,
    amount: Optional[float] = None,
    unit: Optional[str] = None,
) -> dict:
    """
    Add an item to the shopping list.

    Args:
        food: Food name or ID
        amount: Quantity
        unit: Unit name or ID

    Returns:
        Created shopping list entry
    """
    with get_client() as client:
        food_id = await resolve_food_id(client, food)

        item_data = {
            "amount": amount,
            "checked": False,
        }

        if food_id:
            item_data["food"] = {"id": food_id}
        else:
            # Create new food entry
            item_data["food"] = {"name": food}

        if unit:
            unit_id = await resolve_unit_id(client, unit)
            if unit_id:
                item_data["unit"] = {"id": unit_id}
            else:
                item_data["unit"] = {"name": unit}

        response = client.post("/api/shopping-list-entry/", json=item_data)
        response.raise_for_status()
        item = response.json()

        return {
            "success": True,
            "id": item["id"],
            "message": f"Added {food} to shopping list",
        }


@mcp.tool
def update_shopping_list_item(
    item_id: int,
    amount: Optional[float] = None,
    checked: Optional[bool] = None,
) -> dict:
    """
    Update a shopping list item.

    Args:
        item_id: Shopping list entry ID
        amount: New quantity
        checked: Mark as checked/unchecked

    Returns:
        Updated item info
    """
    with get_client() as client:
        update_data = {}
        if amount is not None:
            update_data["amount"] = amount
        if checked is not None:
            update_data["checked"] = checked

        response = client.patch(f"/api/shopping-list-entry/{item_id}/", json=update_data)
        response.raise_for_status()

        return {
            "success": True,
            "id": item_id,
            "message": "Shopping list item updated",
        }


@mcp.tool
def remove_shopping_list_item(item_id: int) -> dict:
    """
    Remove an item from the shopping list.

    Args:
        item_id: Shopping list entry ID to remove

    Returns:
        Confirmation message
    """
    with get_client() as client:
        response = client.delete(f"/api/shopping-list-entry/{item_id}/")
        response.raise_for_status()

        return {
            "success": True,
            "message": f"Removed item {item_id} from shopping list",
        }


# Lookup Tools
@mcp.tool
def get_keywords(query: Optional[str] = None, limit: int = 20) -> dict:
    """
    Search for keywords/tags in Tandoor.

    Args:
        query: Search text
        limit: Maximum results

    Returns:
        List of keywords
    """
    with get_client() as client:
        params = {"limit": limit}
        if query:
            params["query"] = query

        response = client.get("/api/keyword/", params=params)
        response.raise_for_status()
        keywords = response.json()

        return {
            "count": len(keywords),
            "keywords": [
                {"id": k["id"], "name": k["name"]}
                for k in keywords
            ]
        }


@mcp.tool
def get_foods(query: Optional[str] = None, limit: int = 20) -> dict:
    """
    Search for foods/ingredients in Tandoor.

    Args:
        query: Search text
        limit: Maximum results

    Returns:
        List of foods
    """
    with get_client() as client:
        params = {"limit": limit}
        if query:
            params["query"] = query

        response = client.get("/api/food/", params=params)
        response.raise_for_status()
        foods = response.json()

        return {
            "count": len(foods),
            "foods": [
                {"id": f["id"], "name": f["name"]}
                for f in foods
            ]
        }


@mcp.tool
def get_units(query: Optional[str] = None, limit: int = 20) -> dict:
    """
    Search for measurement units in Tandoor.

    Args:
        query: Search text
        limit: Maximum results

    Returns:
        List of units
    """
    with get_client() as client:
        params = {"limit": limit}
        if query:
            params["query"] = query

        response = client.get("/api/unit/", params=params)
        response.raise_for_status()
        units = response.json()

        return {
            "count": len(units),
            "units": [
                {"id": u["id"], "name": u["name"]}
                for u in units
            ]
        }


# Health check endpoint
@mcp.custom_route("/health", methods=["GET"])
async def health_check(request):
    from starlette.responses import JSONResponse
    return JSONResponse({"status": "healthy", "service": "tandoor-mcp"})


if __name__ == "__main__":
    mcp.run(transport="http", host="0.0.0.0", port=8000)
