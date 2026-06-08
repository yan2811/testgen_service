import shlex
import re
from dataclasses import dataclass, field
from enum import Enum

import yaml

from app.schemas.request import InputFormat


class HTTPMethod(str, Enum):
    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    DELETE = "DELETE"
    PATCH = "PATCH"
    HEAD = "HEAD"
    OPTIONS = "OPTIONS"


@dataclass
class ParsedEndpoint:
    method: HTTPMethod
    path: str
    summary: str = ""
    parameters: dict = field(default_factory=dict)
    request_body: dict | None = None
    responses: dict = field(default_factory=dict)
    headers: dict = field(default_factory=dict)
    auth_required: bool = False


@dataclass
class ParsedAPI:
    title: str = ""
    description: str = ""
    base_url: str = ""
    endpoints: list[ParsedEndpoint] = field(default_factory=list)
    raw_input: str = ""


def parse_input(content: str, fmt: InputFormat, base_url: str | None = None) -> ParsedAPI:
    if fmt == InputFormat.OPENAPI:
        return _parse_openapi(content, base_url)
    elif fmt == InputFormat.CURL:
        return _parse_curl(content, base_url)
    else:
        return _parse_natural(content, base_url)


def _parse_openapi(content: str, base_url: str | None = None) -> ParsedAPI:
    try:
        spec = yaml.safe_load(content)
    except yaml.YAMLError:
        spec = _try_parse_json(content)
    if spec is None:
        return ParsedAPI(raw_input=content, description="Failed to parse OpenAPI spec")

    api = ParsedAPI(
        title=spec.get("info", {}).get("title", ""),
        description=spec.get("info", {}).get("description", ""),
        raw_input=content,
    )

    servers = spec.get("servers", [])
    if base_url:
        api.base_url = base_url
    elif servers:
        api.base_url = servers[0].get("url", "")

    paths = spec.get("paths", {})
    for path, methods in paths.items():
        if not isinstance(methods, dict):
            continue
        for method, details in methods.items():
            if method.upper() not in HTTPMethod.__members__:
                continue
            ep = ParsedEndpoint(
                method=HTTPMethod(method.upper()),
                path=path,
                summary=details.get("summary", ""),
                parameters=_extract_params(details.get("parameters", [])),
                responses=_extract_responses(details.get("responses", {})),
            )
            req_body = details.get("requestBody")
            if req_body:
                ep.request_body = _extract_schema(req_body)
            sec = details.get("security", [])
            if sec:
                ep.auth_required = True
            api.endpoints.append(ep)

    return api


def _try_parse_json(content: str) -> dict | None:
    import json
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        return None


def _extract_params(params: list) -> dict:
    result = {}
    for p in params:
        name = p.get("name", "")
        result[name] = {
            "in": p.get("in", "query"),
            "required": p.get("required", False),
            "schema": p.get("schema", {}),
            "description": p.get("description", ""),
        }
    return result


def _extract_responses(responses: dict) -> dict:
    result = {}
    for code, detail in responses.items():
        result[code] = _extract_schema(detail) if isinstance(detail, dict) else {}
    return result


def _extract_schema(obj: dict) -> dict:
    content = obj.get("content", {})
    json_content = content.get("application/json", {})
    return json_content.get("schema", {})


def _parse_curl(content: str, base_url: str | None = None) -> ParsedAPI:
    try:
        tokens = shlex.split(content.strip())
    except ValueError:
        tokens = content.strip().split()

    method = "GET"
    url = ""
    headers: dict[str, str] = {}
    body: str | None = None
    auth_required = False

    i = 0
    while i < len(tokens):
        t = tokens[i]
        if t == "-X" or t == "--request":
            if i + 1 < len(tokens):
                method = tokens[i + 1].upper()
                i += 1
        elif t == "-H" or t == "--header":
            if i + 1 < len(tokens):
                hv = tokens[i + 1]
                if ":" in hv:
                    k, v = hv.split(":", 1)
                    headers[k.strip()] = v.strip()
                i += 1
        elif t == "-d" or t == "--data" or t == "--data-raw":
            if i + 1 < len(tokens):
                body = tokens[i + 1]
                if method == "GET":
                    method = "POST"
                i += 1
        elif t == "-u" or t == "--user":
            auth_required = True
            if i + 1 < len(tokens):
                i += 1
        elif t.startswith("-"):
            if i + 1 < len(tokens) and not tokens[i + 1].startswith("-"):
                i += 1
        elif t.startswith("http://") or t.startswith("https://"):
            url = t
        elif t == "curl":
            pass
        else:
            if not url and not t.startswith("-"):
                url = t
        i += 1

    # Check if any header looks like an Authorization header
    for k in headers:
        if k.lower() in ("authorization", "x-api-key", "api-key"):
            auth_required = True
            break

    if base_url:
        url = base_url

    method_enum = HTTPMethod[method] if method in HTTPMethod.__members__ else HTTPMethod.GET

    ep = ParsedEndpoint(
        method=method_enum,
        path=url,
        summary=f"curl: {method} {url}",
        headers=headers,
        request_body=({"raw": body} if body else None),
        auth_required=auth_required,
    )

    return ParsedAPI(
        title="Curl Import",
        description=f"Parsed from curl command",
        base_url=url,
        endpoints=[ep],
        raw_input=content,
    )


def _parse_natural(content: str, base_url: str | None = None) -> ParsedAPI:
    url_match = re.search(r'https?://[^\s]+', content)
    inferred_url = url_match.group(0) if url_match else ""
    return ParsedAPI(
        title="Natural Language API Description",
        description=content,
        base_url=base_url or inferred_url,
        raw_input=content,
    )
