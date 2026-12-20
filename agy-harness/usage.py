"""usage: usage.py BEFORE AFTER -> difference of two `agy usage` outputs (raw text, or --json output).
Parses every 'label ... N%' line (percent used/remaining), every other numeric 'label: N' count, and prints resets
verbatim. If only percentages are found the report is 'percent of the quota' (stated in the output)."""
import json
import re
import sys

PCT = re.compile(r'(?P<label>[A-Za-z][^\n:%\d]*?)[\s:=\-]*\b(?P<v>\d+(?:\.\d+)?)\s*%')
NUM = re.compile(r'^\s*(?P<label>[A-Za-z][A-Za-z _/()-]*?)\s*[:=]\s*(?P<v>\d[\d,]*(?:\.\d+)?)\s*(?P<unit>[A-Za-z]*)\s*$')
RESET = re.compile(r'(?i)(reset[^\n]*)')


def _flatten(o, pre=''):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from _flatten(v, pre + '.' + str(k) if pre else str(k))
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from _flatten(v, '%s[%d]' % (pre, i))
    elif isinstance(o, (int, float)) and not isinstance(o, bool):
        yield pre, o
    elif isinstance(o, str):
        yield pre, o


def parse(text):
    """-> dict(pct={label: float}, num={label: float}, resets=[str])."""
    out = dict(pct={}, num={}, resets=[])
    s = text.strip()
    if s.startswith('{') or s.startswith('['):
        try:
            for k, v in _flatten(json.loads(s)):
                if isinstance(v, str):
                    if 'reset' in k.lower():
                        out['resets'].append('%s: %s' % (k, v))
                elif re.search(r'(?i)percent|pct|used|fraction|remaining', k) and not re.search(r'(?i)count|tokens', k):
                    out['pct'][k] = float(v)
                else:
                    out['num'][k] = float(v)
            return out
        except ValueError:
            pass
    for ln in text.splitlines():
        m = RESET.search(ln)
        if m:
            out['resets'].append(m.group(1).strip())
        p = PCT.search(ln)
        if p:
            out['pct'][p.group('label').strip(' -:|') or 'quota'] = float(p.group('v'))
            continue
        n = NUM.match(ln)
        if n:
            out['num'][n.group('label').strip()] = float(n.group('v').replace(',', ''))
    return out


def diff(before, after):
    a, b = parse(before), parse(after)
    lines = []
    for kind, unit in (('pct', '%'), ('num', '')):
        for k in sorted(set(a[kind]) | set(b[kind])):
            x, y = a[kind].get(k), b[kind].get(k)
            if x is None or y is None:
                lines.append('%s: %s -> %s (only in one file)' % (k, x, y))
            else:
                lines.append('%s: %g%s -> %g%s (%+g%s)' % (k, x, unit, y, unit, y - x, unit))
    if a['resets'] != b['resets']:
        lines.append('resets changed: %s -> %s' % (a['resets'], b['resets']))
    else:
        lines.append('resets: %s' % ('; '.join(a['resets']) or '-'))
    if a['pct'] and not (a['num'] or b['num']):
        lines.append('NOTE: agy usage printed only percentages: the cost is "percent of the quota" above')
    if not (a['pct'] or a['num'] or b['pct'] or b['num']):
        lines.append('NOTE: nothing parsed; compare the raw files by eye')
    return lines


def main(argv):
    if len(argv) != 3:
        sys.exit('usage: usage.py BEFORE AFTER')
    with open(argv[1], encoding='utf8') as f1, open(argv[2], encoding='utf8') as f2:
        print('\n'.join(diff(f1.read(), f2.read())))


if __name__ == '__main__':
    main(sys.argv)
