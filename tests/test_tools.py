import pytest
from pytest_httpx import HTTPXMock

from tandoor_api import (
    recipes,
    meal_plan,
    shopping_list,
    lookup,
    format_date,
    extract_results,
)


class TestHelpers:
    def test_format_date_adds_time(self):
        assert format_date("2024-01-15") == "2024-01-15T00:00:00"

    def test_format_date_preserves_time(self):
        assert format_date("2024-01-15T12:30:00") == "2024-01-15T12:30:00"

    def test_extract_results_from_paginated(self):
        data = {"count": 2, "next": None, "previous": None, "results": [{"id": 1}, {"id": 2}]}
        assert extract_results(data) == [{"id": 1}, {"id": 2}]

    def test_extract_results_from_list(self):
        data = [{"id": 1}, {"id": 2}]
        assert extract_results(data) == [{"id": 1}, {"id": 2}]

    def test_extract_results_from_empty_dict(self):
        data = {}
        assert extract_results(data) == []


class TestRecipes:
    def test_recipes_list(self, httpx_mock: HTTPXMock):
        httpx_mock.add_response(
            url="http://test-tandoor/api/recipe/?limit=10",
            json={
                "count": 1,
                "results": [
                    {
                        "id": 1,
                        "name": "Test Recipe",
                        "rating": 5,
                        "keywords": [{"label": "dinner"}],
                    }
                ],
            },
        )

        result = recipes(operation="list")

        assert result["count"] == 1
        assert result["recipes"][0]["name"] == "Test Recipe"
        assert result["recipes"][0]["keywords"] == ["dinner"]

    def test_recipes_list_with_query(self, httpx_mock: HTTPXMock):
        httpx_mock.add_response(
            url="http://test-tandoor/api/recipe/?limit=10&query=pasta",
            json={"count": 1, "results": [{"id": 2, "name": "Pasta", "rating": 4, "keywords": []}]},
        )

        result = recipes(operation="list", query="pasta")

        assert result["count"] == 1
        assert result["recipes"][0]["name"] == "Pasta"

    def test_recipes_get_requires_id(self):
        result = recipes(operation="get")
        assert "error" in result

    def test_recipes_create_requires_name(self):
        result = recipes(operation="create")
        assert "error" in result


class TestMealPlan:
    def test_meal_plan_types(self, httpx_mock: HTTPXMock):
        httpx_mock.add_response(
            url="http://test-tandoor/api/meal-type/",
            json={
                "count": 3,
                "results": [
                    {"id": 1, "name": "Breakfast", "order": 0},
                    {"id": 2, "name": "Lunch", "order": 1},
                    {"id": 3, "name": "Dinner", "order": 2},
                ],
            },
        )

        result = meal_plan(operation="types")

        assert result["count"] == 3
        assert result["meal_types"][0]["name"] == "Breakfast"

    def test_meal_plan_list(self, httpx_mock: HTTPXMock):
        httpx_mock.add_response(
            url="http://test-tandoor/api/meal-plan/",
            json={"count": 0, "results": []},
        )

        result = meal_plan(operation="list")

        assert result["count"] == 0

    def test_meal_plan_create_requires_fields(self):
        result = meal_plan(operation="create")
        assert "error" in result


class TestShoppingList:
    def test_shopping_list_list(self, httpx_mock: HTTPXMock):
        httpx_mock.add_response(
            url="http://test-tandoor/api/shopping-list-entry/",
            json={
                "count": 1,
                "results": [
                    {
                        "id": 1,
                        "amount": 2,
                        "unit": {"name": "cups"},
                        "food": {"name": "flour"},
                        "checked": False,
                        "recipe_mealplan": None,
                    }
                ],
            },
        )

        result = shopping_list(operation="list")

        assert result["count"] == 1
        assert result["items"][0]["food"] == "flour"

    def test_shopping_list_list_checked_filter(self, httpx_mock: HTTPXMock):
        httpx_mock.add_response(
            url="http://test-tandoor/api/shopping-list-entry/?checked=false",
            json={"count": 0, "results": []},
        )

        result = shopping_list(operation="list", checked=False)

        assert result["count"] == 0

    def test_shopping_list_add_requires_food(self):
        result = shopping_list(operation="add")
        assert "error" in result

    def test_shopping_list_update_requires_item_id(self):
        result = shopping_list(operation="update")
        assert "error" in result

    def test_shopping_list_remove_requires_item_id(self):
        result = shopping_list(operation="remove")
        assert "error" in result


class TestLookup:
    def test_lookup_keywords(self, httpx_mock: HTTPXMock):
        httpx_mock.add_response(
            url="http://test-tandoor/api/keyword/?limit=20",
            json={"count": 1, "results": [{"id": 1, "label": "vegetarian"}]},
        )

        result = lookup(type="keywords")

        assert result["count"] == 1
        assert result["keywords"][0]["name"] == "vegetarian"

    def test_lookup_foods(self, httpx_mock: HTTPXMock):
        httpx_mock.add_response(
            url="http://test-tandoor/api/food/?limit=20&query=chicken",
            json={"count": 1, "results": [{"id": 5, "name": "chicken breast"}]},
        )

        result = lookup(type="foods", query="chicken")

        assert result["count"] == 1
        assert result["foods"][0]["name"] == "chicken breast"

    def test_lookup_units(self, httpx_mock: HTTPXMock):
        httpx_mock.add_response(
            url="http://test-tandoor/api/unit/?limit=20",
            json={
                "count": 2,
                "results": [
                    {"id": 1, "name": "cups"},
                    {"id": 2, "name": "tbsp"},
                ],
            },
        )

        result = lookup(type="units")

        assert result["count"] == 2

    def test_lookup_invalid_type(self):
        result = lookup(type="invalid")
        assert "error" in result
