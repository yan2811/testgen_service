import pytest
import os


@pytest.fixture
def sample_openapi_yaml():
    path = os.path.join(os.path.dirname(__file__), "fixtures", "sample_openapi.yaml")
    with open(path, encoding="utf-8") as f:
        return f.read()


@pytest.fixture
def sample_curl():
    return 'curl -X POST https://api.example.com/users -H "Content-Type: application/json" -H "Authorization: Bearer test123" -d \'{"name":"Alice","email":"alice@example.com"}\''


@pytest.fixture
def sample_natural():
    return "REST API at https://httpbin.org — GET /json returns a JSON object, POST /post echoes any JSON body."
