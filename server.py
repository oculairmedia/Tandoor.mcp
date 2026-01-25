#!/usr/bin/env python3
"""
Tandoor MCP Server - FastMCP implementation with HTTP transport.

A Model Context Protocol server for interacting with Tandoor Recipe Manager.
Provides 4 consolidated tools for recipe management, meal planning, shopping lists, and lookups.
"""

from typing import Optional, Literal
from fastmcp import FastMCP

from tandoor_api import (
    recipes as _recipes,
    meal_plan as _meal_plan,
    shopping_list as _shopping_list,
    lookup as _lookup,
)

# Initialize FastMCP server with stateless HTTP for load balancing compatibility
mcp = FastMCP("Tandoor Recipes", stateless_http=True)


@mcp.tool
def tandoor_recipes(
    operation: Literal["list", "get", "create", "import"] = "list",
    query: Optional[str] = None,
    keywords: Optional[str] = None,
    foods: Optional[str] = None,
    rating: Optional[int] = None,
    limit: int = 10,
    recipe_id: Optional[str] = None,
    name: Optional[str] = None,
    description: Optional[str] = None,
    servings: int = 4,
    working_time: int = 0,
    waiting_time: int = 0,
    ingredients: Optional[str] = None,
    instructions: Optional[str] = None,
    url: Optional[str] = None,
    urls: Optional[list] = None,
) -> dict:
    """
    Manage recipes in Tandoor Recipe Manager.

    Operations:
    - list: Search recipes (use query, keywords, foods, rating, limit)
    - get: Get recipe details (use recipe_id)
    - create: Create new recipe (use name, description, servings, working_time, waiting_time, ingredients, instructions)
    - import: Import recipe(s) from URL (use url for single, urls for batch)

    Args:
        operation: The operation to perform (list, get, create, import)
        query: Search text for recipe names (list)
        keywords: Comma-separated keyword IDs to filter by (list)
        foods: Comma-separated food IDs to filter by (list)
        rating: Minimum rating 1-5 (list)
        limit: Maximum results (list, default 10)
        recipe_id: Recipe ID or name (get)
        name: Recipe name (create)
        description: Recipe description (create)
        servings: Number of servings (create, default 4)
        working_time: Active prep time in minutes (create)
        waiting_time: Passive time in minutes (create)
        ingredients: Ingredients, one per line as "amount unit food" (create)
        instructions: Step-by-step instructions (create)
        url: URL to import recipe from (import)
        urls: List of URLs to batch import recipes (import)

    Returns:
        Recipe data or operation result
    """
    return _recipes(
        operation=operation,
        query=query,
        keywords=keywords,
        foods=foods,
        rating=rating,
        limit=limit,
        recipe_id=recipe_id,
        name=name,
        description=description,
        servings=servings,
        working_time=working_time,
        waiting_time=waiting_time,
        ingredients=ingredients,
        instructions=instructions,
        url=url,
        urls=urls,
    )


@mcp.tool
def tandoor_meal_plan(
    operation: Literal["types", "list", "create", "create_type"] = "list",
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    meal_type: Optional[int] = None,
    recipe: Optional[str] = None,
    date: Optional[str] = None,
    servings: int = 4,
    note: Optional[str] = None,
    type_name: Optional[str] = None,
    type_order: int = 0,
) -> dict:
    """
    Manage meal plans in Tandoor Recipe Manager.

    Operations:
    - types: Get available meal types (Breakfast, Lunch, Dinner, etc.)
    - list: Get meal plans (use from_date, to_date, meal_type to filter)
    - create: Add recipe to meal plan (use recipe, date, meal_type, servings, note)
    - create_type: Create a new meal type (use type_name, type_order)

    Args:
        operation: The operation to perform (types, list, create, create_type)
        from_date: Start date YYYY-MM-DD (list)
        to_date: End date YYYY-MM-DD (list)
        meal_type: Meal type ID to filter or assign (list, create)
        recipe: Recipe ID or name (create)
        date: Date for meal YYYY-MM-DD (create)
        servings: Number of servings (create, default 4)
        note: Optional note (create)
        type_name: Name for new meal type (create_type)
        type_order: Display order for new meal type (create_type, default 0)

    Returns:
        Meal types, meal plans, or operation result
    """
    return _meal_plan(
        operation=operation,
        from_date=from_date,
        to_date=to_date,
        meal_type=meal_type,
        recipe=recipe,
        date=date,
        servings=servings,
        note=note,
        type_name=type_name,
        type_order=type_order,
    )


@mcp.tool
def tandoor_shopping_list(
    operation: Literal["list", "add", "update", "remove"] = "list",
    checked: Optional[bool] = None,
    food: Optional[str] = None,
    amount: Optional[float] = None,
    unit: Optional[str] = None,
    item_id: Optional[int] = None,
) -> dict:
    """
    Manage shopping list in Tandoor Recipe Manager.

    Operations:
    - list: Get shopping list items (use checked to filter)
    - add: Add item to list (use food, amount, unit)
    - update: Update item (use item_id, amount, checked)
    - remove: Remove item (use item_id)

    Args:
        operation: The operation to perform (list, add, update, remove)
        checked: Filter by checked status (list) or set checked status (update)
        food: Food name or ID (add)
        amount: Quantity (add, update)
        unit: Unit name or ID (add)
        item_id: Shopping list entry ID (update, remove)

    Returns:
        Shopping list items or operation result
    """
    return _shopping_list(
        operation=operation,
        checked=checked,
        food=food,
        amount=amount,
        unit=unit,
        item_id=item_id,
    )


@mcp.tool
def tandoor_lookup(
    type: Literal["keywords", "foods", "units"],
    query: Optional[str] = None,
    limit: int = 20,
) -> dict:
    """
    Look up reference data in Tandoor Recipe Manager.

    Types:
    - keywords: Search recipe keywords/tags
    - foods: Search food ingredients
    - units: Search measurement units

    Args:
        type: The type of data to look up (keywords, foods, units)
        query: Search text to filter results
        limit: Maximum results (default 20)

    Returns:
        List of matching items with id and name
    """
    return _lookup(type=type, query=query, limit=limit)


# Health check endpoint
@mcp.custom_route("/health", methods=["GET"])
async def health_check(request):
    from starlette.responses import JSONResponse

    return JSONResponse({"status": "healthy", "service": "tandoor-mcp"})


if __name__ == "__main__":
    mcp.run(transport="http", host="0.0.0.0", port=8000)
