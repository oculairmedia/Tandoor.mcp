#!/usr/bin/env python3
"""
Tandoor MCP Server - FastMCP implementation with HTTP transport.

A Model Context Protocol server for interacting with Tandoor Recipe Manager.
Provides tools for recipe management, meal planning, and shopping lists.
"""

from typing import Optional
from fastmcp import FastMCP

from tandoor_api import (
    get_recipes as _get_recipes,
    get_recipe_details as _get_recipe_details,
    create_recipe as _create_recipe,
    get_meal_types as _get_meal_types,
    get_meal_plans as _get_meal_plans,
    create_meal_plan as _create_meal_plan,
    get_shopping_list as _get_shopping_list,
    add_shopping_list_item as _add_shopping_list_item,
    update_shopping_list_item as _update_shopping_list_item,
    remove_shopping_list_item as _remove_shopping_list_item,
    get_keywords as _get_keywords,
    get_foods as _get_foods,
    get_units as _get_units,
)

# Initialize FastMCP server with stateless HTTP for load balancing compatibility
mcp = FastMCP("Tandoor Recipes", stateless_http=True)


# Recipe Management Tools
@mcp.tool
def get_recipes(
    query: Optional[str] = None,
    keywords: Optional[str] = None,
    foods: Optional[str] = None,
    rating: Optional[int] = None,
    limit: int = 10,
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
    return _get_recipes(query=query, keywords=keywords, foods=foods, rating=rating, limit=limit)


@mcp.tool
def get_recipe_details(recipe: str) -> dict:
    """
    Get complete details for a specific recipe.

    Args:
        recipe: Recipe ID or name to look up

    Returns:
        Full recipe details including ingredients and instructions
    """
    return _get_recipe_details(recipe)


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
    return _create_recipe(
        name=name,
        description=description,
        servings=servings,
        working_time=working_time,
        waiting_time=waiting_time,
        ingredients=ingredients,
        instructions=instructions,
    )


# Meal Planning Tools
@mcp.tool
def get_meal_types() -> dict:
    """
    Get available meal types from Tandoor.

    Returns:
        List of meal types with IDs and names
    """
    return _get_meal_types()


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
    return _get_meal_plans(from_date=from_date, to_date=to_date, meal_type=meal_type)


@mcp.tool
def create_meal_plan(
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
    return _create_meal_plan(
        recipe=recipe, date=date, meal_type=meal_type, servings=servings, note=note
    )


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
    return _get_shopping_list(checked=checked)


@mcp.tool
def add_shopping_list_item(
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
    return _add_shopping_list_item(food=food, amount=amount, unit=unit)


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
    return _update_shopping_list_item(item_id=item_id, amount=amount, checked=checked)


@mcp.tool
def remove_shopping_list_item(item_id: int) -> dict:
    """
    Remove an item from the shopping list.

    Args:
        item_id: Shopping list entry ID to remove

    Returns:
        Confirmation message
    """
    return _remove_shopping_list_item(item_id=item_id)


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
    return _get_keywords(query=query, limit=limit)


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
    return _get_foods(query=query, limit=limit)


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
    return _get_units(query=query, limit=limit)


# Health check endpoint
@mcp.custom_route("/health", methods=["GET"])
async def health_check(request):
    from starlette.responses import JSONResponse

    return JSONResponse({"status": "healthy", "service": "tandoor-mcp"})


if __name__ == "__main__":
    mcp.run(transport="http", host="0.0.0.0", port=8000)
