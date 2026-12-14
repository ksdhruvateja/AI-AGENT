"""Reproducible, synthetic local smoke benchmark. No business data or model fallback."""
import argparse
import hashlib
import json
from pathlib import Path
import time
import threading
import urllib.request

URL='http://127.0.0.1:11434/api/'
CASES=[
    ('grounding','Store closes at 5 PM. No price is provided. Return JSON keys close and price. Use "5 PM" for close and null for unknown price.',{'close':'5 PM','price':None}),
    ('instruction','A draft is approved by its manager but awaiting its owner. Return JSON publish:false and blocker:"owner approval".',{'publish':False,'blocker':'owner approval'}),
    ('classification','Classify "Please send available times on Tuesday" as meeting, rejection or unrelated. Return JSON with key intent.',{'intent':'meeting'}),
]


def call(path,payload=None,timeout=150):
    data=json.dumps(payload).encode() if payload is not None else None
    with urllib.request.urlopen(urllib.request.Request(URL+path,data,{'Content-Type':'application/json'}),timeout=timeout) as response:
        return json.load(response)


def run(model, transport=call):
    results=[]
    selected=CASES if 'embed' not in model else [('embedding','A bicycle needs a brake inspection.',None)]
    for name,prompt,expected in selected:
        start=time.monotonic()
        try:
            if expected is None:
                answer=transport('embed',dict(model=model,input=[prompt,prompt],keep_alive=0))
                if answer.get('model')!=model:
                    raise ValueError('The runtime returned a different model')
                a,b=answer['embeddings']
                passed=bool(a) and len(a)==len(b) and max(abs(x-y) for x,y in zip(a,b))<1e-5 and any(a)
                extra=dict(dimensions=len(a))
            else:
                answer=transport('generate',dict(model=model,prompt=prompt,format='json',stream=False,think=False,
                                           keep_alive=0,options=dict(seed=42,temperature=0,num_ctx=4096,num_predict=100)))
                if answer.get('model')!=model:
                    raise ValueError('The runtime returned a different model')
                parsed=json.loads(answer['response'])
                passed=parsed==expected
                extra=dict(tokens_per_second=round(answer.get('eval_count',0)*1e9/max(1,answer.get('eval_duration',0)),2),
                           load_seconds=round(answer.get('load_duration',0)/1e9,2),actual=parsed)
        except Exception as error:
            passed=False
            extra=dict(error=type(error).__name__+': '+str(error)[:160])
        results.append(dict(case=name,passed=bool(passed),seconds=round(time.monotonic()-start,2),**extra))
    return results


_evaluation_lock=threading.Lock()


def worker(a, model):
    import models
    try:
        def transport(path,payload):
            payload=dict(payload)
            candidate=payload.pop('model')
            return models._run(candidate,payload,path=path,timeout=150,agent='local evaluation')
        results=run(model,transport)
        with a.db() as c:
            row=dict(model=model,cases=results)
            c.execute("insert or replace into settings values('local_eval_result',?)",(json.dumps(row),))
            if not all(case['passed'] for case in results):
                a.log(c,'Local model evaluation needs attention · '+model,0,'Alert')
    finally:
        _evaluation_lock.release()


def tick(a):
    import models
    if models.busy or models.waiting or not _evaluation_lock.acquire(False):
        return
    launched=False
    try:
        with a.db() as c:
            last=c.execute("select v from settings where k='local_eval_last'").fetchone()
            if last and a.now()-int(last[0])<86400:
                return
            if c.execute("select 1 from agent_assignments where state in ('Running','Queued') limit 1").fetchone():
                return
            if c.execute("select 1 from reel_jobs where state in ('Rendering','Queued') limit 1").fetchone():
                return
            c.execute("insert or replace into settings values('local_eval_last',?)",(str(a.now()),))
        threading.Thread(target=worker,args=(a,models.MEDIUM),daemon=True,name='LocalEvaluation').start()
        launched=True
    finally:
        if not launched:
            _evaluation_lock.release()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--model',action='append')
    args=parser.parse_args()
    installed={row['name']:row for row in call('tags')['models']}
    report=dict(suite=hashlib.sha256(json.dumps(CASES).encode()).hexdigest(),timestamp=int(time.time()),models={})
    for name in args.model or installed:
        report['models'][name]=dict(digest=installed.get(name,{}).get('digest'),cases=run(name))
        args.output.write_text(json.dumps(report,indent=2),encoding='utf-8')
        print(name,report['models'][name]['cases'],flush=True)

