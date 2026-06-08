from typing import Optional

from pydantic import BaseModel, Field


class TestFile(BaseModel):
    __test__ = False
    filename: str = Field(description="e.g. test_users_api.py")
    content: str = Field(description="Generated pytest code")


class TestSummary(BaseModel):
    total_functions: int
    categories_covered: list[str]


class ValidationResult(BaseModel):
    is_valid_python: bool
    errors: list[str] = []
    warnings: list[str] = []


class UsageInfo(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0


class GenerateTestResponse(BaseModel):
    success: bool
    test_files: list[TestFile] = []
    conftest: Optional[str] = None
    summary: Optional[TestSummary] = None
    validation: Optional[ValidationResult] = None
    usage: Optional[UsageInfo] = None
    error: Optional[str] = None
