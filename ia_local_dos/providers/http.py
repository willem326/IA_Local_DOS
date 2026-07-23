from __future__ import annotations

import json
import socket
from typing import Any, Dict, Iterator
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class ProviderError(RuntimeError):
    """Error legible producido al comunicarse con un proveedor."""


def _http_error_message(exc: HTTPError) -> str:
    try:
        raw = exc.read().decode("utf-8", errors="replace")
    except Exception:
        raw = ""
    if raw:
        try:
            payload = json.loads(raw)
            error = payload.get("error", payload)
            if isinstance(error, dict):
                message = error.get("message") or error.get("type")
                if message:
                    return f"HTTP {exc.code}: {message}"
            return f"HTTP {exc.code}: {raw[:500]}"
        except json.JSONDecodeError:
            return f"HTTP {exc.code}: {raw[:500]}"
    return f"HTTP {exc.code}: {exc.reason}"


def _iter_sse_data(response: Any, stop_event: Any) -> Iterator[str]:
    data_lines = []
    for raw_line in response:
        if stop_event.is_set():
            return
        line = raw_line.decode("utf-8", errors="replace").rstrip("\r\n")
        if not line:
            if data_lines:
                yield "\n".join(data_lines)
                data_lines.clear()
            continue
        if line.startswith(":"):
            continue
        if line.startswith("data:"):
            data_lines.append(line[5:].lstrip())
    if data_lines and not stop_event.is_set():
        yield "\n".join(data_lines)


def _post_sse(
    url: str,
    api_key: str,
    payload: Dict[str, Any],
    timeout: float,
    stop_event: Any,
) -> Iterator[Dict[str, Any]]:
    request = Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
            "User-Agent": "IA-Local-DOS/0.3",
            "Connection": "close",
        },
        method="POST",
    )
    with urlopen(request, timeout=timeout) as response:
        for data in _iter_sse_data(response, stop_event):
            if data == "[DONE]":
                return
            try:
                event = json.loads(data)
            except json.JSONDecodeError:
                continue
            if isinstance(event, dict):
                yield event


def _get_json(url: str, api_key: str, timeout: float) -> Dict[str, Any]:
    request = Request(
        url,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "IA-Local-DOS/0.3",
            "Connection": "close",
        },
        method="GET",
    )
    try:
        with urlopen(request, timeout=max(3.0, float(timeout))) as response:
            raw_bytes = response.read(8 * 1024 * 1024 + 1)
        if len(raw_bytes) > 8 * 1024 * 1024:
            from .usage import UsageError
            raise UsageError("OpenAI devolvió una respuesta de uso demasiado grande.")
        raw = raw_bytes.decode("utf-8", errors="replace")
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            from .usage import UsageError
            raise UsageError("OpenAI devolvió una respuesta de uso inesperada.")
        return payload
    except HTTPError as exc:
        from .usage import UsageError
        raise UsageError(_http_error_message(exc)) from exc
    except (socket.timeout, TimeoutError) as exc:
        from .usage import UsageError
        raise UsageError(
            f"La consulta a OpenAI excedió {int(max(3.0, float(timeout)))} segundos."
        ) from exc
    except URLError as exc:
        from .usage import UsageError
        reason = getattr(exc, "reason", exc)
        if isinstance(reason, (socket.timeout, TimeoutError)):
            raise UsageError(
                f"La consulta a OpenAI excedió {int(max(3.0, float(timeout)))} segundos."
            ) from exc
        raise UsageError(f"Error de conexión al consultar uso: {reason}") from exc
    except json.JSONDecodeError as exc:
        from .usage import UsageError
        raise UsageError("OpenAI devolvió JSON inválido al consultar uso.") from exc
