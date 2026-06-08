import json
import logging
import re
import time

import anthropic
from openai import OpenAI

logger = logging.getLogger(__name__)


class LLMError(Exception):
    pass


class LLMClient:
    def __init__(self, api_key: str, provider: str = "deepseek",
                 base_url: str = "https://api.deepseek.com",
                 default_model: str = "deepseek-chat",
                 max_retries: int = 3):
        self.provider = provider
        self.max_retries = max_retries

        if provider == "deepseek":
            self.client = OpenAI(api_key=api_key, base_url=base_url)
            self.default_model = default_model or "deepseek-chat"
        else:
            self.client = anthropic.Anthropic(api_key=api_key)
            self.default_model = default_model or "claude-sonnet-4-20250514"

    def generate(self, system_prompt: str, user_message: str, model: str = "",
                 max_tokens: int = 8192, temperature: float = 0.1) -> dict:
        model = model or self.default_model
        if self.provider == "deepseek":
            return self._generate_deepseek(system_prompt, user_message, model, max_tokens, temperature)
        else:
            return self._generate_anthropic(system_prompt, user_message, model, max_tokens, temperature)

    def _generate_deepseek(self, system_prompt: str, user_message: str, model: str,
                           max_tokens: int, temperature: float) -> dict:
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ]

        for attempt in range(self.max_retries):
            try:
                response = self.client.chat.completions.create(
                    model=model,
                    messages=messages,
                    max_tokens=max_tokens,
                    temperature=temperature,
                )
                raw = response.choices[0].message.content
                result = _extract_json(raw)

                if attempt > 0:
                    logger.info("DeepSeek call succeeded on attempt %d", attempt + 1)

                usage = response.usage
                result["_usage"] = {
                    "input_tokens": usage.prompt_tokens,
                    "output_tokens": usage.completion_tokens,
                    "cache_read_tokens": getattr(usage, "prompt_cache_hit_tokens", 0),
                    "cache_write_tokens": getattr(usage, "prompt_cache_miss_tokens", 0),
                }
                return result

            except (json.JSONDecodeError, ValueError) as e:
                logger.warning("JSON extraction failed on attempt %d: %s", attempt + 1, e)
                if attempt < self.max_retries - 1:
                    user_message += (
                        "\n\nVALIDATION ERROR: Your last response was not valid JSON. "
                        "You MUST output ONLY a valid JSON object, no explanation or markdown wrapping."
                    )
                    messages[-1] = {"role": "user", "content": user_message}
                else:
                    raise LLMError("Failed to extract valid JSON from DeepSeek response after all retries.")

            except Exception as e:
                if _is_rate_limit(e):
                    wait = 2 ** attempt
                    logger.warning("Rate limited, retrying in %ds (attempt %d/%d)",
                                   wait, attempt + 1, self.max_retries)
                    if attempt < self.max_retries - 1:
                        time.sleep(wait)
                    else:
                        raise LLMError("DeepSeek API rate limited. Please try again later.")
                else:
                    logger.error("DeepSeek API error: %s", e)
                    raise LLMError(f"DeepSeek API error: {e}")

        raise LLMError("Max retries exceeded")

    def _generate_anthropic(self, system_prompt: str, user_message: str, model: str,
                            max_tokens: int, temperature: float) -> dict:
        system_blocks = [{
            "type": "text",
            "text": system_prompt,
            "cache_control": {"type": "ephemeral"},
        }]

        for attempt in range(self.max_retries):
            try:
                response = self.client.messages.create(
                    model=model,
                    max_tokens=max_tokens,
                    system=system_blocks,
                    messages=[{"role": "user", "content": user_message}],
                    temperature=temperature,
                )
                raw = response.content[0].text
                result = _extract_json(raw)

                if attempt > 0:
                    logger.info("Claude call succeeded on attempt %d", attempt + 1)

                result["_usage"] = {
                    "input_tokens": response.usage.input_tokens,
                    "output_tokens": response.usage.output_tokens,
                    "cache_read_tokens": getattr(response.usage, "cache_read_input_tokens", 0),
                    "cache_write_tokens": getattr(response.usage, "cache_creation_input_tokens", 0),
                }
                return result

            except anthropic.RateLimitError:
                wait = 2 ** attempt
                logger.warning("Rate limited, retrying in %ds (attempt %d/%d)",
                               wait, attempt + 1, self.max_retries)
                if attempt < self.max_retries - 1:
                    time.sleep(wait)
                else:
                    raise LLMError("Claude API rate limited. Please try again later.")

            except (json.JSONDecodeError, ValueError) as e:
                logger.warning("JSON extraction failed on attempt %d: %s", attempt + 1, e)
                if attempt < self.max_retries - 1:
                    user_message += (
                        "\n\nVALIDATION ERROR: Your last response was not valid JSON. "
                        "You MUST output ONLY a valid JSON object, no explanation or markdown wrapping."
                    )
                else:
                    raise LLMError("Failed to extract valid JSON from Claude response after all retries.")

            except anthropic.APIStatusError as e:
                logger.error("Anthropic API error: %s", e)
                raise LLMError(f"Claude API error: {e}")

        raise LLMError("Max retries exceeded")


def _is_rate_limit(e: Exception) -> bool:
    msg = str(e).lower()
    return any(kw in msg for kw in ("rate limit", "rate_limit", "429", "too many requests"))


def _extract_json(text: str) -> dict:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    match = re.search(r'```json\s*([\s\S]*?)\s*```', text)
    if match:
        return json.loads(match.group(1))

    match = re.search(r'```\s*([\s\S]*?)\s*```', text)
    if match:
        return json.loads(match.group(1))

    match = re.search(r'\{[\s\S]*\}', text)
    if match:
        return json.loads(match.group(0))

    raise ValueError("Could not extract valid JSON from response")
