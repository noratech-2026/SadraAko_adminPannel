import pytest
from django.test import RequestFactory

from apps.console.views import _safe_next


@pytest.mark.parametrize(
    ("posted", "expected"),
    [
        ("/catalog/brands", "/catalog/brands"),
        ("/care/visits?page=2", "/care/visits?page=2"),
        ("https://evil.example/login", "/default"),
        ("//evil.example/login", "/default"),
        ("/\\evil.example", "/default"),
        ("javascript:alert(1)", "/default"),
        ("", "/default"),
    ],
)
def test_only_local_paths_are_followed(posted, expected):
    request = RequestFactory().post("/x", {"next": posted}, HTTP_HOST="testserver")
    assert _safe_next(request, "/default") == expected
