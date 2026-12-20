"""Stdio MCP server serving the BENCH1 lead tools. argv: SCENARIO LOGPATH (or env BENCH3_SCENARIO / BENCH3_LOG)."""
import json
import os
from pathlib import Path
import sys
import time

sys.path.insert(0, '/home/lukas/orch-kit-staging/BENCH1')
import orchestrator_bench as b  # noqa: E402

PROTO = '2024-11-05'


def mcp_tools():
    out = []
    for t in b.TOOLS:
        f = t['function']
        out.append(dict(name=f['name'], description=f['description'],
                        inputSchema={k: v for k, v in f['parameters'].items()}))
    return out


class Server:
    def __init__(self, sid, log):
        self.sid, self.log, self.events = sid, Path(log), []
        self.names = {t['name'] for t in mcp_tools()}

    def handle(self, msg):
        method, mid = msg.get('method'), msg.get('id')
        if mid is None:  # notification (incl. notifications/initialized): no reply
            return None
        if method == 'initialize':
            return self.ok(mid, dict(protocolVersion=PROTO, capabilities=dict(tools={}),
                                     serverInfo=dict(name='bench', version='1')))
        if method == 'tools/list':
            return self.ok(mid, dict(tools=mcp_tools()))
        if method == 'tools/call':
            p = msg.get('params') or {}
            name, args = p.get('name'), p.get('arguments') or {}
            if name not in self.names:
                return self.err(mid, -32602, 'unknown tool: %s' % name)
            step = len(self.events) + 1
            result = b.simulate(self.sid, self.events, name, args, step)
            self.events.append(dict(name=name, args=args, result=result, step=step))
            with self.log.open('a', encoding='utf8') as f:
                print(json.dumps(dict(scenario=self.sid, name=name, args=args, result=result,
                                      step=step, t=time.time())), file=f, flush=True)
            return self.ok(mid, dict(content=[dict(type='text', text=result)], isError=False))
        return self.err(mid, -32601, 'method not found: %s' % method)

    @staticmethod
    def ok(mid, result):
        return dict(jsonrpc='2.0', id=mid, result=result)

    @staticmethod
    def err(mid, code, message):
        return dict(jsonrpc='2.0', id=mid, error=dict(code=code, message=message))


def main(argv):
    sid = argv[1] if len(argv) > 1 else os.environ.get('BENCH3_SCENARIO', '')
    log = argv[2] if len(argv) > 2 else os.environ.get('BENCH3_LOG', '')
    if sid not in b.DIGEST or not log:
        sys.exit('usage: bench_mcp_server.py SCENARIO LOGPATH')
    srv = Server(sid, log)
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            reply = srv.handle(json.loads(line))
        except (ValueError, AttributeError, TypeError, KeyError):
            reply = srv.err(None, -32700, 'parse error')
        if reply is not None:
            print(json.dumps(reply), flush=True)


if __name__ == '__main__':
    main(sys.argv)
