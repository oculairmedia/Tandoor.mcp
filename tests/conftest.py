import pytest
import os

# Set test environment variables before importing server
os.environ.setdefault("TANDOOR_URL", "http://test-tandoor")
os.environ.setdefault("TANDOOR_API_TOKEN", "test-token")


@pytest.fixture
def mock_tandoor_url():
    return "http://test-tandoor"


@pytest.fixture
def mock_api_token():
    return "test-token"
