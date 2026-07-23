from __future__ import annotations

import socket
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Sequence
from urllib.parse import urlencode

from urllib.error import HTTPError, URLError

from .http import _get_json, _http_error_message


class UsageError(RuntimeError):
    """Error legible producido al consultar Usage/Costs de OpenAI."""


def _quota_matcher(
    quota_groups: Mapping[str, Mapping[str, Any]],
) -> Sequence[tuple]:
    aliases: List[tuple] = []
    for group_name, group in quota_groups.items():
        for alias in group.get("models", []):
            clean = str(alias).strip()
            if clean:
                aliases.append((clean, str(group_name)))
    aliases.sort(key=lambda item: len(item[0]), reverse=True)
    return aliases


def _classify_model(model: str, matcher: Sequence[tuple]) -> str | None:
    for alias, group_name in matcher:
        if model == alias or model.startswith(alias + "-"):
            return group_name
    return None


def fetch_openai_org_usage(
    admin_api_key: str,
    quota_groups: Mapping[str, Mapping[str, Any]],
    *,
    usage_url: str = "https://api.openai.com/v1/organization/usage/completions",
    costs_url: str = "https://api.openai.com/v1/organization/costs",
    timeout: float = 30.0,
) -> Dict[str, Any]:
    key = admin_api_key.strip()
    if not key:
        raise UsageError("OPENAI_ADMIN_KEY está vacía.")

    now_utc = datetime.now(timezone.utc)
    day_start = now_utc.replace(hour=0, minute=0, second=0, microsecond=0)
    start_time = int(day_start.timestamp())
    usage_end_time = max(start_time + 1, int(now_utc.timestamp()) + 1)
    costs_end_time = start_time + 86_400

    usage_query = urlencode(
        [
            ("start_time", start_time),
            ("end_time", usage_end_time),
            ("bucket_width", "1d"),
            ("limit", 1),
            ("group_by", "model"),
        ]
    )
    costs_query = urlencode(
        [
            ("start_time", start_time),
            ("end_time", costs_end_time),
            ("bucket_width", "1d"),
            ("limit", 1),
        ]
    )

    usage_payload = _get_json(f"{usage_url}?{usage_query}", key, timeout)
    costs_payload: Dict[str, Any] = {"data": []}
    warnings: List[str] = []
    try:
        costs_payload = _get_json(f"{costs_url}?{costs_query}", key, timeout)
    except UsageError as exc:
        warnings.append(f"No se pudo consultar Costs: {exc}")

    total_input = 0
    total_output = 0
    total_requests = 0
    by_model: Dict[str, Dict[str, int]] = {}

    for bucket in usage_payload.get("data", []) or []:
        if not isinstance(bucket, dict):
            continue
        for result in bucket.get("results", []) or []:
            if not isinstance(result, dict):
                continue
            model = str(result.get("model") or "(sin modelo)")
            input_tokens = int(result.get("input_tokens") or 0)
            output_tokens = int(result.get("output_tokens") or 0)
            requests = int(result.get("num_model_requests") or 0)
            total_input += input_tokens
            total_output += output_tokens
            total_requests += requests
            row = by_model.setdefault(
                model, {"input_tokens": 0, "output_tokens": 0, "requests": 0}
            )
            row["input_tokens"] += input_tokens
            row["output_tokens"] += output_tokens
            row["requests"] += requests

    matcher = _quota_matcher(quota_groups)
    quota_result: Dict[str, Dict[str, Any]] = {}
    for group_name, group in quota_groups.items():
        limit = max(0, int(group.get("limit", 0)))
        quota_result[str(group_name)] = {
            "label": str(group.get("label", group_name)),
            "limit": limit,
            "used": 0,
            "percentage": 0.0,
        }

    model_rows: List[Dict[str, Any]] = []
    for model, values in by_model.items():
        group_name = _classify_model(model, matcher)
        total = values["input_tokens"] + values["output_tokens"]
        if group_name in quota_result:
            quota_result[group_name]["used"] += total
        model_rows.append(
            {
                "model": model,
                "input_tokens": values["input_tokens"],
                "output_tokens": values["output_tokens"],
                "total_tokens": total,
                "requests": values["requests"],
                "quota_group": group_name,
            }
        )

    for group in quota_result.values():
        limit = int(group["limit"])
        group["percentage"] = (float(group["used"]) / limit * 100.0) if limit else 0.0

    model_rows.sort(key=lambda row: int(row["total_tokens"]), reverse=True)

    costs_by_currency: Dict[str, float] = {}
    for bucket in costs_payload.get("data", []) or []:
        if not isinstance(bucket, dict):
            continue
        for result in bucket.get("results", []) or []:
            if not isinstance(result, dict):
                continue
            amount = result.get("amount") or {}
            if not isinstance(amount, dict):
                continue
            currency = str(amount.get("currency") or "usd").lower()
            value = float(amount.get("value") or 0.0)
            costs_by_currency[currency] = costs_by_currency.get(currency, 0.0) + value

    return {
        "day_utc": day_start.date().isoformat(),
        "updated_at": now_utc.isoformat(timespec="seconds"),
        "input_tokens": total_input,
        "output_tokens": total_output,
        "total_tokens": total_input + total_output,
        "requests": total_requests,
        "cost_usd": costs_by_currency.get("usd", 0.0),
        "costs_by_currency": costs_by_currency,
        "warnings": warnings,
        "quotas": quota_result,
        "models": model_rows,
    }


