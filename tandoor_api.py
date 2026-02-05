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
    operation: Literal["list", "get", "create", "import", "history", "log", "suggest"] = "list",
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
    # For history operation
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    # For log operation (single or bulk)
    log_rating: Optional[int] = None,
    comment: Optional[str] = None,
    logs: Optional[list] = None,  # Bulk log: [{"recipe_id": "1", "servings": 4, "rating": 5, "comment": "..."}]
    # For suggest operation
    mode: Optional[str] = None,
    min_match: Optional[float] = None,
) -> dict:
    """
    Manage recipes in Tandoor.

    Operations:
    - list: Search recipes (use query, keywords, foods, rating, limit)
    - get: Get recipe details (use recipe_id)
    - create: Create new recipe (use name, description, servings, working_time, waiting_time, ingredients, instructions)
    - import: Import recipe(s) from URL (use url for single, urls for batch)
    - history: Get cooking history (use recipe_id, from_date, to_date, limit)
    - log: Log a cooked recipe (use recipe_id, servings, log_rating, comment) or bulk (use logs list)
    - suggest: Suggest recipes based on pantry (use mode, min_match, limit, keywords)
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
    elif operation == "history":
        return _get_cook_history(recipe_id, from_date, to_date, limit)
    elif operation == "log":
        if logs:
            return _log_cooked_recipes_bulk(logs)
        if not recipe_id:
            return {"error": "recipe_id is required for log operation"}
        return _log_cooked_recipe(recipe_id, servings, log_rating, comment)
    elif operation == "suggest":
        return _suggest_recipes(mode, min_match, limit, keywords)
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


def _get_cook_history(
    recipe_id: Optional[str] = None,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    limit: int = 50,
) -> dict:
    """Get cooking history from cook log."""
    from datetime import datetime

    with get_client() as client:
        params = {}
        if recipe_id:
            resolved_id = resolve_recipe_id(client, recipe_id)
            if resolved_id:
                params["recipe"] = resolved_id

        response = client.get("/api/cook-log/", params=params)
        response.raise_for_status()
        data = response.json()
        logs = extract_results(data)

        # Client-side date filtering (API doesn't support date params)
        if from_date or to_date:
            filtered_logs = []
            for log in logs:
                log_date = log.get("created_at", "")[:10]  # YYYY-MM-DD
                if from_date and log_date < from_date:
                    continue
                if to_date and log_date > to_date:
                    continue
                filtered_logs.append(log)
            logs = filtered_logs

        # Apply limit
        logs = logs[:limit]

        return {
            "total": len(logs),
            "cook_logs": [
                {
                    "id": log["id"],
                    "recipe_id": log.get("recipe"),
                    "recipe_name": log.get("recipe_name", ""),
                    "created_at": log.get("created_at"),
                    "servings": log.get("servings"),
                    "rating": log.get("rating"),
                    "comment": log.get("comment"),
                }
                for log in logs
            ],
        }


def _log_cooked_recipe(
    recipe_id: str,
    servings: int = 4,
    rating: Optional[int] = None,
    comment: Optional[str] = None,
) -> dict:
    """Log a cooked recipe to the cook log."""
    with get_client() as client:
        resolved_id = resolve_recipe_id(client, recipe_id)
        if not resolved_id:
            return {"error": f"Recipe not found: {recipe_id}"}

        log_data = {
            "recipe": resolved_id,
            "servings": servings,
        }
        if rating is not None:
            if rating < 1 or rating > 5:
                return {"error": "Rating must be between 1 and 5"}
            log_data["rating"] = rating
        if comment:
            log_data["comment"] = comment

        response = client.post("/api/cook-log/", json=log_data)
        response.raise_for_status()
        log = response.json()

        return {
            "success": True,
            "id": log["id"],
            "recipe_id": resolved_id,
            "created_at": log.get("created_at"),
            "message": f"Logged cooking of recipe {resolved_id}",
        }


def _log_cooked_recipes_bulk(logs: list) -> dict:
    """Bulk log multiple cooked recipes."""
    if not logs:
        return {"error": "logs list is required and cannot be empty"}

    with get_client() as client:
        results = []
        errors = []

        for i, log_entry in enumerate(logs):
            recipe_id = log_entry.get("recipe_id")
            if not recipe_id:
                errors.append({"index": i, "error": "recipe_id is required"})
                continue

            resolved_id = resolve_recipe_id(client, str(recipe_id))
            if not resolved_id:
                errors.append({"index": i, "error": f"Recipe not found: {recipe_id}"})
                continue

            log_data = {
                "recipe": resolved_id,
                "servings": log_entry.get("servings", 4),
            }

            rating = log_entry.get("rating")
            if rating is not None:
                if rating < 1 or rating > 5:
                    errors.append({"index": i, "error": "Rating must be between 1 and 5"})
                    continue
                log_data["rating"] = rating

            comment = log_entry.get("comment")
            if comment:
                log_data["comment"] = comment

            try:
                response = client.post("/api/cook-log/", json=log_data)
                response.raise_for_status()
                log = response.json()
                results.append({
                    "id": log["id"],
                    "recipe_id": resolved_id,
                    "created_at": log.get("created_at"),
                })
            except Exception as e:
                errors.append({"index": i, "recipe_id": recipe_id, "error": str(e)})

        return {
            "success": len(errors) == 0,
            "logged_count": len(results),
            "logs": results,
            "errors": errors if errors else None,
        }


def _suggest_recipes(
    mode: Optional[str] = None,
    min_match: Optional[float] = None,
    limit: int = 10,
    keywords: Optional[str] = None,
) -> dict:
    """Suggest recipes based on pantry inventory."""
    mode = mode or "best-match"
    min_match = min_match if min_match is not None else (1.0 if mode == "full-match" else 0.5)

    with get_client() as client:
        # Step 1: Get all on-hand foods
        response = client.get("/api/food/", params={"food_onhand": "true", "limit": 500})
        response.raise_for_status()
        on_hand_foods = extract_results(response.json())
        on_hand_ids = {f["id"] for f in on_hand_foods}

        if not on_hand_ids:
            return {
                "suggestions": [],
                "message": "No foods marked as on-hand. Use tandoor_lookup with type='pantry' to update inventory.",
            }

        # Step 2: Get candidate recipes
        recipe_params = {"limit": 100}
        if keywords:
            recipe_params["keywords"] = keywords

        response = client.get("/api/recipe/", params=recipe_params)
        response.raise_for_status()
        candidate_recipes = extract_results(response.json())

        # Step 3: Score each recipe by ingredient match
        suggestions = []
        for recipe in candidate_recipes:
            # Get full recipe details to check ingredients
            detail_response = client.get(f"/api/recipe/{recipe['id']}/")
            if detail_response.status_code != 200:
                continue
            detail = detail_response.json()

            # Extract all food IDs from ingredients
            ingredient_food_ids = []
            ingredient_names = []
            for step in detail.get("steps", []):
                for ing in step.get("ingredients", []):
                    food = ing.get("food")
                    if food:
                        ingredient_food_ids.append(food.get("id"))
                        ingredient_names.append(food.get("name", ""))

            if not ingredient_food_ids:
                continue

            # Calculate match
            on_hand_count = sum(1 for fid in ingredient_food_ids if fid in on_hand_ids)
            total = len(ingredient_food_ids)
            match_percent = on_hand_count / total

            # Filter by mode/threshold
            if mode == "full-match" and match_percent < 1.0:
                continue
            if match_percent < min_match:
                continue

            # Build on_hand and missing lists
            on_hand_names = [name for fid, name in zip(ingredient_food_ids, ingredient_names) if fid in on_hand_ids]
            missing_names = [name for fid, name in zip(ingredient_food_ids, ingredient_names) if fid not in on_hand_ids]

            suggestions.append({
                "recipe_id": recipe["id"],
                "recipe_name": recipe["name"],
                **recipe_urls(recipe["id"]),
                "match_percent": round(match_percent, 2),
                "on_hand_count": on_hand_count,
                "total_ingredients": total,
                "on_hand": on_hand_names,
                "missing": missing_names,
            })

        # Step 4: Sort by match percent descending
        suggestions.sort(key=lambda x: -x["match_percent"])

        return {
            "total": len(suggestions),
            "suggestions": suggestions[:limit],
            "on_hand_foods_count": len(on_hand_ids),
        }


# =============================================================================
# Consolidated Tool: meal_plan
# =============================================================================
def meal_plan(
    operation: Literal["types", "list", "create", "create_type", "delete"] = "list",
    # For list operation
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    meal_type: Optional[int] = None,
    # For create operation (single or bulk)
    recipe: Optional[str] = None,
    date: Optional[str] = None,
    servings: int = 4,
    note: Optional[str] = None,
    meals: Optional[list] = None,  # Bulk create: [{"recipe": "...", "date": "...", "meal_type": 1, "servings": 4}]
    # For create_type operation
    type_name: Optional[str] = None,
    type_order: int = 0,
    # For delete operation (single or bulk)
    meal_plan_id: Optional[int] = None,
    meal_plan_ids: Optional[list] = None,  # Bulk delete: [1, 2, 3]
) -> dict:
    """
    Manage meal plans in Tandoor.

    Operations:
    - types: Get available meal types
    - list: Get meal plans (use from_date, to_date, meal_type to filter)
    - create: Add recipe to meal plan (use recipe, date, meal_type, servings, note) or bulk (use meals list)
    - create_type: Create a new meal type (use type_name, type_order)
    - delete: Delete meal plan entry (use meal_plan_id) or bulk (use meal_plan_ids list)
    """
    if operation == "types":
        return _get_meal_types()
    elif operation == "list":
        return _get_meal_plans(from_date, to_date, meal_type)
    elif operation == "create":
        if meals:
            return _create_meal_plans_bulk(meals)
        if not recipe or not date or not meal_type:
            return {"error": "recipe, date, and meal_type are required for create operation"}
        return _create_meal_plan(recipe, date, meal_type, servings, note)
    elif operation == "create_type":
        if not type_name:
            return {"error": "type_name is required for create_type operation"}
        return _create_meal_type(type_name, type_order)
    elif operation == "delete":
        if meal_plan_ids:
            return _delete_meal_plans_bulk(meal_plan_ids)
        if not meal_plan_id:
            return {"error": "meal_plan_id is required for delete operation"}
        return _delete_meal_plan(meal_plan_id)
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


def _delete_meal_plan(meal_plan_id: int) -> dict:
    """Delete a meal plan entry."""
    with get_client() as client:
        response = client.delete(f"/api/meal-plan/{meal_plan_id}/")
        response.raise_for_status()

        return {
            "success": True,
            "message": f"Meal plan entry {meal_plan_id} deleted",
        }


def _create_meal_plans_bulk(meals: list) -> dict:
    """Bulk create meal plan entries."""
    if not meals:
        return {"error": "meals list is required and cannot be empty"}

    with get_client() as client:
        results = []
        errors = []

        for i, meal in enumerate(meals):
            recipe = meal.get("recipe")
            date = meal.get("date")
            meal_type = meal.get("meal_type")

            if not recipe or not date or not meal_type:
                errors.append({"index": i, "error": "recipe, date, and meal_type are required"})
                continue

            recipe_id = resolve_recipe_id(client, str(recipe))
            if not recipe_id:
                errors.append({"index": i, "error": f"Recipe not found: {recipe}"})
                continue

            meal_data = {
                "recipe": recipe_id,
                "from_date": format_date(date),
                "meal_type": meal_type,
                "servings": str(meal.get("servings", 4)),
                "note": meal.get("note", ""),
            }

            try:
                response = client.post("/api/meal-plan/", json=meal_data)
                response.raise_for_status()
                plan = response.json()
                results.append({
                    "id": plan["id"],
                    "date": date,
                    "recipe_id": recipe_id,
                })
            except Exception as e:
                errors.append({"index": i, "recipe": recipe, "error": str(e)})

        return {
            "success": len(errors) == 0,
            "created_count": len(results),
            "meal_plans": results,
            "errors": errors if errors else None,
        }


def _delete_meal_plans_bulk(meal_plan_ids: list) -> dict:
    """Bulk delete meal plan entries."""
    if not meal_plan_ids:
        return {"error": "meal_plan_ids list is required and cannot be empty"}

    with get_client() as client:
        deleted = []
        errors = []

        for meal_plan_id in meal_plan_ids:
            try:
                response = client.delete(f"/api/meal-plan/{meal_plan_id}/")
                response.raise_for_status()
                deleted.append(meal_plan_id)
            except Exception as e:
                errors.append({"id": meal_plan_id, "error": str(e)})

        return {
            "success": len(errors) == 0,
            "deleted_count": len(deleted),
            "deleted_ids": deleted,
            "errors": errors if errors else None,
        }


# =============================================================================
# Consolidated Tool: shopping_list
# =============================================================================
def shopping_list(
    operation: Literal["list", "add", "update", "remove", "check", "clear", "add_recipe", "add_mealplan"] = "list",
    # For list operation
    checked: Optional[bool] = None,
    # For add operation (single or bulk)
    food: Optional[str] = None,
    amount: Optional[float] = None,
    unit: Optional[str] = None,
    add_items: Optional[list] = None,  # Bulk add: [{"food": "...", "amount": 1, "unit": "..."}]
    # For update/remove operations
    item_id: Optional[int] = None,
    # For check/remove operation (bulk)
    item_ids: Optional[list] = None,
    items: Optional[list] = None,
    # For clear operation
    update_pantry: bool = True,
    # For add_recipe operation
    recipe_id: Optional[str] = None,
    servings: Optional[int] = None,
    # For add_mealplan operation
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
) -> dict:
    """
    Manage shopping list in Tandoor.

    Operations:
    - list: Get shopping list items (use checked to filter)
    - add: Add item to list (use food, amount, unit) or bulk (use add_items list)
    - update: Update item (use item_id, amount, checked)
    - remove: Remove item (use item_id) or bulk (use item_ids list)
    - check: Bulk check/uncheck items (use item_ids or items, checked)
    - clear: Clear checked items (use update_pantry to sync with inventory)
    - add_recipe: Add a recipe's ingredients to shopping list (use recipe_id, servings)
    - add_mealplan: Add meal plan entries to shopping list (use from_date, to_date)
    """
    if operation == "list":
        return _get_shopping_list(checked)
    elif operation == "add":
        if add_items:
            return _add_shopping_list_items_bulk(add_items)
        if not food:
            return {"error": "food is required for add operation"}
        return _add_shopping_list_item(food, amount, unit)
    elif operation == "update":
        if not item_id:
            return {"error": "item_id is required for update operation"}
        return _update_shopping_list_item(item_id, amount, checked)
    elif operation == "remove":
        if item_ids:
            return _remove_shopping_list_items_bulk(item_ids)
        if not item_id:
            return {"error": "item_id is required for remove operation"}
        return _remove_shopping_list_item(item_id)
    elif operation == "check":
        if not item_ids and not items:
            return {"error": "item_ids or items is required for check operation"}
        return _check_shopping_items(item_ids, items, checked if checked is not None else True)
    elif operation == "clear":
        return _clear_shopping_list(update_pantry)
    elif operation == "add_recipe":
        if not recipe_id:
            return {"error": "recipe_id is required for add_recipe operation"}
        return _add_recipe_to_shopping_list(recipe_id, servings)
    elif operation == "add_mealplan":
        if not from_date:
            return {"error": "from_date is required for add_mealplan operation"}
        return _add_mealplan_to_shopping_list(from_date, to_date)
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

        # Tandoor requires 'name' even when 'id' is provided
        if food_id:
            item_data["food"] = {"id": food_id, "name": food}
        else:
            item_data["food"] = {"name": food}

        if unit:
            unit_id = resolve_unit_id(client, unit)
            if unit_id:
                item_data["unit"] = {"id": unit_id, "name": unit}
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


def _add_shopping_list_items_bulk(add_items: list) -> dict:
    """Bulk add items to the shopping list."""
    if not add_items:
        return {"error": "add_items list is required and cannot be empty"}

    with get_client() as client:
        results = []
        errors = []

        for i, item in enumerate(add_items):
            food = item.get("food")
            if not food:
                errors.append({"index": i, "error": "food is required"})
                continue

            amount = item.get("amount")
            unit = item.get("unit")

            food_id = resolve_food_id(client, str(food))

            item_data = {
                "amount": amount,
                "checked": False,
            }

            # Tandoor requires 'name' even when 'id' is provided
            if food_id:
                item_data["food"] = {"id": food_id, "name": str(food)}
            else:
                item_data["food"] = {"name": str(food)}

            if unit:
                unit_id = resolve_unit_id(client, str(unit))
                if unit_id:
                    item_data["unit"] = {"id": unit_id, "name": str(unit)}
                else:
                    item_data["unit"] = {"name": str(unit)}

            try:
                response = client.post("/api/shopping-list-entry/", json=item_data)
                response.raise_for_status()
                result = response.json()
                results.append({
                    "id": result["id"],
                    "food": food,
                })
            except Exception as e:
                errors.append({"index": i, "food": food, "error": str(e)})

        return {
            "success": len(errors) == 0,
            "added_count": len(results),
            "items": results,
            "errors": errors if errors else None,
        }


def _remove_shopping_list_items_bulk(item_ids: list) -> dict:
    """Bulk remove items from the shopping list."""
    if not item_ids:
        return {"error": "item_ids list is required and cannot be empty"}

    with get_client() as client:
        removed = []
        errors = []

        for item_id in item_ids:
            try:
                response = client.delete(f"/api/shopping-list-entry/{item_id}/")
                response.raise_for_status()
                removed.append(item_id)
            except Exception as e:
                errors.append({"id": item_id, "error": str(e)})

        return {
            "success": len(errors) == 0,
            "removed_count": len(removed),
            "removed_ids": removed,
            "errors": errors if errors else None,
        }


def _check_shopping_items(
    item_ids: Optional[list] = None,
    items: Optional[list] = None,
    checked: bool = True,
) -> dict:
    """Bulk check/uncheck shopping list items."""
    with get_client() as client:
        checked_items = []
        errors = []

        # Process by item IDs
        if item_ids:
            for item_id in item_ids:
                try:
                    response = client.patch(
                        f"/api/shopping-list-entry/{item_id}/",
                        json={"checked": checked}
                    )
                    response.raise_for_status()
                    checked_items.append({"id": item_id, "checked": checked})
                except Exception as e:
                    errors.append({"id": item_id, "error": str(e)})

        # Process by food names
        if items:
            # First get current shopping list to find IDs
            response = client.get("/api/shopping-list-entry/")
            response.raise_for_status()
            all_items = extract_results(response.json())

            for food_name in items:
                food_name_lower = food_name.lower()
                matched = False
                for item in all_items:
                    item_food = item.get("food", {}).get("name", "")
                    if item_food.lower() == food_name_lower:
                        try:
                            response = client.patch(
                                f"/api/shopping-list-entry/{item['id']}/",
                                json={"checked": checked}
                            )
                            response.raise_for_status()
                            checked_items.append({
                                "id": item["id"],
                                "food": item_food,
                                "checked": checked
                            })
                            matched = True
                        except Exception as e:
                            errors.append({"food": food_name, "error": str(e)})
                        break
                if not matched:
                    errors.append({"food": food_name, "error": "Not found in shopping list"})

        return {
            "success": len(errors) == 0,
            "checked_count": len(checked_items),
            "items": checked_items,
            "errors": errors if errors else None,
        }


def _clear_shopping_list(update_pantry: bool = True) -> dict:
    """Clear checked items from shopping list, optionally updating pantry."""
    with get_client() as client:
        # Get all checked items
        response = client.get("/api/shopping-list-entry/", params={"checked": "true"})
        response.raise_for_status()
        checked_items = extract_results(response.json())

        if not checked_items:
            return {
                "success": True,
                "cleared_count": 0,
                "message": "No checked items to clear",
            }

        cleared_count = 0
        pantry_updated = []
        errors = []

        for item in checked_items:
            item_id = item["id"]
            food = item.get("food", {})
            food_id = food.get("id")
            food_name = food.get("name", "")

            # Update pantry if requested
            if update_pantry and food_id:
                try:
                    client.patch(f"/api/food/{food_id}/", json={"food_onhand": True})
                    pantry_updated.append(food_name)
                except Exception:
                    pass  # Non-critical, continue with deletion

            # Delete the shopping list entry
            try:
                client.delete(f"/api/shopping-list-entry/{item_id}/")
                cleared_count += 1
            except Exception as e:
                errors.append({"id": item_id, "error": str(e)})

        result = {
            "success": True,
            "cleared_count": cleared_count,
            "pantry_updated": update_pantry,
        }
        if pantry_updated:
            result["foods_marked_on_hand"] = pantry_updated
        if errors:
            result["errors"] = errors
        result["message"] = f"Cleared {cleared_count} checked items" + (
            f" and marked {len(pantry_updated)} foods as on-hand" if pantry_updated else ""
        )

        return result


def _add_recipe_to_shopping_list(
    recipe_id: str,
    servings: Optional[int] = None,
) -> dict:
    """Add a recipe's ingredients to the shopping list."""
    with get_client() as client:
        # Resolve recipe
        resolved_id = resolve_recipe_id(client, recipe_id)
        if not resolved_id:
            return {"error": f"Recipe not found: {recipe_id}"}

        # Get recipe details to get default servings
        response = client.get(f"/api/recipe/{resolved_id}/")
        response.raise_for_status()
        recipe = response.json()
        recipe_name = recipe.get("name", recipe_id)
        recipe_servings = servings or recipe.get("servings", 1)

        # Add recipe to shopping list
        data = {
            "recipe": resolved_id,
            "servings": recipe_servings,
        }

        response = client.post("/api/shopping-list-recipe/", json=data)
        response.raise_for_status()
        result = response.json()

        return {
            "success": True,
            "shopping_list_recipe_id": result["id"],
            "recipe": recipe_name,
            "servings": recipe_servings,
            "message": f"Added ingredients from '{recipe_name}' ({recipe_servings} servings) to shopping list",
        }


def _add_mealplan_to_shopping_list(
    from_date: str,
    to_date: Optional[str] = None,
) -> dict:
    """Add meal plan entries to the shopping list for a date range."""
    with get_client() as client:
        # Get meal plan entries for the date range
        # Note: meal plan API uses simple date format (YYYY-MM-DD), not datetime
        params = {"from_date": from_date.split("T")[0]}
        if to_date:
            params["to_date"] = to_date.split("T")[0]

        response = client.get("/api/meal-plan/", params=params)
        response.raise_for_status()
        meal_plans = extract_results(response.json())

        if not meal_plans:
            return {
                "success": True,
                "added_count": 0,
                "message": f"No meal plans found for the specified date range",
            }

        added = []
        errors = []

        for mp in meal_plans:
            recipe = mp.get("recipe")
            if not recipe:
                continue  # Skip non-recipe meal plan entries (like notes)

            recipe_id = recipe.get("id")
            recipe_name = recipe.get("name", str(recipe_id))
            servings = mp.get("servings", recipe.get("servings", 1))
            mealplan_id = mp.get("id")

            data = {
                "recipe": recipe_id,
                "mealplan": mealplan_id,
                "servings": servings,
            }

            try:
                response = client.post("/api/shopping-list-recipe/", json=data)
                response.raise_for_status()
                result = response.json()
                added.append({
                    "recipe": recipe_name,
                    "servings": servings,
                    "shopping_list_recipe_id": result["id"],
                })
            except Exception as e:
                errors.append({
                    "recipe": recipe_name,
                    "error": str(e),
                })

        return {
            "success": len(errors) == 0,
            "added_count": len(added),
            "recipes_added": added,
            "errors": errors if errors else None,
            "message": f"Added {len(added)} recipe(s) from meal plan to shopping list",
        }


# =============================================================================
# Consolidated Tool: lookup
# =============================================================================
def lookup(
    type: Literal["keywords", "foods", "units", "pantry"],
    query: Optional[str] = None,
    limit: int = 20,
    # For pantry type (single or bulk update)
    action: Optional[str] = None,
    food_id: Optional[int] = None,
    food_name: Optional[str] = None,
    on_hand: Optional[bool] = None,
    pantry_items: Optional[list] = None,  # Bulk update: [{"food_id": 1, "on_hand": true}, {"food_name": "salt", "on_hand": false}]
) -> dict:
    """
    Look up reference data in Tandoor.

    Types:
    - keywords: Search recipe keywords/tags
    - foods: Search food ingredients
    - units: Search measurement units
    - pantry: View/update pantry inventory (use action='list' or action='update', pantry_items for bulk)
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
        elif type == "pantry":
            return _pantry_operation(client, action or "list", query, limit, food_id, food_name, on_hand, pantry_items)
        else:
            return {"error": f"Unknown type: {type}"}


def _pantry_operation(
    client,
    action: str,
    query: Optional[str],
    limit: int,
    food_id: Optional[int],
    food_name: Optional[str],
    on_hand: Optional[bool],
    pantry_items: Optional[list] = None,
) -> dict:
    """Handle pantry list and update operations."""
    if action == "list":
        # Get foods that are on-hand
        params = {"food_onhand": "true", "limit": limit}
        if query:
            params["query"] = query

        response = client.get("/api/food/", params=params)
        response.raise_for_status()
        data = response.json()
        items = extract_results(data)
        total = data.get("count", len(items)) if isinstance(data, dict) else len(items)

        return {
            "total": total,
            "returned": len(items),
            "pantry_items": [
                {
                    "food_id": f["id"],
                    "food_name": f["name"],
                    "on_hand": True,
                }
                for f in items
            ],
        }

    elif action == "update":
        # Bulk update if pantry_items provided
        if pantry_items:
            results = []
            errors = []

            for i, item in enumerate(pantry_items):
                item_food_id = item.get("food_id")
                item_food_name = item.get("food_name")
                item_on_hand = item.get("on_hand")

                if item_on_hand is None:
                    errors.append({"index": i, "error": "on_hand is required"})
                    continue

                resolved_id = item_food_id
                resolved_name = item_food_name

                if not resolved_id and item_food_name:
                    resolved_id = resolve_food_id(client, item_food_name)
                    if not resolved_id:
                        errors.append({"index": i, "error": f"Food not found: {item_food_name}"})
                        continue

                if not resolved_id:
                    errors.append({"index": i, "error": "food_id or food_name is required"})
                    continue

                # Get current food name if we only have ID
                if not resolved_name:
                    food_response = client.get(f"/api/food/{resolved_id}/")
                    if food_response.status_code == 200:
                        resolved_name = food_response.json().get("name", "")

                try:
                    response = client.patch(f"/api/food/{resolved_id}/", json={"food_onhand": item_on_hand})
                    response.raise_for_status()
                    results.append({
                        "food_id": resolved_id,
                        "food_name": resolved_name,
                        "on_hand": item_on_hand,
                    })
                except Exception as e:
                    errors.append({"index": i, "food_id": resolved_id, "error": str(e)})

            return {
                "success": len(errors) == 0,
                "updated_count": len(results),
                "items": results,
                "errors": errors if errors else None,
            }

        # Single update
        if on_hand is None:
            return {"error": "on_hand is required for update action"}

        # Resolve food ID if name provided
        resolved_id = food_id
        resolved_name = food_name

        if not resolved_id and food_name:
            resolved_id = resolve_food_id(client, food_name)
            if not resolved_id:
                return {"error": f"Food not found: {food_name}"}

        if not resolved_id:
            return {"error": "food_id or food_name is required for update action"}

        # Get current food name if we only have ID
        if not resolved_name:
            food_response = client.get(f"/api/food/{resolved_id}/")
            if food_response.status_code == 200:
                resolved_name = food_response.json().get("name", "")

        # Update on-hand status
        response = client.patch(f"/api/food/{resolved_id}/", json={"food_onhand": on_hand})
        response.raise_for_status()

        status_text = "on hand" if on_hand else "not on hand"
        return {
            "success": True,
            "food_id": resolved_id,
            "food_name": resolved_name,
            "on_hand": on_hand,
            "message": f"Marked '{resolved_name}' as {status_text}",
        }

    else:
        return {"error": f"Unknown action: {action}. Use 'list' or 'update'"}
