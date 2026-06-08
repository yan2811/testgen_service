from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class InputFormat(str, Enum):
    OPENAPI = "openapi"
    CURL = "curl"
    NATURAL_LANGUAGE = "natural"


class TestStyle(str, Enum):
    __test__ = False
    REQUESTS = "requests"
    HTTPX_SYNC = "httpx_sync"
    HTTPX_ASYNC = "httpx_async"


class AuthType(str, Enum):
    NONE = "none"
    BEARER = "bearer"
    API_KEY = "api_key"
    BASIC = "basic"


TEST_CATEGORIES = ["happy_path", "auth", "validation", "error", "edge_cases", "schema"]


class GenerateTestRequest(BaseModel):
    # LLM config — caller provides their own key
    llm_api_key: str = Field(
        ..., min_length=1, description="Your LLM API key (DeepSeek, Anthropic, etc.)"
    )
    llm_provider: str = Field(
        default="deepseek", description="'deepseek' or 'anthropic'"
    )
    llm_base_url: str = Field(
        default="https://api.deepseek.com", description="API base URL for the provider"
    )
    model: str = Field(default="deepseek-chat", description="Model name")

    # API description
    input_content: str = Field(
        ...,
        min_length=10,
        max_length=200_000,
        description="Raw API description: OpenAPI spec, curl command, or natural language",
    )
    input_format: InputFormat = Field(description="How to interpret input_content")

    # Test config
    base_url: Optional[str] = Field(default=None, description="Override base URL for tests")
    auth_type: AuthType = Field(default=AuthType.NONE)
    auth_header_name: Optional[str] = Field(default=None, description="e.g. X-API-Key")
    auth_credentials: Optional[str] = Field(
        default=None, description="Token/key — masked in logs"
    )
    test_style: TestStyle = Field(default=TestStyle.HTTPX_ASYNC)
    include_categories: Optional[list[str]] = Field(
        default=None, description=f"Subset of {TEST_CATEGORIES}, omit for all"
    )
    max_tokens: int = Field(default=8192, ge=512, le=32_000)
    temperature: float = Field(default=0.1, ge=0.0, le=1.0)
