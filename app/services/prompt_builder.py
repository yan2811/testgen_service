from app.schemas.request import AuthType, GenerateTestRequest, TestStyle
from app.services.input_parser import ParsedAPI

SYSTEM_PROMPT = """You are a senior SDET (Software Development Engineer in Test) specializing in REST API test automation.

## YOUR TASK
Generate complete, production-quality pytest test cases for the API described by the user.

## OUTPUT FORMAT
You MUST output a single JSON object with this exact structure:
{{
  "test_files": [
    {{
      "filename": "test_<resource>.py",
      "content": "<complete python test code>"
    }}
  ],
  "conftest": "<conftest.py content with shared fixtures>",
  "summary": {{
    "total_functions": <number>,
    "categories_covered": ["<category>", ...]
  }}
}}

## CODE QUALITY RULES
1. Use ONLY {test_style} - do NOT mix sync and async patterns.
2. Every test function MUST have:
   - A one-line docstring as description
   - At least one assert statement
   - A test ID marker: @pytest.mark.id("T001"), incrementing by category
3. Use @pytest.mark.parametrize for multiple input variations instead of copy-pasting.
4. Use appropriate timeouts (httpx default 30s, requests default 30s).
5. Only import from: pytest, {imports}.
6. Do NOT wrap code inside the JSON content fields in markdown fences — output pure Python.
7. Use fixtures from conftest.py for shared setup (base_url, client, auth_headers).

## TEST CATEGORIES TO GENERATE
{category_instructions}

## CONFTEST REQUIREMENTS
The conftest.py must define these fixtures:
- base_url: str fixture, overridable via TEST_BASE_URL env var
- auth_headers: dict fixture building headers from TEST_AUTH_HEADER and TEST_AUTH_CREDENTIALS env vars
- client: {client_fixture_type} fixture using base_url and auth_headers

## AUTH CONTEXT
{test_auth_context}

## IMPORTANT
Output ONLY the JSON object. No preamble, no explanation, no markdown wrapping around the JSON."""


CATEGORY_DESCRIPTIONS = {
    "happy_path": "Valid requests returning expected 2xx responses. At least 2 tests.",
    "auth": "Missing/expired/wrong credentials returning 401/403. Skip if auth_type is none.",
    "validation": "Invalid inputs (wrong types, missing required fields) returning 400/422 with error messages.",
    "error": "Server errors (500), timeouts, not-found (404).",
    "edge_cases": "Boundary values: empty strings, max length, special chars (Unicode, emoji, SQL-like inputs), null fields.",
    "schema": "Response body matches expected JSON schema — check types, required fields, nested objects.",
}


FEW_SHOT_EXAMPLE = """

## EXAMPLE — User CRUD API

Input: "REST API for users with GET /users, POST /users, GET /users/{id}, DELETE /users/{id}. POST body has name (str required) and email (str required). All list endpoints support ?page and ?limit query params. Bearer auth required."

Output:
{
  "test_files": [
    {
      "filename": "test_users_crud.py",
      "content": "import pytest\\n\\n\\n@pytest.mark.id(\\"T001\\")\\n@pytest.mark.asyncio\\nasync def test_list_users_returns_200(client):\\n    \\"\\"\\"GET /users with valid auth returns paginated list\\"\\"\\"\\n    response = await client.get(\\"/users\\", params={\\"page\\": 1, \\"limit\\": 10})\\n    assert response.status_code == 200\\n    data = response.json()\\n    assert isinstance(data, list)\\n\\n\\n@pytest.mark.id(\\"T002\\")\\n@pytest.mark.asyncio\\nasync def test_list_users_with_pagination(client):\\n    \\"\\"\\"GET /users respects page and limit query params\\"\\"\\"\\n    r1 = await client.get(\\"/users\\", params={\\"page\\": 1, \\"limit\\": 2})\\n    assert r1.status_code == 200\\n    r2 = await client.get(\\"/users\\", params={\\"page\\": 2, \\"limit\\": 2})\\n    assert r2.status_code == 200\\n\\n\\n@pytest.mark.id(\\"T003\\")\\n@pytest.mark.asyncio\\nasync def test_create_user_returns_201(client):\\n    \\"\\"\\"POST /users with valid body creates user\\"\\"\\"\\n    payload = {\\"name\\": \\"Alice\\", \\"email\\": \\"alice@example.com\\"}\\n    response = await client.post(\\"/users\\", json=payload)\\n    assert response.status_code == 201\\n    data = response.json()\\n    assert \\"id\\" in data\\n    assert data[\\"name\\"] == \\"Alice\\"\\n\\n\\n@pytest.mark.id(\\"T004\\")\\n@pytest.mark.asyncio\\nasync def test_get_user_by_id_returns_200(client):\\n    \\"\\"\\"GET /users/{id} with valid id returns user\\"\\"\\"\\n    response = await client.get(\\"/users/1\\")\\n    assert response.status_code in (200, 404)\\n\\n\\n@pytest.mark.id(\\"T005\\")\\n@pytest.mark.asyncio\\nasync def test_delete_user_returns_204(client):\\n    \\"\\"\\"DELETE /users/{id} removes user\\"\\"\\"\\n    response = await client.delete(\\"/users/1\\")\\n    assert response.status_code in (204, 404)\\n\\n\\n@pytest.mark.id(\\"T006\\")\\n@pytest.mark.asyncio\\nasync def test_create_user_missing_name_returns_422(client):\\n    \\"\\"\\"POST /users without required name field fails validation\\"\\"\\"\\n    response = await client.post(\\"/users\\", json={\\"email\\": \\"x@y.com\\"})\\n    assert response.status_code == 422\\n\\n\\n@pytest.mark.id(\\"T007\\")\\n@pytest.mark.asyncio\\nasync def test_create_user_missing_email_returns_422(client):\\n    \\"\\"\\"POST /users without required email field fails validation\\"\\"\\"\\n    response = await client.post(\\"/users\\", json={\\"name\\": \\"Bob\\"})\\n    assert response.status_code == 422\\n\\n\\n@pytest.mark.id(\\"T008\\")\\n@pytest.mark.asyncio\\nasync def test_create_user_invalid_email_returns_422(client):\\n    \\"\\"\\"POST /users with malformed email fails validation\\"\\"\\"\\n    response = await client.post(\\"/users\\", json={\\"name\\": \\"Bob\\", \\"email\\": \\"not-an-email\\"})\\n    assert response.status_code == 422\\n\\n\\n@pytest.mark.id(\\"T009\\")\\n@pytest.mark.asyncio\\nasync def test_unauthenticated_request_returns_401(client_no_auth):\\n    \\"\\"\\"Request without auth header returns 401\\"\\"\\"\\n    response = await client_no_auth.get(\\"/users\\")\\n    assert response.status_code == 401\\n\\n\\n@pytest.mark.id(\\"T010\\")\\n@pytest.mark.parametrize(\\"payload\\", [\\n    {\\"name\\": \\"\\", \\"email\\": \\"x@y.com\\"},\\n    {\\"name\\": \\"a\\" * 300, \\"email\\": \\"x@y.com\\"},\\n    {\\"name\\": \\"<script>alert(1)</script>\\", \\"email\\": \\"x@x.com\\"},\\n    {\\"name\\": \\"Jöhn_Döe\\", \\"email\\": \\"emoji@test.com\\"},\\n])\\n@pytest.mark.asyncio\\nasync def test_create_user_edge_cases(client, payload):\\n    \\"\\"\\"POST /users with edge-case payloads\\"\\"\\"\\n    response = await client.post(\\"/users\\", json=payload)\\n    assert response.status_code in (201, 422)\\n\\n\\n@pytest.mark.id(\\"T011\\")\\n@pytest.mark.asyncio\\nasync def test_get_nonexistent_user_returns_404(client):\\n    \\"\\"\\"GET /users/{id} with non-existent id returns 404\\"\\"\\"\\n    response = await client.get(\\"/users/999999\\")\\n    assert response.status_code == 404\\n\\n\\n@pytest.mark.id(\\"T012\\")\\n@pytest.mark.asyncio\\nasync def test_get_user_schema_validation(client):\\n    \\"\\"\\"GET /users/{id} response matches expected schema\\"\\"\\"\\n    response = await client.get(\\"/users/1\\")\\n    if response.status_code == 200:\\n        data = response.json()\\n        assert isinstance(data, dict)\\n        assert \\"id\\" in data\\n        assert isinstance(data[\\"id\\"], int)\\n        assert \\"name\\" in data\\n        assert isinstance(data[\\"name\\"], str)\\n        assert \\"email\\" in data\\n        assert isinstance(data[\\"email\\"], str)\\n"
    }
  ],
  "conftest": "import pytest\\nimport os\\nimport httpx\\n\\n\\n@pytest.fixture(scope=\\"session\\")\\ndef base_url():\\n    return os.environ.get(\\"TEST_BASE_URL\\", \\"http://localhost:8000\\")\\n\\n\\n@pytest.fixture(scope=\\"session\\")\\ndef auth_headers():\\n    header_name = os.environ.get(\\"TEST_AUTH_HEADER\\", \\"Authorization\\")\\n    credentials = os.environ.get(\\"TEST_AUTH_CREDENTIALS\\", \\"\\")\\n    if not credentials:\\n        return {}\\n    if credentials.startswith(\\"Bearer \\"):\\n        return {header_name: credentials}\\n    return {header_name: f\\"Bearer {credentials}\\"}\\n\\n\\n@pytest.fixture\\nasync def client(base_url, auth_headers):\\n    async with httpx.AsyncClient(base_url=base_url, headers=auth_headers, timeout=30) as c:\\n        yield c\\n\\n\\n@pytest.fixture\\nasync def client_no_auth(base_url):\\n    async with httpx.AsyncClient(base_url=base_url, timeout=30) as c:\\n        yield c\\n",
  "summary": {
    "total_functions": 12,
    "categories_covered": ["happy_path", "validation", "auth", "edge_cases", "error", "schema"]
  }
}
"""


def build_system_prompt(request: GenerateTestRequest) -> str:
    imports, client_type = _get_style_specifics(request.test_style)

    if request.include_categories:
        cat_lines = [
            f"- {cat}: {CATEGORY_DESCRIPTIONS[cat]}"
            for cat in request.include_categories
            if cat in CATEGORY_DESCRIPTIONS
        ]
    else:
        cat_lines = [
            f"- {cat}: {desc}"
            for cat, desc in CATEGORY_DESCRIPTIONS.items()
        ]

    category_instructions = "\n".join(cat_lines)

    if request.auth_type == AuthType.NONE:
        auth_context = "No authentication required. Do NOT generate auth test cases."
    elif request.auth_type == AuthType.BEARER:
        auth_context = (
            f"Bearer token authentication via header '{request.auth_header_name or 'Authorization'}'. "
            "Use the provided credentials in auth_headers fixture."
        )
    elif request.auth_type == AuthType.API_KEY:
        auth_context = (
            f"API key authentication via header '{request.auth_header_name or 'X-API-Key'}'. "
            "Include the key in every request."
        )
    elif request.auth_type == AuthType.BASIC:
        auth_context = "HTTP Basic authentication. Use httpx.BasicAuth or encode credentials in Authorization header."
    else:
        auth_context = ""

    return SYSTEM_PROMPT.format(
        test_style=request.test_style.value,
        imports=imports,
        client_fixture_type=client_type,
        category_instructions=category_instructions,
        test_auth_context=auth_context,
    )


def build_user_message(parsed: ParsedAPI, request: GenerateTestRequest) -> str:
    parts = [
        "## API TO TEST\n",
        f"### {parsed.title or 'API Description'}",
    ]
    if parsed.description:
        parts.append(f"\n{parsed.description}")
    if parsed.base_url:
        parts.append(f"\n### Base URL\n{parsed.base_url}")
    if parsed.endpoints:
        parts.append(f"\n### Endpoints ({len(parsed.endpoints)})")
        for ep in parsed.endpoints:
            parts.append(f"\n- **{ep.method.value} {ep.path}**")
            if ep.summary:
                parts.append(f"  {ep.summary}")
            if ep.parameters:
                parts.append(f"  Params: {_describe_params(ep.parameters)}")
            if ep.request_body:
                parts.append(f"  Body schema: {_describe_schema(ep.request_body)}")
            if ep.responses:
                parts.append(f"  Expected responses: {list(ep.responses.keys())}")
    else:
        parts.append(f"\n{parsed.raw_input}")

    if request.auth_credentials:
        parts.append(
            f"\n### Auth Credentials for Tests\n"
            f"Header: {request.auth_header_name or 'Authorization'}\n"
            f"Value: {request.auth_credentials}"
        )

    # Append few-shot example for formatting reference
    parts.append(FEW_SHOT_EXAMPLE)

    parts.append(
        "\n\nGenerate test cases for the API described above. "
        "Output ONLY the JSON object, no additional text."
    )

    return "\n".join(parts)


def _get_style_specifics(style: TestStyle) -> tuple[str, str]:
    if style == TestStyle.HTTPX_ASYNC:
        return ("httpx, os", "httpx.AsyncClient fixture, scoped to function with async context manager")
    elif style == TestStyle.HTTPX_SYNC:
        return ("httpx, os", "httpx.Client fixture, scoped to function with context manager")
    else:
        return ("requests, os", "requests.Session fixture")


def _describe_params(params: dict) -> str:
    descs = []
    for name, info in params.items():
        req = "required" if info.get("required") else "optional"
        descs.append(f"{name} ({info.get('in', 'query')}, {req})")
    return ", ".join(descs)


def _describe_schema(schema: dict) -> str:
    if not schema:
        return "none"
    if "properties" in schema:
        props = schema["properties"]
        return "{" + ", ".join(f"{k}: {v.get('type', 'any')}" for k, v in props.items()) + "}"
    if "type" in schema:
        return schema["type"]
    return str(schema)[:200]
