"""Minimal client for the Unravel editor MCP server (stateless JSON-RPC over HTTP).

    python mcp.py <tool> '<json args>'        call one tool, print the text result
    python mcp.py <tool> @args.json           arguments from a file

The port comes from UNRAVEL_MCP_PORT (default 27182, the editor's own). Image results are saved to
shots/<tool>_<n>.png and their path is printed.
"""
import base64
import json
import os
import sys
import time
import urllib.request

PORT = int(os.environ.get('UNRAVEL_MCP_PORT', '27182'))
HERE = os.path.dirname(os.path.abspath(__file__))
SHOTS = os.path.join(HERE, 'shots')
_next_id = [1]


def call(tool, args=None, timeout=600):
    """Calls a tool and returns (text, images, is_error)."""
    payload = {
        'jsonrpc': '2.0',
        'id': _next_id[0],
        'method': 'tools/call',
        'params': {'name': tool, 'arguments': args or {}},
    }
    _next_id[0] += 1
    request = urllib.request.Request(
        'http://127.0.0.1:%d/mcp' % PORT,
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream'},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        body = response.read().decode('utf-8')
    if body.startswith('event:') or body.startswith('data:'):
        lines = [line[5:].strip() for line in body.splitlines() if line.startswith('data:')]
        body = lines[-1] if lines else '{}'
    message = json.loads(body)
    if 'error' in message:
        return json.dumps(message['error']), [], True
    result = message.get('result', {})
    texts = []
    images = []
    for item in result.get('content', []):
        if item.get('type') == 'text':
            texts.append(item.get('text', ''))
        elif item.get('type') == 'image':
            images.append(item.get('data', ''))
    return '\n'.join(texts), images, bool(result.get('isError'))


def call_json(tool, args=None, timeout=600):
    """Calls a tool and parses its text as JSON; raises on a tool error."""
    text, _, is_error = call(tool, args, timeout)
    if is_error:
        raise RuntimeError('%s failed: %s' % (tool, text))
    try:
        return json.loads(text)
    except ValueError:
        return text


def save_images(tool, images, name=None):
    os.makedirs(SHOTS, exist_ok=True)
    paths = []
    for i, data in enumerate(images):
        stamp = time.strftime('%H%M%S')
        file_name = '%s_%s_%d.png' % (name or tool, stamp, i)
        path = os.path.join(SHOTS, file_name)
        with open(path, 'wb') as file:
            file.write(base64.b64decode(data))
        paths.append(path)
    return paths


def health():
    try:
        with urllib.request.urlopen('http://127.0.0.1:%d/health' % PORT, timeout=2) as response:
            return response.status == 200
    except Exception:
        return False


if __name__ == '__main__':
    tool = sys.argv[1]
    raw = sys.argv[2] if len(sys.argv) > 2 else '{}'
    if raw.startswith('@'):
        raw = open(raw[1:], encoding='utf-8').read()
    text, images, is_error = call(tool, json.loads(raw))
    print(text)
    for path in save_images(tool, images):
        print('IMAGE', path)
    sys.exit(1 if is_error else 0)
