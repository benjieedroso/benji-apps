import base64
import hashlib
import hmac
import time

import requests
from django.conf import settings

# Polar API version this integration was written against (2026-10).
API_VERSION = '2026-10'


class PolarError(Exception):
    pass


def _api_base():
    server = str(getattr(settings, 'POLAR_SERVER', 'production')).lower()
    if server == 'sandbox':
        return 'https://sandbox-api.polar.sh'
    return 'https://api.polar.sh'


def _request(method, path, payload=None, timeout=20):
    token = getattr(settings, 'POLAR_ACCESS_TOKEN', '')
    if not token:
        raise PolarError('Polar API token is not configured.')
    try:
        resp = requests.request(
            method,
            f'{_api_base()}{path}',
            json=payload,
            headers={
                'Authorization': f'Bearer {token}',
                'Content-Type': 'application/json',
                'Accept': 'application/json',
            },
            timeout=timeout,
        )
    except requests.RequestException as exc:
        raise PolarError(f'Could not reach Polar: {exc}') from exc
    if resp.status_code >= 400:
        try:
            detail = resp.json().get('detail') or resp.text[:300]
        except ValueError:
            detail = resp.text[:300]
        raise PolarError(f'Polar API error ({resp.status_code}): {detail}')
    try:
        return resp.json()
    except ValueError as exc:
        raise PolarError('Polar returned a non-JSON response.') from exc


def create_checkout(*, product_id, customer_email, success_url, return_url,
                    metadata=None, external_customer_id=None):
    """Create a hosted Polar checkout session and return the response dict (has `url`)."""
    payload = {
        'products': [product_id],
        'customer_email': customer_email,
        'success_url': success_url,
        'return_url': return_url,
        'metadata': metadata or {},
        'allow_discount_codes': True,
    }
    if external_customer_id:
        payload['external_customer_id'] = external_customer_id
    data = _request('POST', '/v1/checkouts/', payload)
    if not data.get('url'):
        raise PolarError('Polar did not return a checkout URL.')
    return data


def create_customer_session(*, customer_id, return_url):
    """Return a URL to Polar's hosted customer portal (manage/cancel/update card)."""
    data = _request('POST', '/v1/customer-sessions/', {
        'customer_id': customer_id,
        'return_url': return_url,
    })
    url = data.get('customer_portal_url')
    if not url:
        raise PolarError('Polar did not return a customer portal URL.')
    return url


def verify_webhook(secret, headers, body, tolerance=None):
    """Verify a Polar webhook using the Standard Webhooks scheme.

    Signature = base64(HMAC-SHA256(key, "{webhook-id}.{webhook-timestamp}.{body}")).
    Secrets generated on/after 2026-09-08 are `whsec_<base64>` and the key is the
    base64-decoded bytes. Older endpoints used the raw `whsec_...` string as the key,
    so both are accepted.
    """
    if not secret:
        return False
    msg_id = headers.get('webhook-id', '')
    timestamp = headers.get('webhook-timestamp', '')
    signature_header = headers.get('webhook-signature', '')
    if not msg_id or not timestamp or not signature_header:
        return False
    try:
        ts = int(timestamp)
    except (TypeError, ValueError):
        return False
    if tolerance is None:
        tolerance = int(getattr(settings, 'POLAR_WEBHOOK_TOLERANCE', 300))
    if abs(time.time() - ts) > tolerance:
        return False
    if isinstance(body, str):
        body = body.encode('utf-8')
    signed = msg_id.encode('utf-8') + b'.' + str(timestamp).encode('utf-8') + b'.' + body

    keys = []
    if secret.startswith('whsec_'):
        raw = secret[len('whsec_'):]
        try:
            keys.append(base64.b64decode(raw + '=' * (-len(raw) % 4)))
        except Exception:  # noqa: BLE001 - fall through to the legacy key
            pass
    keys.append(secret.encode('utf-8'))

    provided = [
        part.strip()[3:]
        for part in signature_header.split()
        if part.strip().startswith('v1,')
    ]
    if not provided:
        return False
    for key in keys:
        expected = base64.b64encode(hmac.new(key, signed, hashlib.sha256).digest()).decode('ascii')
        for sig in provided:
            if hmac.compare_digest(expected, sig):
                return True
    return False
