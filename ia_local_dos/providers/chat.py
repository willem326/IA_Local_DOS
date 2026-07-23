from __future__ import annotations

import socket
from typing import Any, Dict, Iterable, Iterator, List, Mapping, MutableMapping, Optional
from urllib.error import HTTPError, URLError

from .http import ProviderError, _http_error_message, _post_sse


def _extract_text(content: Any) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        pieces = []
        for item in content:
            if isinstance(item, str):
                pieces.append(item)
            elif isinstance(item, dict):
                text = item.get("text")
                if isinstance(text, str):
                    pieces.append(text)
        return "".join(pieces)
    return str(content)


def _selected_endpoint(provider_config: Mapping[str, Any], model: str) -> str:
    configured = {
        str(item).strip()
        for item in provider_config.get("responses_models", [])
        if str(item).strip()
    }
    if model in configured:
        return "responses"
    if str(provider_config.get("api_mode", "auto")).lower() == "responses":
        return "responses"
    return "chat_completions"


def _stream_chat_completions(
    provider_config: Mapping[str, Any],
    api_key: str,
    model: str,
    messages: List[Dict[str, str]],
    generation_config: Mapping[str, Any],
    stop_event: Any,
    outcome: MutableMapping[str, Any],
) -> Iterator[str]:
    url = str(provider_config.get("chat_completions_url", "")).strip()
    if not url:
        raise ProviderError("El proveedor no tiene chat_completions_url.")

    timeout = float(generation_config.get("request_timeout_seconds", 180))
    payload: Dict[str, Any] = {
        "model": model,
        "messages": messages,
        "stream": True,
    }
    if provider_config.get("supports_temperature", False):
        payload["temperature"] = float(generation_config.get("temperature", 0.7))

    max_tokens = int(generation_config.get("max_output_tokens", 0) or 0)
    token_parameter = provider_config.get("max_tokens_parameter")
    if token_parameter and max_tokens > 0:
        payload[str(token_parameter)] = max_tokens

    extra_body = provider_config.get("extra_body")
    if isinstance(extra_body, dict):
        payload.update(extra_body)

    outcome.update(
        endpoint="chat_completions",
        status="in_progress",
        finish_reason=None,
        incomplete_reason=None,
    )

    for event in _post_sse(url, api_key, payload, timeout, stop_event):
        choices = event.get("choices") or []
        if not choices:
            continue
        choice = choices[0] if isinstance(choices[0], dict) else {}
        finish_reason = choice.get("finish_reason")
        if finish_reason:
            outcome["finish_reason"] = str(finish_reason)
        delta = choice.get("delta") or {}
        if isinstance(delta, dict):
            text = _extract_text(delta.get("content"))
            if text:
                yield text

    if stop_event.is_set():
        outcome["status"] = "cancelled"
    elif outcome.get("finish_reason") in {"length", "content_filter"}:
        outcome["status"] = "incomplete"
        outcome["incomplete_reason"] = outcome.get("finish_reason")
    else:
        outcome["status"] = "completed"


def _responses_input(messages: List[Dict[str, str]]) -> tuple:
    instructions = []
    input_messages: List[Dict[str, str]] = []
    for message in messages:
        role = str(message.get("role", "user"))
        content = str(message.get("content", ""))
        if role == "system":
            if content.strip():
                instructions.append(content)
            continue
        if role not in {"user", "assistant", "developer"}:
            role = "user"
        input_messages.append({"role": role, "content": content})
    return "\n\n".join(instructions), input_messages


def _stream_responses(
    provider_config: Mapping[str, Any],
    api_key: str,
    model: str,
    messages: List[Dict[str, str]],
    generation_config: Mapping[str, Any],
    stop_event: Any,
    outcome: MutableMapping[str, Any],
) -> Iterator[str]:
    url = str(
        provider_config.get("responses_url", "https://api.openai.com/v1/responses")
    ).strip()
    if not url:
        raise ProviderError("El proveedor no tiene responses_url.")

    timeout = float(generation_config.get("request_timeout_seconds", 180))
    instructions, input_messages = _responses_input(messages)
    payload: Dict[str, Any] = {
        "model": model,
        "input": input_messages,
        "stream": True,
    }
    previous_response_id = str(generation_config.get("previous_response_id") or "").strip()
    if previous_response_id:
        payload["previous_response_id"] = previous_response_id
    context_management = generation_config.get("context_management")
    if isinstance(context_management, list) and context_management:
        payload["context_management"] = context_management
    if instructions:
        payload["instructions"] = instructions

    max_tokens = int(generation_config.get("max_output_tokens", 0) or 0)
    if max_tokens > 0:
        payload["max_output_tokens"] = max_tokens

    extra_body = provider_config.get("responses_extra_body")
    if isinstance(extra_body, dict):
        payload.update(extra_body)

    outcome.update(
        endpoint="responses",
        status="in_progress",
        finish_reason=None,
        incomplete_reason=None,
        response_id=None,
    )

    for event in _post_sse(url, api_key, payload, timeout, stop_event):
        event_type = str(event.get("type") or "")
        response = event.get("response")
        if isinstance(response, dict) and response.get("id"):
            outcome["response_id"] = str(response.get("id"))
        event_id = str(event.get("id") or "")
        if event_id.startswith("resp_"):
            outcome["response_id"] = event_id
        if event_type in {"response.output_text.delta", "response.refusal.delta"}:
            text = _extract_text(event.get("delta"))
            if text:
                yield text
            continue

        if event_type in {"response.completed", "response.incomplete", "response.failed"}:
            response = event.get("response") or {}
            if not isinstance(response, dict):
                response = {}
            status = str(response.get("status") or "")
            if status:
                outcome["status"] = status
            elif event_type == "response.completed":
                outcome["status"] = "completed"
            elif event_type == "response.incomplete":
                outcome["status"] = "incomplete"
            elif event_type == "response.failed":
                outcome["status"] = "failed"
            incomplete = response.get("incomplete_details") or {}
            if isinstance(incomplete, dict) and incomplete.get("reason"):
                outcome["incomplete_reason"] = str(incomplete.get("reason"))
            error = response.get("error") or {}
            if event_type == "response.failed" or status == "failed":
                if isinstance(error, dict):
                    message = error.get("message") or error.get("code")
                else:
                    message = str(error)
                raise ProviderError(f"Responses API falló: {message or 'error desconocido'}")
            continue

        if event_type == "error":
            error = event.get("error") or event
            if isinstance(error, dict):
                message = error.get("message") or error.get("code")
            else:
                message = str(error)
            raise ProviderError(f"Responses API: {message or 'error desconocido'}")

    if stop_event.is_set():
        outcome["status"] = "cancelled"
    elif outcome.get("status") == "incomplete" or outcome.get("incomplete_reason"):
        outcome["status"] = "incomplete"
    elif outcome.get("status") in {None, "", "in_progress", "queued"}:
        outcome["status"] = "completed"


def stream_chat(
    provider_config: Dict[str, Any],
    api_key: str,
    model: str,
    messages: List[Dict[str, str]],
    generation_config: Dict[str, Any],
    stop_event: Any,
    outcome: Optional[MutableMapping[str, Any]] = None,
) -> Iterable[str]:
    if not api_key.strip():
        raise ProviderError("La API key está vacía.")

    result = outcome if outcome is not None else {}
    endpoint = _selected_endpoint(provider_config, model)

    try:
        if endpoint == "responses":
            yield from _stream_responses(
                provider_config,
                api_key,
                model,
                messages,
                generation_config,
                stop_event,
                result,
            )
            return

        try:
            yield from _stream_chat_completions(
                provider_config,
                api_key,
                model,
                messages,
                generation_config,
                stop_event,
                result,
            )
        except (ProviderError, HTTPError) as exc:
            message = _http_error_message(exc) if isinstance(exc, HTTPError) else str(exc)
            text = message.lower()
            responses_url = str(provider_config.get("responses_url", "")).strip()
            requires_responses = (
                "responses endpoint" in text
                or "v1/responses" in text
                or "responses api" in text
            )
            if responses_url and requires_responses and not stop_event.is_set():
                result.clear()
                yield from _stream_responses(
                    provider_config,
                    api_key,
                    model,
                    messages,
                    generation_config,
                    stop_event,
                    result,
                )
            elif isinstance(exc, HTTPError):
                raise ProviderError(message) from exc
            else:
                raise
    except HTTPError as exc:
        raise ProviderError(_http_error_message(exc)) from exc
    except (socket.timeout, TimeoutError) as exc:
        raise ProviderError("La solicitud excedió el tiempo máximo.") from exc
    except URLError as exc:
        reason = getattr(exc, "reason", exc)
        if isinstance(reason, (socket.timeout, TimeoutError)):
            raise ProviderError("La solicitud excedió el tiempo máximo.") from exc
        raise ProviderError(f"Error de conexión: {reason}") from exc
    except ProviderError:
        raise
    except Exception as exc:
        detail = str(exc).strip() or exc.__class__.__name__
        raise ProviderError(f"{exc.__class__.__name__}: {detail}") from exc
