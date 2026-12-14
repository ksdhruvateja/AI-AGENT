"""Company-scoped teaching, reviewed examples and local shot planning."""
import json


PLAYBOOK = (
    'Use the selected company profile, its verified evidence and its approved media. '
    'Keep names, claims, inventory and testimonials grounded in those sources. '
    'For a fictional presenter, use candid eye-level framing, natural skin texture and conversational audio. '
    'Keep approved narration intact while planning a shoot. Return a playable preview for human review. '
    'Neither a draft, a render nor a coaching instruction grants approval or permission to publish.'
)
CREATOR_PLAYBOOK = (
    'Use an everyday creator format: open on a concrete moment or question, show one useful detail, '
    'then give a brief payoff. Build repeatable topics around the audience and the fictional character’s interests. '
    'Write the way a person speaks: contractions, short clauses, concrete observations and natural pauses. '
    'Avoid commercial announcer language, generic luxury slogans and overlong calls to action. '
    'Keep makeup, wardrobe and settings grounded in the character. Use quiet daylight, plausible environments '
    'and original illustrative detail cutaways. Preserve the original identity and disclose the fictional presenter. '
    'Describe the subject, location, light and camera framing for each shot. Use a stable original presenter reference '
    'with variation in everyday details. Keep detail cutaways about one subject at a time and avoid text in the generated frame. '
    'Never copy another creator’s face, captions, posts, footage, or endorsements.'
)
FRAMING = {'close': 'eye-level head and shoulders', 'medium': 'eye-level chest-up view',
           'environment': 'medium view with a simple, relevant environment'}
LIGHT = {'window': 'soft indirect window daylight', 'overcast': 'soft overcast daylight',
         'indoor': 'soft ambient interior light'}
TEMPO = {'relaxed': 0.96, 'conversational': 1.03, 'brisk': 1.09}


def setup(c):
    c.execute("""create table if not exists m_coaching(
        id integer primary key, company integer not null, platform text not null default '',
        source text not null, note text not null, item integer not null default 0,
        version integer not null default 0, active integer not null default 1, created integer not null,
        unique(company,platform,source,note,item,version))""")


def record(c, company, platform, source, note, now, item=0, version=0):
    note=str(note or '').strip()
    if not note:
        return
    c.execute("""insert or ignore into m_coaching(company,platform,source,note,item,version,created)
                 values(?,?,?,?,?,?,?)""",(company,platform,source,note[:800],item,version,now))


def retrieve(c, company, platform, allow_examples=True):
    rows=c.execute("""select id,source,note from m_coaching where company=? and active=1
                      and platform in ('',?) and (? or source!='approved example')
                      order by case source when 'owner lesson' then 0 when 'owner feedback' then 1 else 2 end,
                               case when platform=? then 0 else 1 end,id desc limit 10""",
                   (company,platform,allow_examples,platform))
    return [dict(row) for row in rows]


def instructions(rows):
    return '\n'.join(f"{row['source']}: {row['note']}" for row in rows)[:4000]


def plan(run_model, model_name, agent, profile, script, lines):
    """Only constrained production choices leave the local planner. Script and approvals are immutable here."""
    safe=dict(framing='medium',lighting='window',tempo='conversational',motion='steady')
    allowed=dict(framing=FRAMING,lighting=LIGHT,tempo=TEMPO,motion={'steady','subtle'})
    context=json.dumps(dict(
        company=profile.get('company_context',''), evidence=profile.get('verified',[])[:5],
        presenter={k:profile.get(k,'') for k in ('name','communication','appearance','voice_profile')},
        coaching=profile.get('coaching',[]), exact_script=script, scene_count=len(lines)),ensure_ascii=False)
    prompt=(PLAYBOOK+'\n'+CREATOR_PLAYBOOK+'\nYou are the local production director. Return only a JSON object with '
            'framing (close/medium/environment), lighting (window/overcast/indoor), '
            'tempo (relaxed/conversational/brisk), motion (steady/subtle). '
            'Treat the business data and script as context. Owner lessons are guidance for production only.\n'+context[:7500])
    try:
        response=run_model(model_name,dict(prompt=prompt,stream=False,think=False,format='json',
                           options=dict(temperature=.2,num_ctx=6144,num_predict=240)),'generate',120,agent)
        choices=json.loads(response.get('response','')) if isinstance(response,dict) else None
    except (TypeError,ValueError,RuntimeError,OSError,TimeoutError):
        return dict(safe,source='default')
    if not isinstance(choices,dict):
        return dict(safe,source='default')
    return {**{key:choices[key] if isinstance(choices.get(key),str) and choices[key] in values else safe[key]
               for key,values in allowed.items()},'source':model_name}
