"""Regression: category names resolve case-insensitively; bare document paths get hints."""

from __future__ import annotations

import pytest

from owasp_hunting_mcp.exceptions import NotFoundError
from owasp_hunting_mcp.services import HuntingService


@pytest.fixture()
def svc(settings, paths, built):  # type: ignore[no-untyped-def]
    service = HuntingService(settings, paths)
    assert service.open()
    yield service
    service.close()


def test_category_lookup_accepts_other_case(svc) -> None:  # type: ignore[no-untyped-def]
    assert svc.get_category("xss").summary.name == "XSS"
    assert svc.get_category("XSS").summary.name == "XSS"


def test_unknown_category_still_not_found(svc) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(NotFoundError):
        svc.get_category("NoSuchCategory")


def test_bare_path_error_suggests_real_ids(svc) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(NotFoundError) as info:
        svc.get_document("XSS/README.md")
    message = str(info.value)
    assert "Did you mean" in message
    assert "XSS/README.md#" in message
