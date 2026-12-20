"""OpenRouter adapter for OrchestrationBench's async model interface."""
import asyncio
import http.client
import json
import os
import time
from pathlib import Path
from urllib.parse import urlsplit

SETTINGS = json.loads((Path(__file__).parent / 'config/openrouter.yaml').read_text())


def send(url, headers, body, timeout):
    # No automatic redirects, proxy auth, client logging or additional retries.
    u = urlsplit(url)
    if u.scheme == 'https':
        client = http.client.HTTPSConnection
    elif u.scheme == 'http' and u.hostname in ('localhost', '127.0.0.1', '::1'):
        client = http.client.HTTPConnection
    else:
        raise ValueError('Use HTTPS or a loopback test endpoint')
    conn = client(u.hostname, u.port, timeout=timeout)
    try:
        conn.request('GET' if body is None else 'POST', u.path, body, headers)
        response = conn.getresponse()
        return response.status, response.read() if response.status == 200 else b''
    finally:
        conn.close()


def request(path, payload=None):
    base = os.getenv('OR_BENCH_URL') or SETTINGS['base_url']
    body = None if payload is None else json.dumps(payload).encode()
    key = os.getenv('OPENROUTER_API_KEY')
    if not key:
        raise RuntimeError('OPENROUTER_API_KEY required')
    headers = {'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'}
    try:
        for attempt in range(2):
            status, data = send(base.rstrip('/') + path, headers, body, 120)
            if status == 200:
                result = json.loads(data)
                if key in data.decode() or key in json.dumps(result, ensure_ascii=False):
                    break
                return result
            if attempt or not (status == 429 or 500 <= status < 600):
                break
            time.sleep(20)
    except Exception:
        status = 'transport or JSON error'
    del key, headers
    raise RuntimeError(f'OpenRouter request failed ({status})')


def catalog(run):
    file = run / 'models.json'
    if not file.exists():
        rows = request('/models')['data']
        file.write_text(json.dumps(rows))
    return json.loads(file.read_text())


def cost(price, incoming, outgoing, cached):
    normal = float(price['prompt'])
    read = normal if price.get('input_cache_read') is None else float(price['input_cache_read'])
    return (incoming - cached) * normal + cached * read + outgoing * float(price['completion'])


class Router:
    handles_retries = True

    def __init__(self, cfg, token_callback=None):
        self.model_name = cfg['model']
        self.folder = Path(cfg['folder'])
        self.role = cfg['role']
        self.callback = token_callback
        self.params = dict(model=self.model_name, temperature=cfg['temperature'])
        if cfg.get('reasoning_effort'):
            self.params['reasoning'] = {'effort': cfg['reasoning_effort']}
        self.price = next(m['pricing'] for m in catalog(self.folder.parent) if m['id'] == self.model_name)

    async def initialize(self):
        pass

    async def close(self):
        pass

    async def generate_chat_response(self, messages, **kwargs):
        role = 'sub' if 'tools' in kwargs else self.role
        payload = {**self.params, **kwargs, 'messages': messages}
        start = time.monotonic()
        row = dict(model=self.model_name, role=role, incoming=0, outgoing=0, cached=0, cost=0, ok=False)
        try:
            data = await asyncio.to_thread(request, '/chat/completions', payload)
            usage = data.get('usage') or {}
            incoming = usage.get('prompt_tokens') or 0
            outgoing = usage.get('completion_tokens') or 0
            cached = (usage.get('prompt_tokens_details') or {}).get('cached_tokens') or 0
            usd = cost(self.price, incoming, outgoing, cached)
            row.update(incoming=incoming, outgoing=outgoing, cached=cached, cost=usd, metered=bool(usage))
            if self.callback:
                self.callback(self.model_name, incoming, outgoing, usd)
            message = data['choices'][0]['message']
            if not message.get('content') and not message.get('tool_calls'):
                raise RuntimeError('Empty completion')
            row['ok'] = True
            return message['content'] if role == 'judge' else message
        finally:
            row['seconds'] = time.monotonic() - start
            with (self.folder / 'calls.jsonl').open('a') as log:
                log.write(json.dumps(row) + '\n')
