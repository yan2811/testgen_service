from app.schemas.request import AuthType, GenerateTestRequest, InputFormat, TestStyle
from app.services.prompt_builder import build_system_prompt, build_user_message
from app.services.input_parser import parse_input


def _make_req(**overrides):
    defaults = {
        "llm_api_key": "sk-test",
        "input_content": "GET /users",
        "input_format": InputFormat.NATURAL_LANGUAGE,
    }
    defaults.update(overrides)
    return GenerateTestRequest(**defaults)


class TestSystemPrompt:
    def test_includes_test_style(self):
        prompt = build_system_prompt(_make_req())
        assert "httpx_async" in prompt

    def test_includes_all_categories_by_default(self):
        prompt = build_system_prompt(_make_req())
        assert "happy_path" in prompt
        assert "auth" in prompt
        assert "validation" in prompt
        assert "edge_cases" in prompt

    def test_restricts_to_selected_categories(self):
        req = _make_req(include_categories=["happy_path", "error"])
        prompt = build_system_prompt(req)
        assert "happy_path" in prompt
        assert "error" in prompt
        assert "schema" not in prompt

    def test_no_auth_context_when_none(self):
        prompt = build_system_prompt(_make_req())
        assert "No authentication required" in prompt

    def test_bearer_auth_context(self):
        req = _make_req(auth_type=AuthType.BEARER, auth_header_name="Authorization",
                        auth_credentials="test-token")
        prompt = build_system_prompt(req)
        assert "Bearer token" in prompt

    def test_requests_style_imports(self):
        req = _make_req(test_style=TestStyle.REQUESTS)
        prompt = build_system_prompt(req)
        assert "requests" in prompt
        assert "Session" in prompt


class TestUserMessage:
    def test_includes_parsed_info(self, sample_openapi_yaml):
        req = _make_req(input_content=sample_openapi_yaml, input_format=InputFormat.OPENAPI)
        parsed = parse_input(sample_openapi_yaml, InputFormat.OPENAPI)
        msg = build_user_message(parsed, req)
        assert "Sample User API" in msg
        assert "GET /users" in msg
        assert "POST /users" in msg

    def test_includes_auth_credentials(self):
        req = _make_req(auth_type=AuthType.BEARER, auth_credentials="secret123")
        parsed = parse_input("GET /users", InputFormat.NATURAL_LANGUAGE)
        msg = build_user_message(parsed, req)
        assert "secret123" in msg

    def test_includes_few_shot_example(self):
        req = _make_req()
        parsed = parse_input("GET /users", InputFormat.NATURAL_LANGUAGE)
        msg = build_user_message(parsed, req)
        assert "EXAMPLE" in msg
        assert "test_users_crud.py" in msg
