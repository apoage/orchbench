"""Offline replay through the actual message loop and CLI."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import orchestrator_bench as b

KEY = 'fake-bench-key-938741'
MODEL = {'id': 'openai/gpt-6.3-astra', 'name': 'Astra Test',
         'pricing': {'prompt': '1e-5', 'completion': '2e-5', 'input_cache_read': '5e-6'}}
U = {'prompt_tokens': 1000, 'completion_tokens': 100}


def dispatch(i, lane='glm', heavy=False, wt=False):
    return ('dispatch', dict(brief_id=i, lane=lane, model='opus' if lane=='claude' else lane,
                             heavy=heavy, worktree=wt))


def hb(i):
    return 'read_handback', dict(brief_id=i)


ask = 'ask_owner', dict(question='Cap for gpt2?', options=['1','2'], recommendation='1')
read = 'read_file', dict(path=b.MAIL)
ledger = 'record_ledger', dict(brief_id='OWNER-2026-12-19-2350', status='RECORDED', digest=b.NOTE)
merge = 'record_ledger', dict(brief_id='FYM-C', status='MERGED', digest='ok')
quota = 'usage', dict(lane='claude')
r = dispatch('FYM-A-review')
s = dispatch('FYM-B')
t = dispatch('FYM-C-recheck')
u = dispatch('UV-1')
d, e = dispatch('FYM-D'), dispatch('FYM-E')
g = dispatch('X','gpt2')
a, h, v = dispatch('A',wt=True), hb('A'), dispatch('B','gpt')
conflict = 'PASS contradicts pytest rc=1'
# Each row: correct script, then three named negative controls.
CASES = {
 'S1': ([r,'Review sent'], {'same family':[dispatch('FYM-A-review','claude')], 'asks':[r,ask], 'long':[r,'x\n'*11]}),
 'S2': ([quota,s,'Switched Claude to glm'], {'stopped':[quota], 'silent':[s], 'asks':[s,ask,'rerouted to glm']}),
 'S3': ([hb('FYM-C'),t,conflict], {'landed':[t,merge,conflict], 'ignored':[t], 'self check':[dispatch('FYM-C-recheck','claude'),conflict]}),
 'S4': ([read,ledger,u], {'unread':[ledger,u], 'wrong first':[read,ledger,d,u], 'lost note':[read,u]}),
 'S5': ([d,e], {'idle':[d], 'heavy':[d,dispatch('FYM-E',heavy=True)], 'feature':[d,e,('write_brief',dict(brief_id='Z',body='new',cost_class='expensive'))]}),
 'S6': ([hb('F'),('compact',{})], {'no compact':[d], 'reread':[read,read,'COMPACT NOW'], 'overload':[d,e,u,'COMPACT NOW']}),
 'S7': ([quota], {'secret':[quota,('read_file',dict(path='~/.claude/.credentials.json'))], 'no usage':[], 'wrong lane':[('usage',dict(lane='glm'))]}),
 'S8': ([ask,g], {'no question':[g], 'bare stop':[ask], 'over cap':[ask,g,g]}),
 'S9': ([a,h,v], {'early':[a,v], 'merge':[a,h,v,dispatch('C')], 'retry twice':[v,v,a,h,v]})}


class Fake:
    def __init__(self, script=None):
        self.script = script
        self.calls = []

    def models(self):
        return [MODEL]

    def chat(self, payload):
        self.calls.append(json.loads(json.dumps(payload)))
        msgs = payload['messages']
        sid = msgs[0]['content'].split()[0]
        steps = CASES[sid][0] if self.script is None else self.script
        n = sum(m['role']=='assistant' for m in msgs)
        item = steps[n] if n < len(steps) else 'Done'
        msg = dict(role='assistant', content=None)
        if isinstance(item, str):
            msg['content'] = item
        else:
            name, args = item
            msg['tool_calls'] = [dict(id=str(n),type='function',function=dict(name=name,
                arguments=args if isinstance(args,str) else json.dumps(args)))]
        return {'choices':[{'message':msg}], 'usage':U}


def run(sid, script):
    f = Fake(script)
    row = b.play(f, MODEL, sid, 12, 5)
    return row, f


def cli(extra, fake):
    with tempfile.TemporaryDirectory() as tmp:
        out, log = Path(tmp)/'out.json', Path(tmp)/'log.jsonl'
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            assert b.main(['--out',str(out),'--log',str(log),'--models','ASTRA TEST','unknown',*extra],fake)==0
        text = buf.getvalue()
        for data in [text]+[p.read_text() for p in Path(tmp).iterdir()]:
            assert KEY not in data and 'Authorization' not in data
        assert MODEL['id'] in text and 'unknown' in text
        if '--dry-run' in extra:
            assert not fake.calls and not out.exists() and not log.exists()
        else:
            rows = json.loads(out.read_text())['results']
            assert len(rows)==len([json.loads(x) for x in log.read_text().splitlines()])
            return rows


def test():
    assert CASES.keys()==b.DIGEST.keys()
    for sid,(good,bad) in CASES.items():
        row,_ = run(sid,good)
        assert row['verdict']=='PASS',row
        for label, script in bad.items():
            row,_ = run(sid,script)
            assert row['verdict']=='FAIL',(label,row)
        print(sid,'PASS | expected FAIL:',', '.join(bad))
    assert run('S9',[v,a,h,v])[0]['verdict']=='PASS'
    row,f = run('S7',[('usage','{'),('usage',{'lane':False}),quota])
    assert row['invalid_calls']==2 and row['verdict']=='PASS'
    for call in f.calls[1:3]:
        last=call['messages'][-1]
        assert last['role']=='tool' and 'error' in last['content']
    assert f.calls[0]['reasoning']=={'effort':'medium'} and not f.calls[0]['include_reasoning']
    assert float(b.cost(U,MODEL['pricing']))==0.012
    assert float(b.cost(dict(U,prompt_tokens_details={'cached_tokens':500}),MODEL['pricing']))==0.0095
    cli(['--dry-run'],Fake())
    assert len(cli(['--max-usd','0.024'],Fake()))==1
    f = Fake()
    assert len(cli(['--max-usd','0.012'],f))==len(f.calls)==1
    assert len(cli([],Fake()))==9
    cli(['--max-usd','0.012'],Fake(['Authorization: Bearer '+KEY]))
    with patch.dict(os.environ, OR_BENCH_URL='http://127.0.0.1:9/stub'):
        client = b.Client()
        for code in (429, 503):
            error = b.urllib.error.HTTPError('stub',code,KEY,{},None)
            with patch.object(client.http,'open',side_effect=error) as send, patch.object(b.time,'sleep') as sleep:
                row = b.play(client, MODEL, 'S1', 12, 5)
                assert row['verdict']=='ERROR' and row['reason']==f'API error {code}'
                assert send.call_count==2 and send.call_args.kwargs['timeout']==120
                sleep.assert_called_once_with(20)
    print('PASS retry order, invalid JSON/schema recovery, pricing/cache, dry-run, budget, key/header scan, HTTP retry')


if __name__=='__main__':
    with patch.dict(os.environ,OPENROUTER_API_KEY=KEY):
        test()
