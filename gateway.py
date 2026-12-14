"""Publishing gateway: the ONLY code allowed to call social platform APIs (MARKETING-BUILD-PLAN.md, publishing gate).

Every publish re-checks marketing.gate() on the exact stored version just before the call, so an approval that was
invalidated, a pause, an archived company or a disabled platform stops it here even if the queue said otherwise.
Native connectors are bound to a verified account by the owner's per-item approval.
Registered connectors also support simulations. Publication requires a confirmed live URL."""
import json, time
import marketing as mk
import social_publish
import vault

CONNECTORS = {}          # injectable connectors for isolated tests

def due(c, t):
    return c.execute("select * from content where (status='APPROVED' or (status='SCHEDULED' and scheduled<=?)) "
                     "and (publish_credential>0 or (status='SCHEDULED' and error not like 'Ready to post%')) "
                     "order by (publish_credential>0) desc,scheduled", (t,)).fetchall()

def publish(a, c, x):
    """Publish one item if, and only if, every approval stage is met for this exact version."""
    if x['publish_credential'] and not c.in_transaction:
        c.execute('begin immediate')
    x = c.execute('select * from content where id=?',(x['id'],)).fetchone()
    why = mk.gate(c, x)
    if why:
        mk.audit(c, 'gateway', 'publish refused', x['company_id'], f'item {x["id"]} v{x["version"]}', why)
        return dict(ok=False, why=why)
    fn = CONNECTORS.get(x['platform'])
    if x['publish_credential'] and not fn:
        return publish_connected(a,c,x)
    if not fn:
        if 'Ready to post' not in (x['error'] or ''):
            c.execute("update content set error=? where id=?", ('Ready to post: no connected account for this platform yet. Post it yourself, then paste the live URL.', x['id']))
            mk.audit(c, 'gateway', 'ready to post', x['company_id'], f'item {x["id"]}', 'no connector')
        return dict(ok=False, why='no connector')
    c.execute("update content set status='PUBLISHING' where id=?", (x['id'],))
    ids = [int(m.get('asset', 0)) if isinstance(m, dict) else int(m) for m in json.loads(x['media'] or '[]')]
    assets = [dict(r) for r in c.execute('select id,kind,name,path from company_assets where company_id=? and id in (%s)' % (','.join('?' * len(ids)) or 'null'), (x['company_id'], *ids))] if ids else []
    try:
        res = fn(a, dict(x), assets)
        url = str((res or {}).get('url') or '')
        if not url.startswith('https://'): raise ValueError('The platform did not confirm a live URL')
        c.execute("update content set status='PUBLISHED',url=?,published=?,error='' where id=?", (url[:400], int(time.time()), x['id']))
        mk.audit(c, 'gateway', 'published', x['company_id'], f'item {x["id"]} v{x["version"]}', '', url)
        return dict(ok=True, url=url)
    except Exception as e:
        c.execute("update content set status='PUBLISH_FAILED',error=? where id=?", (str(e)[:300], x['id']))
        mk.audit(c, 'gateway', 'publish failed', x['company_id'], f'item {x["id"]}', str(e)[:300])
        return dict(ok=False, why=str(e)[:300])

def publish_connected(a,c,x):
    try:
        account = social_publish.connection(c,x['company_id'],x['platform'],x['publish_credential'])
        if account is None:
            raise ValueError('The publishing account for this approval has been disconnected or has expired')
        assets = social_publish.attachments(c,x)
        social_publish.supported(x,assets)
        claimed = c.execute("update content set status='PUBLISHING' where id=? and hash=? and publish_credential=? "
                            "and status in ('APPROVED','SCHEDULED')",
                            (x['id'],x['hash'],x['publish_credential'])).rowcount
        if not claimed:
            return dict(ok=False,why='This version is no longer queued')
        c.commit()       # a crash after sending must never requeue an uncertain publication
        url = social_publish.publish(a,x,account,assets)
        c.execute("update content set status='PUBLISHED',url=?,published=?,error='' where id=?",
                  (url,int(time.time()),x['id']))
        vault.touch(c,account['id'])
        mk.audit(c,'gateway','published',x['company_id'],f'item {x["id"]}',detail=url)
        return dict(ok=True,url=url)
    except Exception as exc:
        why = str(exc) if type(exc) is ValueError else 'Publishing could not be confirmed. Check the account before retrying.'
        c.execute("update content set status='PUBLISH_FAILED',error=? where id=?", (why[:300],x['id']))
        mk.audit(c,'gateway','publish failed',x['company_id'],f'item {x["id"]}',why)
        return dict(ok=False,why=why)


def tick(a):
    with a.db() as c:
        if not c.execute("select 1 from sqlite_master where name='content'").fetchone(): return 0
        mk.daily_reports(c)
        # Agent 24's independent daily pass records evidence and labels unavailable API evidence unverified.
        day=time.strftime('%Y-%m-%d')
        prior=c.execute("select v from settings where k='m_monitor_day'").fetchone()
        if not prior or prior[0]!=day:
            for cid in mk.active_companies(c): mk.monitor(c,cid)
            c.execute("insert or replace into settings values('m_monitor_day',?)",(day,))
        n = 0
        for x in due(c, int(time.time())):
            if n >= 10:
                break
            n += bool(publish(a, c, x).get('ok'))
        return n
