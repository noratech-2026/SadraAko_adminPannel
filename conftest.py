import pytest


@pytest.fixture(autouse=True)
def _clean_test_cache():
    from django.core.cache import cache

    cache.clear()
    yield
