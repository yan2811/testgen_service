import ast
import logging

from app.schemas.response import TestFile, ValidationResult

logger = logging.getLogger(__name__)


def validate(test_files: list[TestFile], conftest: str | None = None) -> ValidationResult:
    errors: list[str] = []
    warnings: list[str] = []

    all_content = [(tf.filename, tf.content) for tf in test_files]
    if conftest:
        all_content.append(("conftest.py", conftest))

    for filename, content in all_content:
        _check_file(filename, content, errors, warnings)

    return ValidationResult(
        is_valid_python=len(errors) == 0,
        errors=errors,
        warnings=warnings,
    )


def _check_file(filename: str, content: str, errors: list[str], warnings: list[str]):
    try:
        tree = ast.parse(content)
    except SyntaxError as e:
        errors.append(f"{filename}: line {e.lineno} — SyntaxError: {e.msg}")
        return

    test_funcs = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
    ]

    if not test_funcs:
        warnings.append(f"{filename}: No test functions found (expected def test_*)")

    for func in test_funcs:
        has_assert = any(isinstance(n, ast.Assert) for n in ast.walk(func))
        if not has_assert:
            warnings.append(f"{filename}: {func.name}() has no assert statement")

        # Check for bare except
        for node in ast.walk(func):
            if isinstance(node, ast.ExceptHandler) and node.type is None:
                warnings.append(f"{filename}: {func.name}() uses bare except — prefer specific exceptions")

    # Check top-level imports
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                imports.add(node.module.split(".")[0])

    prohibited = {"selenium", "playwright"}
    found_prohibited = imports & prohibited
    if found_prohibited:
        warnings.append(f"{filename}: Imports unexpected libraries: {found_prohibited}")
