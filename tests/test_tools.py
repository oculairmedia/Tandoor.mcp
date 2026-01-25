import pytest
from pytest_httpx import HTTPXMock

from tandoor_api import (
    get_recipes,
    get_meal_types,
    get_shopping_list,
    get_keywords,
    get_foods,
    get_units,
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


class TestGetRecipes:
    def test_get_recipes_success(self, httpx_mock: HTTPXMock):
        httpx_mock.add_response(
            url="http://test-tandoor/api/recipe/?limit=10",
            json={
                "count": 1,
                "next": None,
                "previous": None,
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

        result = get_recipes()

        assert result["count"] == 1
        assert result["recipes"][0]["name"] == "Test Recipe"
        assert result["recipes"][0]["id"] == 1
        assert result["recipes"][0]["keywords"] == ["dinner"]

    def test_get_recipes_with_query(self, httpx_mock: HTTPXMock):
        httpx_mock.add_response(
            url="http://test-tandoor/api/recipe/?limit=10&query=pasta",
            json={
                "count": 1,
                "results": [{"id": 2, "name": "Pasta", "rating": 4, "keywords": []}],
            },
        )

        result = get_recipes(query="pasta")

        assert result["count"] == 1
        assert result["recipes"][0]["name"] == "Pasta"

    def test_get_recipes_empty(self, httpx_mock: HTTPXMock):
        httpx_mock.add_response(
            url="http://test-tandoor/api/recipe/?limit=10",
            json={"count": 0, "results": []},
        )

        result = get_recipes()

        assert result["count"] == 0
        assert result["recipes"] == []


class TestGetMealTypes:
    def test_get_meal_types_success(self, httpx_mock: HTTPXMock):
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

        result = get_meal_types()

        assert result["count"] == 3
        assert result["meal_types"][0]["name"] == "Breakfast"


class TestGetShoppingList:
    def test_get_shopping_list_success(self, httpx_mock: HTTPXMock):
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

        result = get_shopping_list()

        assert result["count"] == 1
        assert result["items"][0]["food"] == "flour"
        assert result["items"][0]["amount"] == 2

    def test_get_shopping_list_checked_filter(self, httpx_mock: HTTPXMock):
        httpx_mock.add_response(
            url="http://test-tandoor/api/shopping-list-entry/?checked=false",
            json={"count": 0, "results": []},
        )

        result = get_shopping_list(checked=False)

        assert result["count"] == 0


class TestLookups:
    def test_get_keywords(self, httpx_mock: HTTPXMock):
        httpx_mock.add_response(
            url="http://test-tandoor/api/keyword/?limit=20",
            json={"count": 1, "results": [{"id": 1, "label": "vegetarian"}]},
        )

        result = get_keywords()

        assert result["count"] == 1
        assert result["keywords"][0]["name"] == "vegetarian"

    def test_get_foods(self, httpx_mock: HTTPXMock):
        httpx_mock.add_response(
            url="http://test-tandoor/api/food/?limit=20&query=chicken",
            json={"count": 1, "results": [{"id": 5, "name": "chicken breast"}]},
        )

        result = get_foods(query="chicken")

        assert result["count"] == 1
        assert result["foods"][0]["name"] == "chicken breast"

    def test_get_units(self, httpx_mock: HTTPXMock):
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

        result = get_units()

        assert result["count"] == 2
