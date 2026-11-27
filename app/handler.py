"""AWS serverless AI agent platform — Lambda handler.

Design:
- API Gateway (HTTP API) -> Lambda -> Bedrock (pluggable) -> DynamoDB / S3.
- Demo mode is the default: no live model call, no AWS AI spend, no secrets.
  Set AGENT_MODE=bedrock and BEDROCK_MODEL_ID to call Amazon Bedrock at runtime.
- Guardrails are enforced before any model call: input length, max tokens,
  and a per-request cost cap (env vars). Nothing here is a measured result;
  limits below are design targets, labelled as such.
- Structured JSON logging to CloudWatch Logs. No secrets are logged.
"""

import json
import logging
import os
import time
import uuid
from datetime import datetime, timezone

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# --- Guardrails (env vars, with safe defaults) -------------------------------
MAX_PROMPT_CHARS = int(os.environ.get("MAX_PROMPT_CHARS", "4000"))
MAX_TOKENS = int(os.environ.get("MAX_TOKENS", "1024"))
# Design target, not a measured cost: reject a request whose estimated
# cost would exceed this USD cap. The estimate is deliberately conservative.
MAX_COST_USD_PER_REQUEST = float(os.environ.get("MAX_COST_USD_PER_REQUEST", "0.05"))
# Conservative design-target price used only for the cap estimate.
ESTIMATED_USD_PER_1K_TOKENS = float(os.environ.get("ESTIMATED_USD_PER_1K_TOKENS", "0.01"))
AGENT_MODE = os.environ.get("AGENT_MODE", "demo").lower()
BEDROCK_MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "")
TABLE_NAME = os.environ.get("DYNAMODB_TABLE", "")
BUCKET_NAME = os.environ.get("S3_BUCKET", "")

ALLOWED_MODES = {"demo", "bedrock"}


def _log(event, **fields):
    """Structured JSON log line — safe to ship to CloudWatch Logs."""
    record = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "service": "ai-agent-platform",
        **fields,
    }
    # Never log the prompt or any secret.
    logger.info(json.dumps(record))
    return record


def _response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def _validate(body):
    """Validate the request body. Returns (prompt, error_message)."""
    if not isinstance(body, dict):
        return None, "Request body must be a JSON object."
    prompt = body.get("prompt")
    if not isinstance(prompt, str) or not prompt.strip():
        return None, "Field 'prompt' is required and must be a non-empty string."
    prompt = prompt.strip()
    if len(prompt) > MAX_PROMPT_CHARS:
        return None, (
            f"Prompt is too long: {len(prompt)} characters, "
            f"maximum is {MAX_PROMPT_CHARS}."
        )
    return prompt, None


def _estimate_cost_usd(prompt_chars, max_tokens):
    # Rough, conservative estimate: ~4 chars per token, input + output.
    est_tokens = (prompt_chars / 4.0) + max_tokens
    return (est_tokens / 1000.0) * ESTIMATED_USD_PER_1K_TOKENS


def _demo_reply(prompt):
    """Deterministic demo reply — no model call, no cost, no secrets."""
    return (
        "Demo mode: I received your request and did not call a live model. "
        "Your prompt was "
        f"{len(prompt)} characters. "
        "Set AGENT_MODE=bedrock and BEDROCK_MODEL_ID to enable a live "
        "Amazon Bedrock call, with the same guardrails applied first."
    )


def _bedrock_reply(prompt):
    """Live Bedrock call. Only reached when AGENT_MODE=bedrock.

    The boto3 import is inside the function so the demo path has no
    dependency on a live model, and so the module imports cleanly locally.
    """
    if not BEDROCK_MODEL_ID:
        raise ValueError("BEDROCK_MODEL_ID is not set.")
    import boto3

    client = boto3.client("bedrock-runtime")
    response = client.converse(
        modelId=BEDROCK_MODEL_ID,
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"maxTokens": MAX_TOKENS},
    )
    parts = response["output"]["message"]["content"]
    return "".join(p.get("text", "") for p in parts if isinstance(p, dict))


def _persist(request_id, prompt_chars, reply_chars, mode):
    """Best-effort persistence. Failures are logged, never fatal.

    In a deployed stack this writes a metadata-only record (no prompt text)
    to DynamoDB and, when configured, to S3. Locally / in demo mode the
    env vars are unset, so this is a no-op.
    """
    if not TABLE_NAME and not BUCKET_NAME:
        return
    try:
        import boto3

        if TABLE_NAME:
            boto3.resource("dynamodb").Table(TABLE_NAME).put_item(
                Item={
                    "request_id": request_id,
                    "ts": datetime.now(timezone.utc).isoformat(),
                    "mode": mode,
                    "prompt_chars": prompt_chars,
                    "reply_chars": reply_chars,
                }
            )
    except Exception as exc:  # noqa: BLE001 - persistence must not fail a reply
        _log("persist_failed", request_id=request_id, error=str(exc))


def handler(event, context=None):
    """Lambda entry point. `event` is the API Gateway HTTP API payload."""
    request_id = str(uuid.uuid4())
    started = time.monotonic()
    try:
        raw_body = event.get("body") or "{}"
        body = json.loads(raw_body) if isinstance(raw_body, str) else raw_body
    except (json.JSONDecodeError, TypeError):
        _log("invalid_json", request_id=request_id)
        return _response(400, {"error": "Request body must be valid JSON."})

    prompt, error = _validate(body)
    if error:
        _log("validation_failed", request_id=request_id, error=error)
        return _response(400, {"error": error})

    if AGENT_MODE not in ALLOWED_MODES:
        _log("bad_mode", request_id=request_id, mode=AGENT_MODE)
        return _response(
            500, {"error": "Server misconfiguration: AGENT_MODE is not valid."}
        )

    est_cost = _estimate_cost_usd(len(prompt), MAX_TOKENS)
    if est_cost > MAX_COST_USD_PER_REQUEST:
        _log(
            "cost_cap_exceeded",
            request_id=request_id,
            estimated_cost_usd=round(est_cost, 4),
            cap_usd=MAX_COST_USD_PER_REQUEST,
        )
        return _response(
            429,
            {"error": "Request would exceed the per-request cost cap. Shorten the prompt."},
        )

    try:
        reply = _demo_reply(prompt) if AGENT_MODE == "demo" else _bedrock_reply(prompt)
    except Exception as exc:  # noqa: BLE001 - surface a clean error, log the cause
        _log("model_call_failed", request_id=request_id, mode=AGENT_MODE, error=str(exc))
        return _response(502, {"error": "The model call failed. Try again."})

    _persist(request_id, len(prompt), len(reply), AGENT_MODE)
    elapsed_ms = round((time.monotonic() - started) * 1000)
    _log(
        "request_completed",
        request_id=request_id,
        mode=AGENT_MODE,
        prompt_chars=len(prompt),
        reply_chars=len(reply),
        estimated_cost_usd=round(est_cost, 4),
        duration_ms=elapsed_ms,
    )
    return _response(
        200,
        {
            "request_id": request_id,
            "mode": AGENT_MODE,
            "reply": reply,
            "duration_ms": elapsed_ms,
        },
    )
