from app.schemas.request import InputFormat
from app.services.input_parser import parse_input, HTTPMethod


class TestOpenAPIParsing:
    def test_parses_title_and_description(self, sample_openapi_yaml):
        api = parse_input(sample_openapi_yaml, InputFormat.OPENAPI)
        assert api.title == "Sample User API"
        assert "user management" in api.description

    def test_parses_base_url_from_servers(self, sample_openapi_yaml):
        api = parse_input(sample_openapi_yaml, InputFormat.OPENAPI)
        assert api.base_url == "http://localhost:8000"

    def test_parses_endpoints(self, sample_openapi_yaml):
        api = parse_input(sample_openapi_yaml, InputFormat.OPENAPI)
        assert len(api.endpoints) == 3

        methods = {f"{ep.method.value} {ep.path}" for ep in api.endpoints}
        assert "GET /users" in methods
        assert "POST /users" in methods
        assert "GET /users/{id}" in methods

    def test_parses_parameters(self, sample_openapi_yaml):
        api = parse_input(sample_openapi_yaml, InputFormat.OPENAPI)
        get_users = next(ep for ep in api.endpoints if ep.path == "/users" and ep.method == HTTPMethod.GET)
        assert "page" in get_users.parameters
        assert "limit" in get_users.parameters

    def test_parses_auth_requirement(self, sample_openapi_yaml):
        api = parse_input(sample_openapi_yaml, InputFormat.OPENAPI)
        post_users = next(ep for ep in api.endpoints if ep.method == HTTPMethod.POST)
        assert post_users.auth_required is True

    def test_override_base_url(self, sample_openapi_yaml):
        api = parse_input(sample_openapi_yaml, InputFormat.OPENAPI, base_url="https://override.example.com")
        assert api.base_url == "https://override.example.com"

    def test_invalid_openapi_returns_raw(self):
        api = parse_input("not: valid: yaml: [", InputFormat.OPENAPI)
        assert api.raw_input == "not: valid: yaml: ["


class TestCurlParsing:
    def test_parses_get_curl(self):
        api = parse_input('curl https://api.example.com/users', InputFormat.CURL)
        assert len(api.endpoints) == 1
        assert api.endpoints[0].method == HTTPMethod.GET
        assert api.endpoints[0].path == "https://api.example.com/users"

    def test_parses_post_with_data(self, sample_curl):
        api = parse_input(sample_curl, InputFormat.CURL)
        ep = api.endpoints[0]
        assert ep.method == HTTPMethod.POST
        assert ep.headers.get("Content-Type") == "application/json"
        assert ep.auth_required is True

    def test_parses_headers(self):
        api = parse_input('curl -H "X-Custom: value" https://api.example.com', InputFormat.CURL)
        ep = api.endpoints[0]
        assert ep.headers.get("X-Custom") == "value"


class TestNaturalLanguage:
    def test_passes_through_raw(self, sample_natural):
        api = parse_input(sample_natural, InputFormat.NATURAL_LANGUAGE)
        assert api.raw_input == sample_natural
        assert api.base_url == "https://httpbin.org"

    def test_no_url_defaults_empty(self):
        api = parse_input("Some API description without a URL", InputFormat.NATURAL_LANGUAGE)
        assert api.base_url == ""
