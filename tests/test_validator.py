from app.schemas.response import TestFile
from app.services.code_validator import validate


class TestCodeValidator:
    def test_valid_code_passes(self):
        test_files = [
            TestFile(
                filename="test_api.py",
                content="import pytest\n\n\ndef test_ok():\n    assert True\n",
            )
        ]
        result = validate(test_files)
        assert result.is_valid_python is True
        assert len(result.errors) == 0

    def test_syntax_error_detected(self):
        test_files = [
            TestFile(
                filename="test_bad.py",
                content="def test_bad(\n    this is not python",
            )
        ]
        result = validate(test_files)
        assert result.is_valid_python is False
        assert len(result.errors) == 1
        assert "SyntaxError" in result.errors[0]

    def test_warning_when_no_test_function(self):
        test_files = [
            TestFile(
                filename="test_empty.py",
                content="import pytest\n\nx = 1\n",
            )
        ]
        result = validate(test_files)
        assert result.is_valid_python is True
        assert any("No test functions" in w for w in result.warnings)

    def test_warning_when_no_assert(self):
        test_files = [
            TestFile(
                filename="test_noassert.py",
                content="import pytest\n\n\ndef test_nothing():\n    pass\n",
            )
        ]
        result = validate(test_files)
        assert result.is_valid_python is True
        assert any("no assert" in w for w in result.warnings)

    def test_validates_conftest(self):
        test_files: list[TestFile] = []
        conftest = "import pytest\n\n@pytest.fixture\ndef client():\n    pass\n"
        result = validate(test_files, conftest)
        assert result.is_valid_python is True

    def test_multiple_files(self):
        test_files = [
            TestFile(
                filename="test_a.py",
                content="def test_one():\n    assert True\n",
            ),
            TestFile(
                filename="test_b.py",
                content="def test_two():\n    assert False\n",
            ),
        ]
        result = validate(test_files)
        assert result.is_valid_python is True
