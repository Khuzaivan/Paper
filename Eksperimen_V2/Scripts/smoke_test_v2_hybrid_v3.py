"""T-Nose V2: OpenCode CLI + OpenRouter; synthetic JSON smoke test, no script retries."""
import argparse
import json
import time
import shutil
import subprocess
import tempfile
import os
import queue
import threading
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
import requests
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent
PROVIDERS = {
    'OpenRouter': ('https://openrouter.ai/api/v1', 'OPENROUTER_API_KEY'),
}
MODELS = [
    ('OpenCode', 'opencode/big-pickle'),
    ('OpenCode', 'opencode/iceman-free'),
    ('OpenCode', 'opencode/mimo-v2.6-flash-free'),
    ('OpenRouter', 'z-ai/glm-5.3:free'),
    ('OpenRouter', 'nvidia/nemotron-3-ultra-550b-a55b:free'),
]
PROMPT = 'Return only the JSON object {"status":"OK"}. Do not add markdown or explanation.'


def zero_price(model):
    pricing = model.get('pricing') or {}
    try:
        return all(Decimal(str(pricing[k])) == 0 for k in ('prompt', 'completion')) and all(
            Decimal(str(v)) == 0 for k, v in pricing.items() if k not in ('discount',) and v is not None
        )
    except (KeyError, InvalidOperation, TypeError, ValueError):
        return False


def status_for(code):
    return {401: 'auth_error', 403: 'access_denied', 402: 'payment_required', 429: 'rate_limit', 404: 'not_found', 400: 'bad_request'}.get(code, 'provider_error' if code >= 500 else 'http_error')


def check(provider, model_id, key, catalog, catalog_error):
    result = {'provider': provider, 'requested_model': model_id}
    if catalog_error:
        return dict(result, status=catalog_error)
    if model_id not in catalog:
        return dict(result, status='not_listed')
    model = catalog[model_id]
    if model.get('active') is False:
        return dict(result, status='inactive')
    if provider == 'OpenRouter' and (not model_id.endswith(':free') or not zero_price(model)):
        return dict(result, status='free_price_not_verified')
    base, _ = PROVIDERS[provider]
    headers = {'Authorization': 'Bearer ' + key}
    payload = {'model': model_id, 'messages': [{'role': 'user', 'content': PROMPT}], 'max_tokens': 1024, 'stream': False}
    if provider == 'OpenRouter':
        payload['provider'] = {'allow_fallbacks': True, 'max_price': {'prompt': 0, 'completion': 0}}
    start = time.perf_counter()
    try:
        response = requests.post(base + '/chat/completions', headers=headers, json=payload, timeout=(10, 90), allow_redirects=False)
        result['http_status'] = response.status_code
        result['retry_after'] = response.headers.get('Retry-After')
        if not response.ok or response.status_code >= 300:
            try:
                error = response.json().get('error') or {}
                metadata = error.get('metadata') or {}
                # Record only coarse diagnostics, not raw server text or secrets.
                message = ' '.join(str(v) for v in (error.get('message', ''), metadata.get('raw', ''))).lower()
                provider_name = metadata.get('provider_name')
                if isinstance(provider_name, str) and len(provider_name) <= 80 and provider_name.replace(' ', '').replace('-', '').replace('_', '').replace('.', '').isalnum():
                    result['error_provider'] = provider_name
                if response.status_code == 429:
                    result['rate_limit_hint'] = ('upstream' if 'upstream' in message or provider_name else
                        'daily_limit' if 'daily' in message or 'per day' in message else
                        'minute_limit' if 'per minute' in message else 'unspecified')
            except (ValueError, TypeError, AttributeError):
                pass
            return dict(result, status=status_for(response.status_code))
        body = response.json()
        if not isinstance(body, dict) or body.get('error'):
            return dict(result, status='provider_error')
        result.update(returned_model=body.get('model'), routed_provider=body.get('provider'))
        result['reported_cost'] = (body.get('usage') or {}).get('cost')
        if result['reported_cost'] is not None and Decimal(str(result['reported_cost'])) != 0:
            return dict(result, status='nonzero_reported_cost')
        choices = body.get('choices') or []
        if not choices or not isinstance(choices[0], dict):
            return dict(result, status='empty_response')
        choice = choices[0]
        content = (choice.get('message') or {}).get('content')
        result['finish_reason'] = choice.get('finish_reason')
        if not isinstance(content, str) or not content.strip():
            return dict(result, status='empty_response')
        try:
            parsed = json.loads(content)
        except ValueError:
            return dict(result, status='invalid_json')
        if parsed != {'status': 'OK'}:
            return dict(result, status='unexpected_json')
        return dict(result, status='ok')
    except requests.Timeout:
        return dict(result, status='timeout')
    except requests.RequestException:
        return dict(result, status='network_error')
    except (ValueError, TypeError, AttributeError, InvalidOperation):
        return dict(result, status='invalid_api_response')
    finally:
        # Latency is added by caller for all cases.
        pass


def get_catalog(provider, key):
    if not key:
        return {}, 'missing_key'
    try:
        response = requests.get(PROVIDERS[provider][0] + '/models', headers={'Authorization': 'Bearer ' + key}, timeout=(10, 30), allow_redirects=False)
        if not response.ok or response.status_code >= 300:
            return {}, 'catalog_' + status_for(response.status_code)
        rows = response.json()['data']
        return {m['id']: m for m in rows}, None
    except requests.Timeout:
        return {}, 'catalog_timeout'
    except requests.RequestException:
        return {}, 'catalog_network_error'
    except (ValueError, KeyError, TypeError, AttributeError):
        return {}, 'catalog_invalid_response'



def parse_cli(stdout, stderr, returncode):
    events = []
    for line in stdout.splitlines():
        if not line.strip():
            continue
        try:
            e = json.loads(line)
        except ValueError:
            return 'invalid_event_stream', None
        if not isinstance(e, dict):
            return 'invalid_event_stream', None
        events.append(e)
    if any(e.get('type') in ('tool_use', 'tool') or (e.get('part') or {}).get('type') == 'tool' for e in events):
        return 'tool_activity', None
    if any(e.get('type') == 'error' for e in events) or returncode != 0:
        return 'execution_error', None
    parts = {}
    for e in events:
        if e.get('type') == 'text':
            part = e.get('part') or {}
            parts[part.get('id', str(len(parts)))] = part.get('text', '')
    finishes = [e.get('part') or {} for e in events if e.get('type') == 'step_finish']
    if not finishes or finishes[-1].get('reason') != 'stop':
        return 'incomplete_response', None
    if any(f.get('cost', 0) != 0 for f in finishes):
        return 'nonzero_reported_cost', None
    try:
        parsed = json.loads('\n'.join(parts.values()))
    except (ValueError, TypeError):
        return 'invalid_json', None
    return ('ok' if parsed == {'status': 'OK'} else 'unexpected_json'), parsed


def cli_error(line):
    lower = line.lower()
    if any(x in lower for x in ('free usage limit reached', 'free usage exceeded', 'free usage limit')):
        return 'quota_error'
    if any(x in lower for x in ('your balance is empty', 'insufficient balance')):
        return 'billing_error'
    return None


def check_cli(model_id, timeout):
    result = {'provider': 'OpenCode', 'requested_model': model_id}
    exe = shutil.which('opencode')
    if not exe:
        return dict(result, status='cli_not_found')
    # Synthetic prompt only; temporary working directory is not a security sandbox.
    with tempfile.TemporaryDirectory(prefix='tnose-v2-smoke-', ignore_cleanup_errors=True) as work:
        cmd = [exe, 'run', '--pure', '--title', 'Smoke Test V2', '-m', model_id,
               '--format', 'json', '--print-logs', '--log-level', 'INFO', PROMPT]
        try:
            child = subprocess.Popen(cmd, cwd=work, stdin=subprocess.DEVNULL,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        except OSError:
            return dict(result, status='cli_start_error')
        q = queue.Queue()
        def reader(name, stream):
            try:
                for line in iter(stream.readline, b''):
                    q.put((name, line))
            finally:
                q.put((name, None))
        for name in ('stdout', 'stderr'):
            threading.Thread(target=reader, args=(name, getattr(child, name)), daemon=True).start()
        def stop():
            if child.poll() is not None:
                return
            if os.name == 'nt':
                try:
                    subprocess.run(['taskkill', '/PID', str(child.pid), '/T', '/F'],
                                   capture_output=True, timeout=5)
                except (OSError, subprocess.TimeoutExpired):
                    pass
            if child.poll() is None:
                child.kill()
        buffers = {'stdout': [], 'stderr': []}
        closed = set()
        failure = None
        deadline = time.monotonic() + timeout
        try:
            while len(closed) < 2 or child.poll() is None:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    failure = 'timeout'
                    break
                try:
                    name, line = q.get(timeout=min(.2, remaining))
                except queue.Empty:
                    continue
                if line is None:
                    closed.add(name)
                    continue
                decoded = line.decode('utf-8', errors='replace')
                buffers[name].append(decoded)
                failure = cli_error(decoded)
                if name == 'stdout' and not failure:
                    try:
                        e = json.loads(decoded)
                        if isinstance(e, dict) and (e.get('type') in ('tool_use', 'tool') or (e.get('part') or {}).get('type') == 'tool'):
                            failure = 'tool_activity'
                    except (ValueError, AttributeError):
                        pass
                if failure:
                    break
            if failure:
                stop()
            child.wait(timeout=5)
        except KeyboardInterrupt:
            stop()
            raise
        except subprocess.TimeoutExpired:
            stop()
            failure = failure or 'timeout'
        result['returncode'] = child.returncode
        if failure:
            return dict(result, status=failure)
        status, parsed = parse_cli(''.join(buffers['stdout']), ''.join(buffers['stderr']), child.returncode)
        # Do not save raw stderr, session IDs, credentials or arbitrary model text.
        return dict(result, status=status, json_matches=(parsed == {'status': 'OK'}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--timeout', type=int, default=90, help='OpenCode timeout in seconds per model.')
    parser.add_argument('--openrouter-only', action='store_true', help='Test only the two OpenRouter candidates.')
    args = parser.parse_args()
    if args.timeout < 1:
        parser.error('--timeout must be positive')
    env = dotenv_values(ROOT / '.env')
    keys = {p: (env.get(k) or '').strip() for p, (_, k) in PROVIDERS.items()}
    catalogs = {p: get_catalog(p, keys[p]) for p in PROVIDERS}
    results = []
    out = ROOT / 'Logs' / ('smoke_test_' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ') + '.json')
    out.parent.mkdir(parents=True, exist_ok=True)
    selected = [m for m in MODELS if not args.openrouter_only or m[0] == 'OpenRouter']
    for provider, model_id in selected:
        print(f'Testing {provider} | {model_id}', flush=True)
        start = time.perf_counter()
        if provider == 'OpenCode':
            result = check_cli(model_id, args.timeout)
        else:
            catalog, error = catalogs[provider]
            result = check(provider, model_id, keys[provider], catalog, error)
        result['elapsed_seconds'] = round(time.perf_counter() - start, 3)
        results.append(result)
        print(f"  {result['status']} | {result['elapsed_seconds']} s", flush=True)
        out.write_text(json.dumps({'test': 'synthetic_json_smoke_hybrid_v3', 'results': results}, indent=2), encoding='utf-8')
    print(f"\nPassed: {sum(r['status'] == 'ok' for r in results)}/{len(selected)}")
    print('Log:', out)
    print('No API keys are written to the log.')


if __name__ == '__main__':
    main()
