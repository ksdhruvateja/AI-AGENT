"""Persistent local video generation for Reel drafts. Generated media never approves or publishes itself."""
import local_paths
import creative_memory
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import threading
import time

import media
import models
import voices

MODEL_HOME = Path(os.environ.get('OMNI_MODELS') or str(local_paths.MODELS))
WORKER = Path(__file__).with_name('reel_worker.py')
VIDEO_TYPES = {'reel','short','video'}
RUNNING = threading.Lock()
_INSTALLER = None
_INSTALL_RETRY = 0


def setup(c):
    c.execute("""create table if not exists reel_settings(company integer primary key, character integer not null, automatic integer not null default 0)""")
    c.execute("""create table if not exists reel_jobs(
        id integer primary key, company integer not null, content integer not null, version integer not null,
        hash text not null, character integer not null, profile text not null, state text not null,
        started integer default 0, updated integer default 0, asset integer default 0, error text default '')""")
    if 'watched' not in {row[1] for row in c.execute('pragma table_info(reel_jobs)')}:
        c.execute('alter table reel_jobs add column watched integer not null default 0')
    if 'engine' not in {row[1] for row in c.execute('pragma table_info(reel_jobs)')}:
        c.execute("alter table reel_jobs add column engine text not null default ''")
    c.execute("create unique index if not exists reel_active_v2 on reel_jobs(content) where state in ('Queued','Waiting for model','Waiting for presenter model','Rendering')")


def runtime_status():
    return (MODEL_HOME/'wan-local'/'READY').is_file() and (MODEL_HOME/'video-runtime'/'diffusers'/'__init__.py').is_file()


def talking_ready():
    return (MODEL_HOME/'talking-local'/'READY').is_file()


def character(c, company, character_id):
    row=c.execute('select * from m_characters where company_id=? and id=? and fictional=1 and adult_age>=18',
                  (company,character_id)).fetchone()
    if not row:
        raise ValueError('Choose a fictional adult character belonging to this company')
    return dict(row)


def settings(c, company, character_id, automatic):
    if character_id:character(c,company,character_id)
    c.execute('insert or replace into reel_settings values(?,?,?)',(company,character_id,int(automatic)))


def queue(a,c,company,content,character_id=None):
    import marketing as mk
    x=mk.item(c,company,content)
    mk.need(x['ctype'] in VIDEO_TYPES,'Choose a video draft')
    mk.need(x['status'] not in ('PUBLISHED','PUBLISHING','REJECTED','PUBLISH_FAILED'),'This draft cannot be rendered')
    cfg=c.execute('select character from reel_settings where company=?',(company,)).fetchone()
    selected=(cfg[0] if cfg else 0) if character_id is None else character_id
    profile=character(c,company,selected) if selected else dict(id=0,name='',adult_age=0)
    profile['coaching']=creative_memory.retrieve(c,company,x['platform'],allow_examples=False)
    profile['specialist']=x['agent'] or mk.SPECIALIST[x['platform']]
    co=mk.company(c,company)
    profile['company_context']=' | '.join(f'{key}: {co[key]}' for key in ('name','industry','description','services','locations','audience','voice','goals') if co[key])[:1500]
    profile['verified']=[f"{row['topic']}: {row['finding']}" for row in c.execute(
        "select topic,finding from m_research where company_id=? and checked=1 and kind='verified' order by id desc limit 5",(company,))]
    if not selected:
        photo=c.execute("select path from company_assets where company_id=? and kind='photo' order by id desc limit 1",(company,)).fetchone()
        if photo:profile['photo']=photo['path']
    existing=c.execute("select id,version,hash from reel_jobs where content=? and state in ('Queued','Waiting for model','Waiting for presenter model','Rendering')",(content,)).fetchone()
    if existing and existing['version']==x['version'] and existing['hash']==x['hash'] and x['prep_status']=='Rendering video':
        return existing['id']
    if existing:
        c.execute("update reel_jobs set state='Superseded',updated=? where id=?",(a.now(),existing['id']))
    mk.invalidate(c,x,'a local video was requested')
    c.execute("""update content set status='SUBMITTED_FOR_REVIEW',prep_status='Rendering video',
              manager_status='Not reviewed',admin_status='Not reviewed' where id=?""",(content,))
    return c.execute("""insert into reel_jobs(company,content,version,hash,character,profile,state,updated)
                        values(?,?,?,?,?,?,'Queued',?)""",
                     (company,content,x['version'],x['hash'],profile['id'],json.dumps(profile),a.now())).lastrowid


def maybe_queue(a,c,company,content):
    cfg=c.execute('select character,automatic from reel_settings where company=?',(company,)).fetchone()
    if cfg and cfg['automatic']:
        return queue(a,c,company,content,cfg['character'])


def asset_ids(x):
    return {int(v.get('asset',v.get('id'))) if isinstance(v,dict) else int(v) for v in json.loads(x['media'] or '[]')}


def current_render(c,x):
    assets=asset_ids(x)
    for job in c.execute("select * from reel_jobs where content=? and company=? and state='Done' order by id desc",
                         (x['id'],x['company_id'])):
        if job['asset'] in assets:
            return job
    return None


def mark_watched(c,x,job_id):
    row=current_render(c,x)
    if not row or row['id']!=job_id:
        raise ValueError('Open the current video preview')
    c.execute('update reel_jobs set watched=1 where id=?',(job_id,))


def portraits(a, job, profile):
    root=a.HOME/'companies'/str(job['company'])/'local-video'
    root.mkdir(parents=True,exist_ok=True)
    traits=' '.join(str(profile.get(k) or '') for k in ('appearance','fashion','personality','reference','brand'))
    context=profile.get('company_context','')
    traits=(traits+' '+context).strip()
    identity=' '.join(str(profile.get(k) or '') for k in
                      ('id','name','adult_age','appearance','reference','voice_profile'))
    fingerprint=hashlib.sha256(('candid-presenter-v3 '+(identity if profile['id'] else traits)).encode()).hexdigest()[:18]
    pinned=root/f"presenter-{profile['id']}.png"
    portrait=pinned if profile['id'] and pinned.is_file() else root/f'character-{fingerprint}.png'
    return root, portrait, traits, int(fingerprint[:8],16)


def narr_lines(text):
    words=re.findall(r"\S+",text)
    if not words:
        raise ValueError('This draft needs a script')
    if len(words)>150:
        raise ValueError('Shorten the Reel script to 150 words or fewer before rendering')
    count=min(len(words),max(2,(len(words)+23)//24))
    boundaries=[i for i,word in enumerate(words,1) if word.endswith(('.', '!', '?', ';', ':', ','))]
    starts=[0]
    for part in range(1,count):
        target=round(part*len(words)/count)
        possible=[i for i in boundaries if starts[-1]+8<=i<=len(words)-8*(count-part) and abs(i-target)<=7]
        starts.append(min(possible,key=lambda i:abs(i-target)) if possible else target)
    starts.append(len(words))
    return [' '.join(words[left:right]) for left,right in zip(starts,starts[1:]) if right>left]


def infer(job, folder, log):
    path=folder/f"{job['stage']}.json"
    path.write_text(json.dumps(job),encoding='utf-8')
    with log.open('a',encoding='utf-8') as sink:
        subprocess.run([voices.MEDIA_PY,'-I',str(WORKER),str(path)],stdout=sink,stderr=subprocess.STDOUT,
                       check=True,timeout=2700,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))


def overlay(card,line,brand,profile):
    from PIL import Image,ImageDraw,ImageFont
    fontdir=Path(os.environ['WINDIR'])/'Fonts'
    heading=ImageFont.truetype(str(fontdir/'seguisb.ttf'),28)
    body=ImageFont.truetype(str(fontdir/'seguisb.ttf'),34)
    small=ImageFont.truetype(str(fontdir/'segoeui.ttf'),20)
    image=Image.new('RGBA',(720,1280))
    draw=ImageDraw.Draw(image)
    draw.rounded_rectangle((40,80,660,170),radius=16,fill=(12,17,22,205))
    draw.text((63,92),brand[:40],font=heading,fill='white')
    label=profile[:38]+' · AI-generated fictional presenter' if profile else 'Company visuals'
    draw.text((63,129),label,font=small,fill='#E8E9EC')
    rows=[]
    for word in line.split():
        if not rows or draw.textlength(rows[-1]+' '+word,font=body)>566:
            rows.append(word)
        else:
            rows[-1]+=' '+word
    top=1080-len(rows)*44-36
    draw.rounded_rectangle((40,top,660,1080),radius=16,fill=(10,14,19,224))
    for n,row in enumerate(rows):
        draw.text((63,top+16+n*44),row,font=body,fill='white')
    image.save(card)


def creator_caption_groups(line, max_words=5, max_chars=32):
    groups=[]
    current=[]
    for word in line.split():
        if current and (len(current)>=max_words or len(' '.join(current+[word]))>max_chars):
            groups.append(' '.join(current))
            current=[]
        current.append(word)
    if current:
        groups.append(' '.join(current))
    return groups


def creator_subtitles(path, scenes, name, total):
    def timecode(seconds):
        centis=round(max(0,seconds)*100)
        hours,rest=divmod(centis,360000)
        minutes,rest=divmod(rest,6000)
        sec,centis=divmod(rest,100)
        return f'{hours}:{minutes:02d}:{sec:02d}.{centis:02d}'

    def event(start,end,style,text):
        clean=text.replace('{','').replace('}','').replace(chr(92),'').replace('\r',' ').replace('\n',' ')
        return f'Dialogue: 0,{timecode(start)},{timecode(end)},{style},,0,0,0,,{clean}'

    header="""[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,Arial,43,&H00FFFFFF,&H00FFFFFF,&H00201812,&H00101010,-1,0,0,0,100,100,0,0,1,2.3,1,2,66,66,202,1
Style: Disclosure,Arial,23,&H00FFFFFF,&H00FFFFFF,&H00201812,&H00101010,0,0,0,0,100,100,0,0,1,1.4,0,7,46,46,90,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"""
    events=[event(0,total,'Disclosure',name+' · Fictional AI presenter')]
    for line,start,duration in scenes:
        groups=creator_caption_groups(line)
        weights=[max(2,len(group)) for group in groups]
        elapsed=0
        for group,weight in zip(groups,weights):
            next_at=elapsed+duration*weight/sum(weights)
            events.append(event(start+elapsed,start+next_at,'Caption',group))
            elapsed=next_at
    path.write_text(header+'\n'+'\n'.join(events)+'\n',encoding='utf-8')


def assemble_creator(folder, clips, lines, profile):
    import wave
    scenes=[]
    total=0
    for i,(clip,line) in enumerate(zip(clips,lines)):
        with wave.open(str(folder/f'speech-{i}.wav')) as wav:
            duration=wav.getnframes()/wav.getframerate()
        scenes.append((line,clip['start']+.12,duration))
        total=clip['start']+duration+.55
    creator_subtitles(folder/'creator.ass',scenes,profile,total)
    # A small crop change on a speech beat reads like an edit while preserving the same character.
    edit_at=clips[1]['start'] if len(clips)>1 else total/2
    video=Path(clips[0]['path'])
    command=[media.ffmpeg(),'-nostdin','-y','-loglevel','error','-filter_complex_threads','2','-i',str(video),
             '-i',str(folder/'presenter.wav')]
    chain=f"[0:v]fps=30,scale=800:1424:force_original_aspect_ratio=increase,crop=800:1424,setsar=1,split=2[wide][tight];[wide]scale=720:1280[w];[tight]crop=720:1280[t];[w][t]overlay=enable='gte(t,{edit_at:.3f})'[main]"
    cutaway=folder/'creator-detail.png'
    if cutaway.is_file() and total>=7:
        command+=['-loop','1','-framerate','30','-i',str(cutaway)]
        start=min(5.0,total-3)
        chain+=f";[2:v]scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,setsar=1[detail];[main][detail]overlay=enable='between(t,{start:.3f},{start+1.35:.3f})'[base]"
    else:
        chain+=';[main]null[base]'
    chain+=";[base]subtitles=creator.ass,format=yuv420p[out]"
    result=folder/'reel.mp4'
    subprocess.run([*command,'-filter_complex',chain,'-map','[out]','-map','1:a','-t',f'{total:.4f}',
                    '-c:v','libx264','-preset','fast','-crf','20','-threads','4',
                    '-af','loudnorm=I=-17:TP=-1.5:LRA=9','-c:a','aac','-ar','48000',
                    '-movflags','+faststart',str(result)],cwd=folder,check=True,timeout=300,
                    creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    return result


def assemble(folder, clips, narrations, brand, profile, talking=False):
    import wave
    ff=media.ffmpeg()
    if not ff:
        raise ValueError('FFmpeg is missing')
    def encode(*args):
        subprocess.run([ff,'-nostdin','-y','-loglevel','error',*map(str,args)],check=True,timeout=300,
                       creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    segments=[]
    for i,line in enumerate(narrations):
        audio=folder/f'speech-{i}.wav'
        card=folder/f'caption-{i}.png'
        overlay(card,line,brand,profile)
        with wave.open(str(audio)) as w:
            seconds=w.getnframes()/w.getframerate()+.55
        segment=folder/f'segment-{i}.mp4'
        speed=1 if talking else seconds/(49/16)
        chain=(f"[0:v]setpts={speed:.6f}*PTS,fps=30,scale=720:1280:force_original_aspect_ratio=increase,"
               "crop=720:1280,setsar=1,tpad=stop_mode=clone:stop_duration=0.55[v];[v][2:v]overlay=0:0,format=yuv420p[out]")
        start=['-ss',f"{clips[i]['start']:.6f}"] if talking else []
        encode('-filter_complex_threads',2,*start,'-i',clips[i]['path'],'-i',audio,'-i',card,'-filter_complex',chain,
               '-map','[out]','-map','1:a','-af','adelay=120:all=1,apad,aresample=48000','-t',seconds,
               '-c:v','libx264','-preset','fast','-crf',20,'-threads',4,'-c:a','aac','-ar',48000,segment)
        segments.append(segment)
    listing=folder/'parts.txt'
    listing.write_text(''.join(f"file '{p.name}'\n" for p in segments),encoding='utf-8')
    result=folder/'reel.mp4'
    encode('-f','concat','-safe',0,'-i',listing,'-c:v','copy','-af','loudnorm=I=-17:TP=-1.5:LRA=9',
           '-c:a','aac','-ar',48000,'-movflags','+faststart',result)
    return result


def prepare_reference(a,job,profile,folder=None,common=None,production=None):
    root,portrait,traits,seed=portraits(a,job,profile)
    if portrait.is_file():
        return
    folder=folder or Path(tempfile.mkdtemp(prefix=f"look-{job['id']}-",dir=root))
    common=common or dict(models=str(MODEL_HOME),negative=
        'CGI, airbrushed skin, artificial eyes, distorted face, bad anatomy, extra people, visible emblems, text, watermark')
    temporary=folder/'portrait.png'
    if not profile['id'] and profile.get('photo'):
        from PIL import Image
        photo=Path(profile['photo']).resolve()
        if photo.is_relative_to(root.parent.resolve()) and photo.is_file():
            with Image.open(photo) as source:source.convert('RGB').save(temporary)
            temporary.replace(portrait)
            return
    setting=("A useful everyday working setting informed by the company profile. "
             "Avoid visual claims about specific products, stock, offices or clients not established by the profile.")
    if profile['id']:
        identity=' '.join(str(profile.get(k) or '') for k in ('appearance','reference'))
        gender=re.search(r'\b(female|woman|male|man)\b',identity,re.I)
        subject={'female':'woman','woman':'woman','male':'man','man':'man'}.get(gender[1].lower(),'person') if gender else 'person'
        prompt=(f"Unretouched smartphone interview portrait of one original fictional {subject}, age {profile['adult_age']}, "
                "looking directly into the camera, cropped chest-up with the entire head visible. "
                "Quiet friendly expression, everyday clothes appropriate to the company, soft window light, "
                "real pores, subtle skin variation and asymmetry, loose hair strands and a slightly uneven background. "
                "Natural color, familiar interior, ordinary phone lens, no glam retouch or studio lighting. "+setting)
    else:
        prompt=("Editorial documentary establishing shot of tools, materials, or work relevant to the company. "
                "Natural daylight, real textures, candid composition, no logos or written claims. "+setting)
    if production:
        framing=creative_memory.FRAMING[production['framing']]
        lighting=creative_memory.LIGHT[production['lighting']]
        prompt+=f' Shot direction: {framing}, {lighting}.'
    infer(dict(common,stage='portrait',shot='presenter' if profile['id'] else 'environment',portrait=str(temporary),seed=seed,
               prompt=prompt+' Company and character context: '+traits[:1500]),folder,folder/'render.log')
    temporary.replace(portrait)


def talking_track(folder, portrait, lines, log):
    import wave

    joined=folder/'presenter.wav'
    clips=[]
    result=folder/'presenter.mp4'
    position=0
    with wave.open(str(joined),'wb') as track:
        for n,_ in enumerate(lines):
            with wave.open(str(folder/f'speech-{n}.wav')) as clip:
                if n==0:
                    track.setparams(clip.getparams())
                rate=clip.getframerate()
                width=clip.getsampwidth()*clip.getnchannels()
                padding=.55
                clips.append(dict(start=position,path=str(result)))
                lead=round(rate*.12)
                tail=round(rate*(padding-.12))
                track.writeframes(b'\0'*(lead*width))
                track.writeframes(clip.readframes(clip.getnframes()))
                track.writeframes(b'\0'*(tail*width))
                position+=(lead+clip.getnframes()+tail)/rate
    spec=folder/'talking.json'
    spec.write_text(json.dumps(dict(models=str(MODEL_HOME),ffmpeg=media.ffmpeg(),portrait=str(portrait),
                                    audio=str(joined),output=str(result))),encoding='utf-8')
    with log.open('a',encoding='utf-8') as sink:
        subprocess.run([voices.MEDIA_PY,'-I',str(WORKER.with_name('talking_worker.py')),str(spec)],
                       stdout=sink,stderr=subprocess.STDOUT,check=True,timeout=2700,
                       creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if result.stat().st_size<16384:
        raise ValueError('The local presenter renderer returned an incomplete video')
    return clips


def render(a, job, script, brand, profile):
    root,portrait,traits,seed=portraits(a,job,profile)
    folder=Path(tempfile.mkdtemp(prefix=f"render-{job['id']}-",dir=root))
    log=folder/'render.log'
    common=dict(models=str(MODEL_HOME),portrait=str(portrait),negative=
        'CGI, beauty filter, glossy plastic skin, unnatural eyes, wax skin, distorted face, asymmetric features, warped hands, text, watermark, jerky movement')
    lines=narr_lines(script)
    production=creative_memory.plan(models.run,models.MEDIUM,profile.get('specialist','25'),profile,script,lines)
    (folder/'production-plan.json').write_text(json.dumps(production,indent=2),encoding='utf-8')
    clips=[]
    motions=(('Natural blink, steady eye contact and relaxed posture.',
              'Very slight natural head movement and breathing, steady handheld camera.',
              'Relaxed expression with a subtle smile and a steady shot.') if profile['id'] else
             ('Gentle camera movement, everyday lighting.', 'Slow pan across the subject.', 'Natural ambient movement.'))
    if production['motion']=='steady':
        motions=('Steady camera with subtle natural movement.',)
    direction=f"{creative_memory.FRAMING[production['framing']]}, {creative_memory.LIGHT[production['lighting']]}. "
    for i,_ in enumerate(lines):
        subject=('The same fictional adult presenter in the reference frame, unchanged appearance, outfit and setting. '
                 'Candid eye-level interview framing and natural expressions. ' if profile['id'] else
                 'Keep the composition, location and visible objects from the reference frame. ')
        clips.append(dict(number=i+1,path=str(folder/f'motion-{i}.mp4'),seed=seed+job['content']*100+i,
                          prompt=('Photoreal documentary footage. '+direction+subject+motions[i%len(motions)]+' Company context: '
                                  +profile.get('company_context','')[:480]+' Scene topic: '+lines[i][:160])))
    audio=voices.run_worker([dict(op='tts',engine='piper',model=('en_US-joe-medium' if re.search(r'\bmale\b',profile.get('voice_profile',''),re.I) else 'en_US-kristin-medium'),speaker=None,
                                  text=line.replace('VIN','V I N').replace('DM','D M'),speed=creative_memory.TEMPO[production['tempo']],energy=.45,
                                  out=str(folder/f'speech-{i}.wav')) for i,line in enumerate(lines)])
    if len(audio)!=len(lines) or not all(item.get('ok') for item in audio):
        raise RuntimeError('The local narration worker did not finish all scenes')
    talking=bool(profile['id'])
    with models.gpu_hold('Local Reel production'):
        prepare_reference(a,job,profile,folder=folder,common=common,production=production)
        if talking:
            clips=talking_track(folder,portrait,lines,log)
            detail=folder/'creator-detail.png'
            prompt=('Vertical candid smartphone photograph, subtle daylight, authentic materials, a close detail of '
                    'ordinary tools or notes relevant to the kind of work described below. One simple composition, '
                    'no faces, no hands, no readable text, no logos, no recognizable products or inventory claims. '
                    'Illustrative fictional setting. Company context: '+profile.get('company_context','')[:650])
            try:
                infer(dict(common,stage='portrait',shot='detail',portrait=str(detail),seed=seed+job['content'],prompt=prompt),folder,log)
            except (OSError,subprocess.SubprocessError) as error:
                detail.unlink(missing_ok=True)
                with log.open('a',encoding='utf-8') as sink:
                    sink.write(f'Illustrative cutaway skipped: {error}\n')

        else:
            infer(dict(common,stage='motion',clips=clips),folder,log)
    if talking:
        return assemble_creator(folder,clips,lines,profile['name'])
    return assemble(folder,clips,lines,brand,profile['name'])


def finish(a,job,output):
    import marketing as mk
    with a.db() as c:
        c.execute('begin immediate')
        item=mk.item(c,job['company'],job['content'])
        active=c.execute("select state from reel_jobs where id=?",(job['id'],)).fetchone()
        if not active or active[0] not in ('Queued','Rendering'):
            return
        if item['hash']!=job['hash'] or item['version']!=job['version'] or item['prep_status']!='Rendering video' or item['status']!='SUBMITTED_FOR_REVIEW':
            c.execute("update reel_jobs set state='Superseded',updated=? where id=?",(a.now(),job['id']))
            return
        engine=('SadTalker with local Piper narration' if (output.parent/'talking.json').is_file() else
                'Wan with local Piper narration' if (output.parent/'motion.json').is_file() else '')
        if engine and (output.parent/'creator.ass').is_file():
            engine+=' · Creator-style edit'
        name=f"Local Reel {item['id']} - {json.loads(job['profile'])['name'] or 'Company visuals'}.mp4"
        asset=mk.add_asset(a,c,job['company'],'video',name,output.read_bytes(),
                           license='Locally generated motion and synthetic narration; SadTalker or Wan 2.2, as selected by the draft')
        mk.edit_item(c,job['company'],job['content'],dict(media=[asset]))
        c.execute("update reel_jobs set state='Done',asset=?,updated=?,engine=? where id=?",(asset,a.now(),engine,job['id']))
        mk.audit(c,'local video','generated preview',job['company'],f"draft {job['content']}",detail=name)


def execute(a,job):
    import marketing as mk
    try:
        with a.db() as c:
            item=mk.item(c,job['company'],job['content'])
            brand=mk.company(c,job['company'])['name']
        if item['hash']!=job['hash'] or item['version']!=job['version']:
            with a.db() as c:c.execute("update reel_jobs set state='Superseded',updated=? where id=?",(a.now(),job['id']))
            return
        profile=json.loads(job['profile'])
        missing_presenter=bool(profile['id']) and not talking_ready()
        if (not runtime_status() and not profile['id']) or missing_presenter:
            with models.gpu_hold('Preparing local character reference'):
                prepare_reference(a,job,profile)
            state='Waiting for presenter model' if missing_presenter else 'Waiting for model'
            with a.db() as c:
                c.execute("update reel_jobs set state=?,updated=? where id=? and state='Rendering'",(state,a.now(),job['id']))
            return
        output=render(a,job,item['caption'],brand,profile)
        finish(a,job,output)
    except Exception as exc:
        with a.db() as c:
            message=str(exc)[:320] if isinstance(exc,ValueError) else f'{type(exc).__name__}: see local Reel render log'
            changed=c.execute("update reel_jobs set state='Failed',error=?,updated=? where id=? and state='Rendering'",(message,a.now(),job['id'])).rowcount
            if changed:c.execute("update content set prep_status='Local video failed' where id=? and hash=? and version=? and prep_status='Rendering video'",
                      (job['content'],job['hash'],job['version']))
    finally:
        RUNNING.release()


def recover(c):
    c.execute("update reel_jobs set state='Queued' where state='Rendering'")


def start_installer(a):
    global _INSTALLER, _INSTALL_RETRY
    if runtime_status() or time.monotonic() < _INSTALL_RETRY:
        return
    if _INSTALLER and _INSTALLER.poll() is None:
        return
    with a.db() as c:
        pending=c.execute("select 1 from reel_jobs where state in ('Queued','Waiting for model') limit 1").fetchone()
    if not pending:
        return
    _INSTALL_RETRY=time.monotonic()+180
    with (a.HOME/'video-model-install.log').open('a',encoding='utf-8') as log:
        _INSTALLER=subprocess.Popen(
            [voices.MEDIA_PY,'-u',str(WORKER.with_name('video_model_install.py')),str(MODEL_HOME/'wan-local')],
            stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),
            env=dict(os.environ,HF_HOME=str(MODEL_HOME/'hf')))


def tick(a):
    import agents

    start_installer(a)
    if not (MODEL_HOME/'video-runtime'/'diffusers'/'__init__.py').is_file() or not RUNNING.acquire(False):
        return 0
    launched=False
    try:
        with a.db() as c:
            if agents.paused(c):
                return 0
            import marketing as mk
            jobs=c.execute("""select j.*,x.agent,x.platform from reel_jobs j join companies co on co.id=j.company
                              join content x on x.id=j.content and x.company_id=j.company
                             where (j.state='Queued' or (j.state='Waiting for model' and ?) or (j.state='Waiting for presenter model' and ?))
                               and co.status='Active' order by j.id""",(int(runtime_status()),int(talking_ready()))).fetchall()
            row=None
            for candidate in jobs:
                agent=candidate['agent'] or mk.SPECIALIST.get(candidate['platform'])
                enabled=c.execute("select 1 from agents where id=? and control='On' and build='Built'",(agent,)).fetchone()
                if enabled and __import__('rotation').available(c,candidate['company'],agent) and mk.may_work(c,agent,candidate['company'],candidate['platform']):
                    row=candidate
                    break
            if not row:
                return 0
            c.execute("update reel_jobs set state='Rendering',started=?,updated=? where id=?",(a.now(),a.now(),row['id']))
        threading.Thread(target=execute,args=(a,dict(row)),daemon=True,name=f"LocalReel-{row['id']}").start()
        launched=True
        return 1
    finally:
        if not launched:
            RUNNING.release()
