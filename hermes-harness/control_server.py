"""Wrapper stdio MCP server. argv: CONTROLFILE ({"scenario": "S1", "log": "/path", "run": "<nonce>"}).
Hermes keeps ONE bench server process alive across one-shot sessions, so the control file is re-read on every
message; when its content changes the BENCH3 Server (scenario, log, event history) is rebuilt. Protocol and
tool behaviour are BENCH3's (bench_mcp_server.Server)."""
import json
from pathlib import Path
import sys

sys.path.insert(0, '/home/lukas/orch-kit-staging/BENCH3')
import bench_mcp_server as s3  # noqa: E402


def read_control(path):
    return json.loads(Path(path).read_text(encoding='utf8'))


def main(argv):
    if len(argv) != 2:
        sys.exit('usage: control_server.py CONTROLFILE')
    ctl_path, cur, srv = argv[1], None, None
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            msg = json.loads(line)
            ctl = read_control(ctl_path)
            if ctl != cur:
                cur, srv = ctl, s3.Server(ctl['scenario'], ctl['log'])
            reply = srv.handle(msg)
        except (ValueError, AttributeError, TypeError, KeyError, OSError):
            reply = s3.Server.err(None, -32700, 'parse error or bad control file')
        if reply is not None:
            print(json.dumps(reply), flush=True)


if __name__ == '__main__':
    main(sys.argv)
