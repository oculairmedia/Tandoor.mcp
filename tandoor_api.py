"""
Tandoor API client functions.

Business logic separated from MCP decorators for testability.
"""

import os
import httpx
from typing import Optional, Literal

# Configuration
TANDOOR_URL = os.environ.get("TANDOOR_URL", "http://web_recipes")
TANDOOR_PUBLIC_URL = os.environ.get("TANDOOR_PUBLIC_URL", "")  # e.g., https://recipes.oculair.ca
TANDOOR_API_TOKEN = os.environ.get("TANDOOR_API_TOKEN") or os.environ.get("TANDOOR_API_KEY")


def get_client() -> httpx.Client:
    """Create an HTTP client for Tandoor API."""
    if not TANDOOR_API_TOKEN:
        raise ValueError("TANDOOR_API_TOKEN or TANDOOR_API_KEY environment variable is required")

    return httpx.Client(
        base_url=TANDOOR_URL.rstrip("/"),
        headers={
            "Authorization": f"Bearer {TANDOOR_API_TOKEN}",
            "Content-Type": "application/json",
            "Host": "localhost",  # Required for Docker internal network calls
        },
        timeout=30.0,
    )


def format_date(date_str: str) -> str:
    """Ensure date has time component for Tandoor API."""
    if "T" not in date_str:
        return f"{date_str}T00:00:00"
    return date_str


def recipe_urls(recipe_id: int) -> dict:
    """Generate public URLs for a recipe."""
    urls = {}
    if TANDOOR_PUBLIC_URL:
        base = TANDOOR_PUBLIC_URL.rstrip('/')
        urls["url"] = f"{base}/recipe/{recipe_id}"
        urls["kitshn_url"] = f"https://x.kitshn.app/#{base}/recipe/{recipe_id}"
    return urls


def extract_results(data) -> list:
    """Extract results from paginated API response."""
    if isinstance(data, dict) and "results" in data:
        return data["results"]
    if isinstance(data, list):
        return data
    return []


def resolve_recipe_id(client: httpx.Client, recipe_ref: str) -> Optional[int]:
    """Resolve recipe name or ID to an ID."""
    if recipe_ref.isdigit():
        return int(recipe_ref)

    response = client.get("/api/recipe/", params={"query": recipe_ref})
    response.raise_for_status()
    recipes = extract_results(response.json())

    if recipes and len(recipes) > 0:
        return recipes[0]["id"]
    return None


def resolve_food_id(client: httpx.Client, food_ref: str) -> Optional[int]:
    """Resolve food name or ID to an ID."""
    if food_ref.isdigit():
        return int(food_ref)

    response = client.get("/api/food/", params={"query": food_ref})
    response.raise_for_status()
    foods = extract_results(response.json())

    if foods and len(foods) > 0:
        return foods[0]["id"]
    return None


def resolve_unit_id(client: httpx.Client, unit_ref: str) -> Optional[int]:
    """Resolve unit name or ID to an ID."""
    if unit_ref.isdigit():
        return int(unit_ref)

    response = client.get("/api/unit/", params={"query": unit_ref})
    response.raise_for_status()
    units = extract_results(response.json())

    if units and len(units) > 0:
        return units[0]["id"]
    return None


# =============================================================================
# Consolidated Tool: recipes
# =============================================================================
def recipes(
    operation: Literal["list", "get", "create", "import"] = "list",
    # For list operation
    query: Optional[str] = None,
    keywords: Optional[str] = None,
    foods: Optional[str] = None,
    rating: Optional[int] = None,
    limit: int = 10,
    # For get operation
    recipe_id: Optional[str] = None,
    # For create operation
    name: Optional[str] = None,
    description: Optional[str] = None,
    servings: int = 4,
    working_time: int = 0,
    waiting_time: int = 0,
    ingredients: Optional[str] = None,
    instructions: Optional[str] = None,
    # For import operation
    url: Optional[str] = None,
    urls: Optional[list] = None,
) -> dict:
    """
    Manage recipes in Tandoor.

    Operations:
    - list: Search recipes (use query, keywords, foods, rating, limit)
    - get: Get recipe details (use recipe_id)
    - create: Create new recipe (use name, description, servings, working_time, waiting_time, ingredients, instructions)
    - import: Import recipe(s) from URL (use url for single, urls for batch)
    """
    if operation == "list":
        return _list_recipes(query, keywords, foods, rating, limit)
    elif operation == "get":
        if not recipe_id:
            return {"error": "recipe_id is required for get operation"}
        return _get_recipe(recipe_id)
    elif operation == "import":
        if urls:
            return _import_recipes_batch(urls)
        elif url:
            return _import_recipe(url)
        else:
            return {"error": "url or urls is required for import operation"}
    elif operation == "create":
        if not name:
            return {"error": "name is required for create operation"}
        return _create_recipe(name, description, servings, working_time, waiting_time, ingredients, instructions)
    else:
        return {"error": f"Unknown operation: {operation}"}


def _list_recipes(
    query: Optional[str] = None,
    keywords: Optional[str] = None,
    foods: Optional[str] = None,
    rating: Optional[int] = None,
    limit: int = 10,
) -> dict:
    """Search for recipes in Tandoor."""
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
        data = response.json()
        recipes = extract_results(data)
        total_count = data.get("count", len(recipes)) if isinstance(data, dict) else len(recipes)

        return {
            "total": total_count,
            "returned": len(recipes),
            "recipes": [
                {
                    "id": r["id"],
                    "name": r["name"],
                    **recipe_urls(r["id"]),
                    "rating": r.get("rating"),
                    "keywords": [k.get("label") or k.get("name") for k in r.get("keywords", [])],
                }
                for r in recipes
            ],
        }


def _get_recipe(recipe_ref: str) -> dict:
    """Get complete details for a specific recipe."""
    with get_client() as client:
        recipe_id = resolve_recipe_id(client, recipe_ref)
        if not recipe_id:
            return {"error": f"Recipe not found: {recipe_ref}"}

        response = client.get(f"/api/recipe/{recipe_id}/")
        response.raise_for_status()
        r = response.json()

        ingredients = []
        for step in r.get("steps", []):
            for ing in step.get("ingredients", []):
                ingredients.append(
                    {
                        "amount": ing.get("amount"),
                        "unit": ing.get("unit", {}).get("name") if ing.get("unit") else None,
                        "food": ing.get("food", {}).get("name") if ing.get("food") else None,
                        "note": ing.get("note"),
                    }
                )

        return {
            "id": r["id"],
            "name": r["name"],
            **recipe_urls(r["id"]),
            "description": r.get("description"),
            "servings": r.get("servings"),
            "servings_text": r.get("servings_text"),
            "working_time": r.get("working_time"),
            "waiting_time": r.get("waiting_time"),
            "rating": r.get("rating"),
            "keywords": [k.get("label") or k.get("name") for k in r.get("keywords", [])],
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


def _create_recipe(
    name: str,
    description: Optional[str] = None,
    servings: int = 4,
    working_time: int = 0,
    waiting_time: int = 0,
    ingredients: Optional[str] = None,
    instructions: Optional[str] = None,
) -> dict:
    """Create a new recipe in Tandoor."""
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


def _validate_source_url(source_url: str) -> tuple[bool, str]:
    """
    Validate that a source URL is accessible and returns valid content.
    Returns (is_valid, error_message).
    """
    try:
        # Check if the URL is accessible
        response = httpx.head(
            source_url,
            timeout=15.0,
            follow_redirects=True,
            headers={"User-Agent": "Mozilla/5.0 (compatible; TandoorRecipes/1.0)"}
        )

        # Accept 200 OK, also try GET if HEAD returns method not allowed
        if response.status_code == 405:
            response = httpx.get(
                source_url,
                timeout=15.0,
                follow_redirects=True,
                headers={"User-Agent": "Mozilla/5.0 (compatible; TandoorRecipes/1.0)"}
            )

        if response.status_code == 404:
            return False, "Source URL not found (404)"
        elif response.status_code >= 400:
            return False, f"Source URL returned error ({response.status_code})"

        return True, ""
    except httpx.TimeoutException:
        return False, "Source URL timed out"
    except httpx.RequestError as e:
        return False, f"Could not reach source URL: {str(e)}"


def _validate_recipe_data(data: dict, source_url: str) -> tuple[bool, str]:
    """
    Validate that scraped recipe data contains meaningful content.
    Returns (is_valid, error_message).
    """
    recipe_data = data.get("recipe", {})

    # Check for name
    name = recipe_data.get("name", "").strip()
    if not name:
        return False, "No recipe name found on page"

    # Check for steps/instructions
    steps = recipe_data.get("steps", [])

    # Count total instruction length
    total_instruction_length = 0
    for step in steps:
        instruction = step.get("instruction", "").strip()
        total_instruction_length += len(instruction)

    # Count total ingredients
    total_ingredients = 0
    for step in steps:
        ingredients = step.get("ingredients", [])
        total_ingredients += len(ingredients)

    # Require meaningful content:
    # - At least 100 characters of instructions OR at least 3 ingredients
    has_meaningful_instructions = total_instruction_length >= 100
    has_meaningful_ingredients = total_ingredients >= 3

    if not has_meaningful_instructions and not has_meaningful_ingredients:
        return False, f"Insufficient recipe content (only {total_instruction_length} chars of instructions and {total_ingredients} ingredients)"

    # Warn if missing one or the other but still allow
    # A recipe should ideally have both, but some valid recipes might be ingredient-only (e.g., smoothies)
    # or instruction-heavy with implied ingredients

    return True, ""


def _import_recipe(source_url: str) -> dict:
    """Import a recipe from a URL."""
    # Step 1: Validate the source URL is accessible
    url_valid, url_error = _validate_source_url(source_url)
    if not url_valid:
        return {"success": False, "url": source_url, "error": url_error}

    with get_client() as client:
        # Scrape recipe from URL
        response = client.post("/api/recipe-from-source/", json={"url": source_url}, timeout=60.0)
        response.raise_for_status()
        data = response.json()

        if data.get("error"):
            return {"success": False, "url": source_url, "error": data.get("msg", "Import failed")}

        # Check if already imported
        if data.get("recipe_id"):
            return {
                "success": True,
                "id": data["recipe_id"],
                "name": data["recipe"]["name"],
                "url": recipe_urls(data["recipe_id"]).get("url"),
                "message": "Recipe already exists",
                "duplicate": True,
            }

        # Step 2: Validate the scraped recipe data has meaningful content
        data_valid, data_error = _validate_recipe_data(data, source_url)
        if not data_valid:
            return {"success": False, "url": source_url, "error": data_error}

        # Create the recipe from scraped data
        recipe_data = data["recipe"]

        # Ensure required fields have values
        if not recipe_data.get("name"):
            # Try to extract name from URL as fallback
            from urllib.parse import urlparse
            path = urlparse(source_url).path.strip("/").split("/")[-1]
            recipe_data["name"] = path.replace("-", " ").replace("_", " ").title() or "Imported Recipe"

        if not recipe_data.get("servings"):
            recipe_data["servings"] = 4
            recipe_data["servings_text"] = "4 servings"

        create_response = client.post("/api/recipe/", json=recipe_data)
        create_response.raise_for_status()
        created = create_response.json()
        recipe_id = created["id"]

        # Download and upload recipe image if available
        image_uploaded = False
        image_url = recipe_data.get("image_url")

        # If no main image, try to find best from images array
        if not image_url and data.get("images"):
            import re
            images = data["images"]

            # Find largest image or one without size suffix
            best_image = None
            best_size = 0

            for img in images:
                # Check for WordPress-style size suffix (e.g., -160x160.jpg)
                size_match = re.search(r'-(\d+)x(\d+)\.[a-z]+$', img, re.I)
                if size_match:
                    size = int(size_match.group(1)) * int(size_match.group(2))
                    if size > best_size:
                        best_size = size
                        # Try to get full resolution by removing size suffix
                        full_res = re.sub(r'-\d+x\d+(\.[a-z]+)$', r'\1', img, flags=re.I)
                        best_image = full_res
                else:
                    # No size suffix - likely full resolution
                    best_image = img
                    break

            image_url = best_image or images[0]

        if image_url:
            try:
                # Download image from source (with User-Agent to avoid bot blocking)
                img_response = httpx.get(
                    image_url,
                    timeout=30.0,
                    follow_redirects=True,
                    headers={"User-Agent": "Mozilla/5.0 (compatible; TandoorRecipes/1.0)"}
                )
                img_response.raise_for_status()

                # Determine filename and content type
                content_type = img_response.headers.get("content-type", "image/jpeg")
                ext = "jpg"
                if "png" in content_type:
                    ext = "png"
                elif "webp" in content_type:
                    ext = "webp"
                elif "gif" in content_type:
                    ext = "gif"

                # Upload to Tandoor (use separate client without Content-Type for multipart)
                files = {"image": (f"recipe.{ext}", img_response.content, content_type)}
                upload_response = httpx.put(
                    f"{TANDOOR_URL.rstrip('/')}/api/recipe/{recipe_id}/image/",
                    files=files,
                    headers={
                        "Authorization": f"Bearer {TANDOOR_API_TOKEN}",
                        "Host": "localhost",
                    },
                    timeout=30.0,
                )
                if upload_response.status_code == 200:
                    image_uploaded = True
            except Exception as e:
                # Image upload failed, but recipe was created - store error for debugging
                image_error = str(e)

        result = {
            "success": True,
            "id": recipe_id,
            "name": created["name"],
            **recipe_urls(recipe_id),
            "image_uploaded": image_uploaded,
            "message": f"Recipe '{created['name']}' imported successfully",
        }
        if not image_uploaded and 'image_error' in locals():
            result["image_error"] = image_error
        return result


def _import_recipes_batch(source_urls: list) -> dict:
    """Import multiple recipes from URLs."""
    results = []
    success_count = 0
    error_count = 0

    for url in source_urls:
        try:
            result = _import_recipe(url)
            results.append(result)
            if result.get("success"):
                success_count += 1
            else:
                error_count += 1
        except Exception as e:
            results.append({"success": False, "url": url, "error": str(e)})
            error_count += 1

    return {
        "total": len(source_urls),
        "success": success_count,
        "errors": error_count,
        "results": results,
    }


# =============================================================================
# Consolidated Tool: meal_plan
# =============================================================================
def meal_plan(
    operation: Literal["types", "list", "create", "create_type"] = "list",
    # For list operation
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    meal_type: Optional[int] = None,
    # For create operation
    recipe: Optional[str] = None,
    date: Optional[str] = None,
    servings: int = 4,
    note: Optional[str] = None,
    # For create_type operation
    type_name: Optional[str] = None,
    type_order: int = 0,
) -> dict:
    """
    Manage meal plans in Tandoor.

    Operations:
    - types: Get available meal types
    - list: Get meal plans (use from_date, to_date, meal_type to filter)
    - create: Add recipe to meal plan (use recipe, date, meal_type, servings, note)
    - create_type: Create a new meal type (use type_name, type_order)
    """
    if operation == "types":
        return _get_meal_types()
    elif operation == "list":
        return _get_meal_plans(from_date, to_date, meal_type)
    elif operation == "create":
        if not recipe or not date or not meal_type:
            return {"error": "recipe, date, and meal_type are required for create operation"}
        return _create_meal_plan(recipe, date, meal_type, servings, note)
    elif operation == "create_type":
        if not type_name:
            return {"error": "type_name is required for create_type operation"}
        return _create_meal_type(type_name, type_order)
    else:
        return {"error": f"Unknown operation: {operation}"}


def _get_meal_types() -> dict:
    """Get available meal types from Tandoor."""
    with get_client() as client:
        response = client.get("/api/meal-type/")
        response.raise_for_status()
        data = response.json()
        types = extract_results(data)
        total = data.get("count", len(types)) if isinstance(data, dict) else len(types)

        return {
            "total": total,
            "returned": len(types),
            "meal_types": [
                {"id": t["id"], "name": t["name"], "order": t.get("order", 0)} for t in types
            ],
        }


def _create_meal_type(name: str, order: int = 0) -> dict:
    """Create a new meal type in Tandoor."""
    with get_client() as client:
        type_data = {
            "name": name,
            "order": order,
        }

        response = client.post("/api/meal-type/", json=type_data)
        response.raise_for_status()
        meal_type = response.json()

        return {
            "success": True,
            "id": meal_type["id"],
            "name": meal_type["name"],
            "order": meal_type.get("order", 0),
            "message": f"Meal type '{name}' created successfully",
        }


def _get_meal_plans(
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    meal_type: Optional[int] = None,
) -> dict:
    """Get meal plans from Tandoor."""
    with get_client() as client:
        params = {}
        if from_date:
            # Query params need simple YYYY-MM-DD format (no time component)
            params["from_date"] = from_date.split("T")[0]
        if to_date:
            params["to_date"] = to_date.split("T")[0]
        if meal_type:
            params["meal_type"] = meal_type

        response = client.get("/api/meal-plan/", params=params)
        response.raise_for_status()
        data = response.json()
        plans = extract_results(data)
        total = data.get("count", len(plans)) if isinstance(data, dict) else len(plans)

        return {
            "total": total,
            "returned": len(plans),
            "meal_plans": [
                {
                    "id": p["id"],
                    "date": p.get("from_date", "").split("T")[0] if p.get("from_date") else None,
                    "meal_type": (
                        p.get("meal_type", {}).get("name") if p.get("meal_type") else None
                    ),
                    "recipe": p.get("recipe", {}).get("name") if p.get("recipe") else None,
                    "recipe_id": p.get("recipe", {}).get("id") if p.get("recipe") else None,
                    "servings": p.get("servings"),
                    "note": p.get("note"),
                }
                for p in plans
            ],
        }


def _create_meal_plan(
    recipe: str,
    date: str,
    meal_type: int,
    servings: int = 4,
    note: Optional[str] = None,
) -> dict:
    """Add a recipe to the meal plan."""
    with get_client() as client:
        recipe_id = resolve_recipe_id(client, recipe)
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


# =============================================================================
# Consolidated Tool: shopping_list
# =============================================================================
def shopping_list(
    operation: Literal["list", "add", "update", "remove"] = "list",
    # For list operation
    checked: Optional[bool] = None,
    # For add operation
    food: Optional[str] = None,
    amount: Optional[float] = None,
    unit: Optional[str] = None,
    # For update/remove operations
    item_id: Optional[int] = None,
) -> dict:
    """
    Manage shopping list in Tandoor.

    Operations:
    - list: Get shopping list items (use checked to filter)
    - add: Add item to list (use food, amount, unit)
    - update: Update item (use item_id, amount, checked)
    - remove: Remove item (use item_id)
    """
    if operation == "list":
        return _get_shopping_list(checked)
    elif operation == "add":
        if not food:
            return {"error": "food is required for add operation"}
        return _add_shopping_list_item(food, amount, unit)
    elif operation == "update":
        if not item_id:
            return {"error": "item_id is required for update operation"}
        return _update_shopping_list_item(item_id, amount, checked)
    elif operation == "remove":
        if not item_id:
            return {"error": "item_id is required for remove operation"}
        return _remove_shopping_list_item(item_id)
    else:
        return {"error": f"Unknown operation: {operation}"}


def _get_shopping_list(checked: Optional[bool] = None) -> dict:
    """Get shopping list items."""
    with get_client() as client:
        params = {}
        if checked is not None:
            params["checked"] = str(checked).lower()

        response = client.get("/api/shopping-list-entry/", params=params)
        response.raise_for_status()
        data = response.json()
        items = extract_results(data)
        total = data.get("count", len(items)) if isinstance(data, dict) else len(items)

        return {
            "total": total,
            "returned": len(items),
            "items": [
                {
                    "id": i["id"],
                    "amount": i.get("amount"),
                    "unit": i.get("unit", {}).get("name") if i.get("unit") else None,
                    "food": i.get("food", {}).get("name") if i.get("food") else None,
                    "checked": i.get("checked", False),
                    "recipe": (
                        i.get("recipe_mealplan", {}).get("recipe_name")
                        if i.get("recipe_mealplan")
                        else None
                    ),
                }
                for i in items
            ],
        }


def _add_shopping_list_item(
    food: str,
    amount: Optional[float] = None,
    unit: Optional[str] = None,
) -> dict:
    """Add an item to the shopping list."""
    with get_client() as client:
        food_id = resolve_food_id(client, food)

        item_data = {
            "amount": amount,
            "checked": False,
        }

        if food_id:
            item_data["food"] = {"id": food_id}
        else:
            item_data["food"] = {"name": food}

        if unit:
            unit_id = resolve_unit_id(client, unit)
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


def _update_shopping_list_item(
    item_id: int,
    amount: Optional[float] = None,
    checked: Optional[bool] = None,
) -> dict:
    """Update a shopping list item."""
    update_data = {}
    if amount is not None:
        update_data["amount"] = amount
    if checked is not None:
        update_data["checked"] = checked

    if not update_data:
        return {"error": "No update fields provided (need amount or checked)"}

    with get_client() as client:
        response = client.patch(f"/api/shopping-list-entry/{item_id}/", json=update_data)
        response.raise_for_status()

        return {
            "success": True,
            "id": item_id,
            "message": "Shopping list item updated",
        }


def _remove_shopping_list_item(item_id: int) -> dict:
    """Remove an item from the shopping list."""
    with get_client() as client:
        response = client.delete(f"/api/shopping-list-entry/{item_id}/")
        response.raise_for_status()

        return {
            "success": True,
            "message": f"Removed item {item_id} from shopping list",
        }


# =============================================================================
# Consolidated Tool: lookup
# =============================================================================
def lookup(
    type: Literal["keywords", "foods", "units"],
    query: Optional[str] = None,
    limit: int = 20,
) -> dict:
    """
    Look up reference data in Tandoor.

    Types:
    - keywords: Search recipe keywords/tags
    - foods: Search food ingredients
    - units: Search measurement units
    """
    with get_client() as client:
        params = {"limit": limit}
        if query:
            params["query"] = query

        if type == "keywords":
            response = client.get("/api/keyword/", params=params)
            response.raise_for_status()
            data = response.json()
            items = extract_results(data)
            total = data.get("count", len(items)) if isinstance(data, dict) else len(items)
            return {
                "total": total,
                "returned": len(items),
                "keywords": [{"id": k["id"], "name": k.get("label") or k.get("name")} for k in items],
            }
        elif type == "foods":
            response = client.get("/api/food/", params=params)
            response.raise_for_status()
            data = response.json()
            items = extract_results(data)
            total = data.get("count", len(items)) if isinstance(data, dict) else len(items)
            return {
                "total": total,
                "returned": len(items),
                "foods": [{"id": f["id"], "name": f["name"]} for f in items],
            }
        elif type == "units":
            response = client.get("/api/unit/", params=params)
            response.raise_for_status()
            data = response.json()
            items = extract_results(data)
            total = data.get("count", len(items)) if isinstance(data, dict) else len(items)
            return {
                "total": total,
                "returned": len(items),
                "units": [{"id": u["id"], "name": u["name"]} for u in items],
            }
        else:
            return {"error": f"Unknown type: {type}"}
