#!/usr/bin/env python3
"""agy_tools.py - what the model did through agy's OWN tools in a BENCH5 run (the harness is not isolated).
usage: agy_tools.py <log dir>   -> per model-round: bench calls (call_mcp_tool), agy-own tool calls by name,
                                   and the paths or commands agy's own tools touched."""
import glob
import json
import os
import sys
from collections import Counter

OWN = ('read_file', 'write_file', 'multi_replace_file_content', 'run_command', 'run_shell_command', 'list_dir',
       'grep_search', 'find_by_name', 'glob', 'delete_file', 'move_file', 'browser_navigate', 'open_browser_url',
       'generate_image', 'invoke_subagent', 'browser_subagent', 'manage_task', 'notebook_edit')
for p in sorted(glob.glob(os.path.join(sys.argv[1], '*.stream.jsonl'))):
    bench = 0
    own = Counter()
    touched = []
    for line in open(p, errors='replace'):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get('event') != 'step_update':
            continue
        s = r.get('step_update') or {}
        if s.get('step_type') != 'tool':
            continue
        name = s.get('tool_name') or ''
        info = s.get('tool_info') or {}
        params = info.get('parameters') or {}
        if name == 'call_mcp_tool':
            bench += 1
            continue
        if 'ACTIVE' in str(s.get('state', '')) or s.get('state') == 'ACTIVE':
            own[name] += 1
            flat = json.dumps(params)[:200] if params else ''
            touched.append('%s %s' % (name, flat))
    print('%s | bench calls %d | agy-own tool calls: %s' % (os.path.basename(p), bench, dict(own) or 'none'))
    for t in touched[:6]:
        print('     ', t)
