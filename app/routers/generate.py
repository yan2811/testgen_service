import logging

from fastapi import APIRouter

from app.schemas.request import GenerateTestRequest
from app.schemas.response import GenerateTestResponse, TestFile, TestSummary, UsageInfo
from app.services.input_parser import parse_input
from app.services.prompt_builder import build_system_prompt, build_user_message
from app.services.llm_client import LLMClient, LLMError
from app.services.code_validator import validate

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1", tags=["generate"])


@router.post("/generate", response_model=GenerateTestResponse)
async def generate_tests(req: GenerateTestRequest):
    try:
        parsed = parse_input(req.input_content, req.input_format, req.base_url)

        system_prompt = build_system_prompt(req)
        user_message = build_user_message(parsed, req)

        client = LLMClient(
            api_key=req.llm_api_key,
            provider=req.llm_provider,
            base_url=req.llm_base_url,
            default_model=req.model,
        )
        result = client.generate(
            system_prompt=system_prompt,
            user_message=user_message,
            model=req.model,
            max_tokens=req.max_tokens,
            temperature=req.temperature,
        )

        usage_raw = result.pop("_usage", {})
        usage = UsageInfo(**usage_raw)

        test_files = [TestFile(**tf) for tf in result.get("test_files", [])]
        conftest = result.get("conftest")
        summary_raw = result.get("summary", {})
        summary = TestSummary(
            total_functions=summary_raw.get("total_functions", len(test_files)),
            categories_covered=summary_raw.get("categories_covered", []),
        )

        validation = validate(test_files, conftest)

        return GenerateTestResponse(
            success=True,
            test_files=test_files,
            conftest=conftest,
            summary=summary,
            validation=validation,
            usage=usage,
        )

    except LLMError as e:
        logger.error("LLM error: %s", e)
        return GenerateTestResponse(success=False, error=str(e))

    except Exception as e:
        logger.exception("Unexpected error")
        return GenerateTestResponse(success=False, error=f"Internal error: {e}")
