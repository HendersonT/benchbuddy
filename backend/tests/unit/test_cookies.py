from __future__ import annotations

from fastapi import Response

from src.api.cookies import (
    BB_ACCESS,
    BB_CSRF,
    BB_REFRESH,
    clear_auth_cookies,
    generate_csrf_token,
    set_auth_cookies,
)


def _parse_set_cookie(header: str) -> dict[str, str | bool]:
    """Parse a Set-Cookie header into name + attributes."""
    parts = [p.strip() for p in header.split(";")]
    name, value = parts[0].split("=", 1)
    attrs: dict[str, str | bool] = {"_name": name, "_value": value}
    for p in parts[1:]:
        if "=" in p:
            k, v = p.split("=", 1)
            attrs[k.strip().lower()] = v.strip()
        else:
            attrs[p.strip().lower()] = True
    return attrs


def _cookies_by_name(response: Response) -> dict[str, dict[str, str | bool]]:
    return {
        parsed["_name"]: parsed
        for parsed in (_parse_set_cookie(h) for h in response.headers.getlist("set-cookie"))
    }


def test_set_auth_cookies_emits_three_cookies():
    response = Response()
    set_auth_cookies(
        response, access="A", refresh="R", csrf="C", secure=True, max_age_access=900, max_age_refresh=604800
    )
    by_name = _cookies_by_name(response)
    assert set(by_name.keys()) == {BB_ACCESS, BB_REFRESH, BB_CSRF}


def test_access_cookie_is_httponly_secure_samesite_strict_root_path():
    response = Response()
    set_auth_cookies(
        response, access="A", refresh="R", csrf="C", secure=True, max_age_access=900, max_age_refresh=604800
    )
    c = _cookies_by_name(response)[BB_ACCESS]
    assert c["_value"] == "A"
    assert c.get("httponly") is True
    assert c.get("secure") is True
    assert str(c.get("samesite")).lower() == "strict"
    assert c.get("path") == "/"
    assert c.get("max-age") == "900"


def test_refresh_cookie_is_path_scoped_to_auth():
    response = Response()
    set_auth_cookies(
        response, access="A", refresh="R", csrf="C", secure=True, max_age_access=900, max_age_refresh=604800
    )
    c = _cookies_by_name(response)[BB_REFRESH]
    assert c.get("path") == "/api/v1/auth"
    assert c.get("httponly") is True
    assert c.get("max-age") == "604800"


def test_csrf_cookie_is_not_httponly():
    """JS must be able to read bb_csrf to echo it in X-CSRF-Token."""
    response = Response()
    set_auth_cookies(
        response, access="A", refresh="R", csrf="C", secure=True, max_age_access=900, max_age_refresh=604800
    )
    c = _cookies_by_name(response)[BB_CSRF]
    assert c.get("httponly") is not True
    assert c.get("secure") is True
    assert str(c.get("samesite")).lower() == "strict"


def test_secure_false_omits_secure_attribute():
    response = Response()
    set_auth_cookies(
        response, access="A", refresh="R", csrf="C", secure=False, max_age_access=900, max_age_refresh=604800
    )
    for name in (BB_ACCESS, BB_REFRESH, BB_CSRF):
        c = _cookies_by_name(response)[name]
        assert c.get("secure") is not True, f"{name} should not be Secure when secure=False"


def test_clear_auth_cookies_emits_three_max_age_zero():
    response = Response()
    clear_auth_cookies(response, secure=True)
    by_name = _cookies_by_name(response)
    assert set(by_name.keys()) == {BB_ACCESS, BB_REFRESH, BB_CSRF}
    for c in by_name.values():
        assert c.get("max-age") == "0"


def test_generate_csrf_token_is_url_safe_and_long_enough():
    t = generate_csrf_token()
    assert len(t) >= 32
    # token_urlsafe alphabet
    import string
    allowed = set(string.ascii_letters + string.digits + "-_")
    assert all(ch in allowed for ch in t)
