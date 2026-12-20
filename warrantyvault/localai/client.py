"""Tiny client for a local, OpenAI-compatible llama.cpp server (fully offline)."""
import json
import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


class AIUnavailable(Exception):
    """The local model server is not configured, not running, or failed."""


def base_url():
    return str(getattr(settings, 'AI_BASE_URL', '') or '').rstrip('/')


def is_enabled():
    return bool(getattr(settings, 'AI_ENABLED', False) and base_url())


def _max_tokens():
    return int(getattr(settings, 'AI_MAX_TOKENS', 220))


def _payload(system, user, max_tokens, temperature, stream):
    return {
        'model': getattr(settings, 'AI_MODEL_NAME', 'local'),
        'messages': [
            {'role': 'system', 'content': system},
            {'role': 'user', 'content': user},
        ],
        'max_tokens': max_tokens or _max_tokens(),
        'temperature': temperature,
        'stream': stream,
    }


def _timeout():
    return int(getattr(settings, 'AI_TIMEOUT', 90))


def chat(system, user, max_tokens=None, temperature=0.3):
    """Return the full completion as a string. Raises AIUnavailable on any problem."""
    if not is_enabled():
        raise AIUnavailable('Local AI is disabled on this deployment.')
    payload = _payload(system, user, max_tokens, temperature, False)
    try:
        resp = requests.post(
            f'{base_url()}/v1/chat/completions', json=payload, timeout=_timeout(),
        )
        resp.raise_for_status()
        data = resp.json()
        content = data['choices'][0]['message']['content']
    except (requests.RequestException, KeyError, IndexError, ValueError) as exc:
        logger.warning('Local AI request failed: %s', exc)
        raise AIUnavailable('Local AI is not responding.') from exc
    return str(content).strip()


def stream_chat(system, user, max_tokens=None, temperature=0.3):
    """Yield text deltas as the model writes them (SSE from llama.cpp's server)."""
    if not is_enabled():
        raise AIUnavailable('Local AI is disabled on this deployment.')
    payload = _payload(system, user, max_tokens, temperature, True)
    try:
        resp = requests.post(
            f'{base_url()}/v1/chat/completions',
            json=payload,
            stream=True,
            timeout=(_timeout(), 120),
        )
        resp.raise_for_status()
    except requests.RequestException as exc:
        logger.warning('Local AI stream failed: %s', exc)
        raise AIUnavailable('Local AI is not responding.') from exc

    try:
        for raw in resp.iter_lines(decode_unicode=True):
            if not raw or not raw.startswith('data: '):
                continue
            chunk = raw[6:]
            if chunk.strip() == '[DONE]':
                break
            try:
                delta = json.loads(chunk)['choices'][0].get('delta', {}).get('content') or ''
            except (ValueError, KeyError, IndexError):
                continue
            if delta:
                yield delta
    finally:
        resp.close()


def stream_response(system, user, max_tokens=None, temperature=0.3):
    """A streaming HTTP response that types the answer out as the local model writes it."""
    from django.http import StreamingHttpResponse

    def generate():
        produced = False
        try:
            for piece in stream_chat(system, user, max_tokens=max_tokens, temperature=temperature):
                produced = True
                yield piece
        except AIUnavailable:
            yield (
                '\n\n[The local AI is not running. Start it with the ai/start-ai script '
                '(start-ai.bat on Windows, start-ai.sh on Linux/macOS) and try again.]'
            )
            return
        if not produced:
            yield '[The local model returned an empty answer. Try again.]'

    response = StreamingHttpResponse(generate(), content_type='text/plain; charset=utf-8')
    response['Cache-Control'] = 'no-store'
    response['X-Accel-Buffering'] = 'no'
    return response
