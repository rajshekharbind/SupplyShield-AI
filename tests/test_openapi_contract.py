"""OpenAPI contract regression tests for the SupplyShield-AI API.

This module intentionally uses subset (contract) assertions instead of a
full schema snapshot: it pins the public surface that clients depend on
(paths, methods, success statuses, auth protection, key component fields,
validation responses, and local ``$ref`` integrity) without failing on
additive, backward-compatible changes such as new endpoints, new optional
fields, or richer descriptions.

Updating expectations
---------------------
When an intentional, reviewed API change alters the contract (for example
a new API version, a renamed endpoint, or a changed success status),
update ``EXPECTED_OPERATIONS``, ``PUBLIC_OPERATIONS``, or
``EXPECTED_SCHEMA_FIELDS`` below in the same pull request that changes the
API, and call the contract change out in the pull-request description.
Do not update these expectations merely to make a failing test pass:
a failure here means the published contract changed and needs review.
"""

import json
from collections.abc import Iterator
from typing import Any

import pytest

from app.main import create_app

# Every /api/v1 path currently published, mapped to its operations and
# their success status codes. 38 paths / 45 operations.
EXPECTED_OPERATIONS: dict[str, dict[str, str]] = {
    "/api/v1/health/live": {"get": "200"},
    "/api/v1/health/ready": {"get": "200"},
    "/api/v1/health/info": {"get": "200"},
    "/api/v1/auth/register": {"post": "201"},
    "/api/v1/auth/login": {"post": "200"},
    "/api/v1/auth/refresh": {"post": "200"},
    "/api/v1/auth/me": {"get": "200"},
    "/api/v1/auth/change-password": {"post": "200"},
    "/api/v1/organizations/current": {"get": "200"},
    "/api/v1/organizations/{organization_id}": {"get": "200"},
    "/api/v1/users": {"get": "200", "post": "201"},
    "/api/v1/users/{user_id}": {"get": "200"},
    "/api/v1/users/{user_id}/role": {"patch": "200"},
    "/api/v1/users/{user_id}/status": {"patch": "200"},
    "/api/v1/products": {"get": "200", "post": "201"},
    "/api/v1/shipments": {"get": "200", "post": "201"},
    "/api/v1/shipments/{shipment_id}": {"get": "200"},
    "/api/v1/shipments/{shipment_id}/status": {"patch": "200"},
    "/api/v1/shipments/{shipment_id}/telemetry": {
        "get": "200",
        "post": "201",
    },
    "/api/v1/shipments/{shipment_id}/risk/score": {"post": "201"},
    "/api/v1/shipments/{shipment_id}/risk/history": {"get": "200"},
    "/api/v1/risk/model-info": {"get": "200"},
    "/api/v1/risk/preview": {"post": "200"},
    "/api/v1/warehouses": {"get": "200", "post": "201"},
    "/api/v1/warehouses/nearby": {"get": "200"},
    "/api/v1/buyers": {"get": "200", "post": "201"},
    "/api/v1/buyers/{buyer_id}/orders": {"post": "201"},
    "/api/v1/buyers/match": {"post": "200"},
    "/api/v1/routes/compare": {"post": "200"},
    "/api/v1/weather": {"get": "200"},
    "/api/v1/rescue-cases": {"get": "200", "post": "201"},
    "/api/v1/rescue-cases/{case_id}": {"get": "200"},
    "/api/v1/rescue-cases/{case_id}/run-agent": {"post": "200"},
    "/api/v1/rescue-cases/{case_id}/approve": {"post": "200"},
    "/api/v1/rescue-cases/{case_id}/verify": {"post": "200"},
    "/api/v1/audit-logs": {"get": "200"},
    "/api/v1/knowledge/search": {"get": "200"},
    "/api/v1/mcp/tools": {"get": "200"},
}

# The only operations reachable without authentication.
PUBLIC_OPERATIONS: set[tuple[str, str]] = {
    ("/", "get"),
    ("/api/v1/health/live", "get"),
    ("/api/v1/health/ready", "get"),
    ("/api/v1/health/info", "get"),
    ("/api/v1/auth/register", "post"),
    ("/api/v1/auth/login", "post"),
    ("/api/v1/auth/refresh", "post"),
}

# Key component schemas and the fields clients rely on. Subset check:
# extra fields are allowed, missing or renamed fields are not.
EXPECTED_SCHEMA_FIELDS: dict[str, set[str]] = {
    "AuthSessionResponse": {"user", "organization", "tokens"},
    "TokenPairResponse": {
        "access_token",
        "refresh_token",
        "token_type",
        "expires_in_minutes",
    },
    "UserResponse": {
        "id",
        "organization_id",
        "email",
        "full_name",
        "role",
        "is_active",
    },
    "OrganizationSummary": {
        "id",
        "name",
        "slug",
        "region",
        "is_active",
    },
    "HealthResponse": {"status", "service", "version"},
    "HTTPValidationError": {"detail"},
    "ValidationError": {"loc", "msg", "type"},
}

HTTP_METHODS = {
    "get",
    "put",
    "post",
    "delete",
    "options",
    "head",
    "patch",
    "trace",
}


@pytest.fixture(scope="module")
def openapi_spec() -> dict[str, Any]:
    return create_app().openapi()


def iter_operations(
    spec: dict[str, Any],
) -> Iterator[tuple[str, str, dict[str, Any]]]:
    for path, path_item in spec.get("paths", {}).items():
        for method, operation in path_item.items():
            if method in HTTP_METHODS:
                yield path, method, operation


def test_expected_paths_methods_and_success_statuses(
    openapi_spec: dict[str, Any],
) -> None:
    paths = openapi_spec.get("paths", {})
    assert len(EXPECTED_OPERATIONS) == 38
    assert sum(len(ops) for ops in EXPECTED_OPERATIONS.values()) == 45
    for path, expected in EXPECTED_OPERATIONS.items():
        assert path in paths, f"missing path: {path}"
        for method, status in expected.items():
            assert method in paths[path], f"missing {method} {path}"
            responses = paths[path][method].get("responses", {})
            assert status in responses, (
                f"{method} {path} no longer documents {status}"
            )


def test_spec_serializes_to_json_and_round_trips(
    openapi_spec: dict[str, Any],
) -> None:
    encoded = json.dumps(openapi_spec)
    assert json.loads(encoded) == openapi_spec


def test_operation_ids_are_present_and_unique(
    openapi_spec: dict[str, Any],
) -> None:
    operation_ids = [
        operation.get("operationId")
        for _, _, operation in iter_operations(openapi_spec)
    ]
    assert all(operation_ids), "every operation needs an operationId"
    assert len(operation_ids) == len(set(operation_ids)), (
        "duplicate operationIds in OpenAPI spec"
    )


def test_bearer_auth_scheme_protects_non_public_operations(
    openapi_spec: dict[str, Any],
) -> None:
    schemes = openapi_spec.get("components", {}).get("securitySchemes", {})
    bearer_schemes = {
        name
        for name, scheme in schemes.items()
        if scheme.get("type") == "http"
        and str(scheme.get("scheme", "")).lower() == "bearer"
    }
    assert bearer_schemes, "no HTTP authentication scheme documented"
    global_security = openapi_spec.get("security", [])
    for path, method, operation in iter_operations(openapi_spec):
        if (path, method) in PUBLIC_OPERATIONS:
            continue
        requirements = operation.get("security", global_security)
        required = {name for req in requirements for name in req}
        assert required & bearer_schemes, (
            f"{method} {path} is not protected by an authentication scheme"
        )


def test_key_component_schema_fields_exist(
    openapi_spec: dict[str, Any],
) -> None:
    schemas = openapi_spec.get("components", {}).get("schemas", {})
    for name, expected_fields in EXPECTED_SCHEMA_FIELDS.items():
        assert name in schemas, f"missing component schema: {name}"
        properties = schemas[name].get("properties", {})
        missing = expected_fields - set(properties)
        assert not missing, f"{name} is missing fields: {sorted(missing)}"


def test_operations_with_inputs_document_422(
    openapi_spec: dict[str, Any],
) -> None:
    for path, method, operation in iter_operations(openapi_spec):
        has_inputs = bool(
            operation.get("requestBody") or operation.get("parameters")
        )
        if has_inputs:
            responses = operation.get("responses", {})
            assert "422" in responses, (
                f"{method} {path} accepts input but documents no 422"
            )


def test_local_refs_resolve(openapi_spec: dict[str, Any]) -> None:
    refs: list[str] = []

    def collect(node: Any) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "$ref" and isinstance(value, str):
                    refs.append(value)
                else:
                    collect(value)
        elif isinstance(node, list):
            for item in node:
                collect(item)

    collect(openapi_spec)
    assert refs, "expected local $refs in the OpenAPI spec"
    for ref in refs:
        assert ref.startswith("#/"), f"non-local $ref: {ref}"
        node: Any = openapi_spec
        for part in ref[2:].split("/"):
            part = part.replace("~1", "/").replace("~0", "~")
            assert isinstance(node, dict) and part in node, (
                f"unresolvable $ref: {ref}"
            )
            node = node[part]
