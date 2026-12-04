"""API contract tests for the backend foundation."""

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import app, create_app

client = TestClient(app)


def test_root_returns_welcome_message() -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {"message": "Welcome to VigilAI API"}


def test_health_returns_status_and_version() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy", "version": "1.0.0"}


def test_versioned_health_returns_status_and_version() -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy", "version": "1.0.0"}


def test_system_info_exposes_only_public_metadata() -> None:
    response = client.get("/api/v1/system/info")

    assert response.status_code == 200
    assert response.json() == {
        "application_name": "VigilAI API",
        "version": "1.0.0",
        "environment": "development",
    }
    assert "LLM_API_KEY" not in response.text
    assert "DATABASE_URL" not in response.text


def test_invalid_route_returns_consistent_error_response() -> None:
    response = client.get("/this-route-does-not-exist")

    assert response.status_code == 404
    assert response.json() == {
        "code": "not_found",
        "message": "The requested resource was not found.",
        "details": None,
    }


def test_swagger_docs_are_available() -> None:
    response = client.get("/docs")

    assert response.status_code == 200
    assert client.get("/redoc").status_code == 200


def test_openapi_lists_expected_routes_and_response_models() -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert {"/", "/health", "/api/v1/health", "/api/v1/system/info"}.issubset(paths)
    error_schema = paths["/api/v1/health"]["get"]["responses"]["500"]
    assert error_schema["content"]["application/json"]["schema"]["$ref"] == (
        "#/components/schemas/ErrorResponse"
    )


def test_cors_uses_configured_allowed_origins() -> None:
    configured_app = create_app(
        Settings(cors_allowed_origins=["https://dashboard.example"])
    )
    configured_client = TestClient(configured_app)

    response = configured_client.options(
        "/api/v1/health",
        headers={
            "Origin": "https://dashboard.example",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "https://dashboard.example"


def test_unexpected_error_is_sanitized_even_with_debug_enabled(
    caplog: pytest.LogCaptureFixture,
) -> None:
    configured_app = create_app(Settings(debug=True))

    @configured_app.get("/test-failure")
    def fail_for_test() -> None:
        raise RuntimeError("private internal detail")

    response = TestClient(
        configured_app, raise_server_exceptions=False
    ).get("/test-failure")

    assert response.status_code == 500
    assert response.json() == {
        "code": "internal_server_error",
        "message": "An unexpected error occurred.",
        "details": None,
    }
    assert "private internal detail" not in response.text
    assert "RuntimeError" in caplog.text
    assert "private internal detail" not in caplog.text


def test_http_exception_detail_is_not_returned_to_clients() -> None:
    configured_app = create_app()

    @configured_app.get("/test-http-error")
    def fail_with_sensitive_detail() -> None:
        raise HTTPException(status_code=400, detail="private credential detail")

    response = TestClient(configured_app).get("/test-http-error")

    assert response.status_code == 400
    assert response.json()["message"] == "The request could not be processed."
    assert "private credential detail" not in response.text

