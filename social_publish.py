"""Owner-authorized posting via fixed provider API endpoints."""
import json
import mimetypes
import secrets
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

import vault


LINKEDIN = 'https://api.linkedin.com'
LINKEDIN_HEADERS = {'LinkedIn-Version': '202609', 'X-Restli-Protocol-Version': '2.0.0'}
META = 'https://graph.facebook.com/v26.0'
META_UPLOAD = 'https://rupload.facebook.com/ig-api-upload/v26.0'
X_API = 'https://api.x.com/2'
YOUTUBE = 'https://youtube.googleapis.com'
REDDIT = 'https://oauth.reddit.com'
PLATFORMS = {'linkedin': 'LinkedIn text posts', 'instagram': 'Instagram Reels',
             'facebook': 'Facebook Page posts and Reels', 'x': 'X text posts', 'youtube': 'YouTube videos and Shorts',
             'reddit': 'Reddit text posts to a selected community'}
MARKER = 'OmniDesk publishing account'


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


opener = build_opener(NoRedirect)


def request(url, token, *, payload=None, stream=None, headers=None, method=None):
    auth = {'Authorization': 'Bearer ' + token, 'Accept': 'application/json'}
    auth.update(headers or {})
    data = stream
    if payload is not None:
        auth['Content-Type'] = 'application/json'
        data = json.dumps(payload).encode()
    try:
        with opener.open(Request(url, data=data, headers=auth, method=method), timeout=45) as response:
            raw = response.read(1024 * 1024)
            metadata = response.headers
    except HTTPError as exc:
        code = exc.code
        exc.close()
        raise ValueError(f'Social provider returned HTTP {code}') from None
    except (URLError, TimeoutError, OSError):
        raise ValueError('Social provider did not confirm the request. Check the account before retrying.') from None
    try:
        return (json.loads(raw) if raw else {}), metadata
    except ValueError:
        raise ValueError('Social provider returned an unreadable response') from None


def identity(platform, token, organization=''):
    if platform == 'linkedin' and organization:
        if not re.fullmatch(r'[0-9]+',organization):
            raise ValueError('Enter the numeric LinkedIn Page ID')
        target = 'urn:li:organization:' + organization
        query = urlencode({'q':'roleAssignee','state':'APPROVED','count':100})
        records, _ = request(LINKEDIN + '/rest/organizationAcls?' + query, token, headers=LINKEDIN_HEADERS)
        allowed = any(row.get('organization') == target and row.get('state') == 'APPROVED'
                      and row.get('role') in ('ADMINISTRATOR','CONTENT_ADMIN')
                      for row in records.get('elements',[]))
        if not allowed:
            raise ValueError('LinkedIn did not confirm administrator or content administrator access to that Page')
        return target, 'LinkedIn Page ' + organization
    if platform == 'linkedin':
        profile, _ = request(LINKEDIN + '/v2/userinfo', token)
        actor = profile.get('sub', '')
        if not re.fullmatch(r'[A-Za-z0-9_-]+', actor):
            raise ValueError('LinkedIn returned no member identity. The token must have OpenID profile access.')
        return 'urn:li:person:' + actor, str(profile.get('name') or actor)
    if platform == 'instagram':
        page, _ = request(META + '/me?' + urlencode({'fields': 'name,instagram_business_account{id,username}'}), token)
        account = page.get('instagram_business_account') or {}
        actor = str(account.get('id', ''))
        if not re.fullmatch(r'[0-9]+', actor):
            raise ValueError('This Page token did not identify a linked professional Instagram account.')
        return actor, '@' + str(account.get('username') or actor)
    if platform == 'facebook':
        page, _=request(META+'/me?fields=id,name,category',token)
        actor=str(page.get('id',''))
        if not re.fullmatch(r'[0-9]+',actor) or not page.get('category'):
            raise ValueError('Enter a Facebook Page access token')
        return actor,str(page.get('name') or actor)
    if platform == 'x':
        record, _=request(X_API+'/users/me',token)
        user=record.get('data') or {}
        actor=str(user.get('id',''))
        if not re.fullmatch(r'[0-9]+',actor):
            raise ValueError('Enter an X user access token with users.read and tweet.write permissions')
        return actor,'@'+str(user.get('username') or actor)
    if platform == 'youtube':
        result, _=request(YOUTUBE+'/youtube/v3/channels?part=snippet&mine=true',token)
        channels=result.get('items') or []
        if len(channels)!=1 or not re.fullmatch(r'UC[A-Za-z0-9_-]{22}',str(channels[0].get('id',''))):
            raise ValueError('YouTube did not identify a single authorized channel')
        return channels[0]['id'],str(channels[0].get('snippet',{}).get('title') or channels[0]['id'])
    if platform=='reddit':
        community=organization.removeprefix('r/').lower()
        if not re.fullmatch(r'[A-Za-z0-9_]{1,21}',community):
            raise ValueError('Enter the subreddit allowed for this connection')
        headers={'User-Agent':'desktop:omnidesk:9.0'}
        user,_=request(REDDIT+'/api/v1/me',token,headers=headers)
        actor=str(user.get('id',''))
        name=str(user.get('name',''))
        if not re.fullmatch(r'[A-Za-z0-9]+',actor) or not re.fullmatch(r'[A-Za-z0-9_-]+',name):
            raise ValueError('Reddit did not identify the authorized user')
        area,_=request(f'{REDDIT}/r/{community}/about',token,headers=headers)
        info=area.get('data') or {}
        if str(info.get('display_name','')).lower()!=community or info.get('user_is_banned'):
            raise ValueError('Reddit did not verify access to the selected community')
        return f'{actor}:{community}',f'u/{name} → r/{community}'
    raise ValueError('Automatic publishing is unavailable for this platform')


def connect(a, cid, platform, token, pin, organization=''):
    vault.verify(a, pin, 'connect publishing account')
    token = token.strip()
    if not token or len(token) > 8000 or any(ch.isspace() for ch in token):
        raise ValueError('Enter a provider-issued access token')
    with a.db() as c:
        enabled = c.execute('select enabled from company_platforms where company_id=? and platform=?',
                            (cid, platform)).fetchone()
        if not enabled or not enabled[0]:
            raise ValueError('Enable this platform for the selected company first')
    actor, label = identity(platform, token, organization)
    with a.db() as c:
        c.execute("update credentials set status='Superseded' where company_id=? and platform=? and note=? and status='Connected'",
                  (cid,platform,MARKER))
        cid_credential = vault.save(c, cid, platform, actor, label, token, 'oauth')
        c.execute('update credentials set note=? where id=?', (MARKER, cid_credential))
    return dict(account=label, platform=platform)


def connection(c, cid, platform, credential=0):
    return c.execute("""select * from credentials where company_id=? and platform=? and note=? and status='Connected'
                        and (token_expiry=0 or token_expiry>?) and (?=0 or id=?) order by id desc limit 1""",
                     (cid, platform, MARKER, int(time.time()), credential, credential)).fetchone()


def attachments(c, x):
    assets = []
    for entry in json.loads(x['media'] or '[]'):
        aid = entry.get('asset', entry.get('id')) if isinstance(entry, dict) else entry
        asset = c.execute('select * from company_assets where company_id=? and id=?', (x['company_id'], aid)).fetchone()
        if not asset:
            raise ValueError('An attached file is missing from this company library')
        assets.append(asset)
    return assets


def supported(x, assets):
    platform=x['platform']
    if platform in ('linkedin','x','facebook') and x['ctype']=='post' and not assets and caption(x):
        return
    if platform=='reddit' and x['ctype']=='post' and not assets:
        title,body=reddit_copy(x)
        if title and len(title)<=300 and body:
            return
        raise ValueError('Reddit posts need a title on the first line followed by the body')
    if platform=='facebook' and x['ctype']=='post' and len(assets)==1:
        asset=assets[0]
        if asset['kind'] in ('photo','stock') and asset['path'].lower().endswith(('.jpg','.jpeg','.png')) and asset['bytes']<=10*1024*1024:
            return
    video_format=(platform in ('instagram','facebook') and x['ctype']=='reel') or (platform=='youtube' and x['ctype'] in ('short','video'))
    if video_format and len(assets)==1 and assets[0]['kind']=='video' and assets[0]['path'].lower().endswith(('.mp4','.mov')):
        return
    raise ValueError(f"Automatic publishing for {platform} does not support this format or attachment.")


def bind(c, x):
    row = connection(c, x['company_id'], x['platform'])
    if row is None:
        raise ValueError('Connect a publishing account for this company and platform in Marketing > Platforms')
    supported(x, attachments(c, x))
    return row['id']


def caption(x):
    copy=(x['social_caption'] if 'social_caption' in x.keys() else '') or x['caption']
    return '\n\n'.join(str(part).strip() for part in (copy,x['hashtags'],x['cta']) if str(part).strip())


def linkedin(token, target, x):
    if len(caption(x)) > 3000:
        raise ValueError('LinkedIn text exceeds the 3,000-character limit')
    _, headers = request(LINKEDIN + '/rest/posts', token, payload={
        'author': target, 'commentary': caption(x), 'visibility': 'PUBLIC',
        'distribution': {'feedDistribution': 'MAIN_FEED', 'targetEntities': [], 'thirdPartyDistributionChannels': []},
        'lifecycleState': 'PUBLISHED', 'isReshareDisabledByAuthor': False,
    }, headers=LINKEDIN_HEADERS)
    post = headers.get('x-restli-id', '')
    if not re.fullmatch(r'urn:li:(?:share|ugcPost):[0-9]+', post):
        raise ValueError('LinkedIn did not confirm a post ID. Check the profile before retrying.')
    return 'https://www.linkedin.com/feed/update/' + post + '/'


def upload_meta_video(url,token,video):
    with video.open('rb') as stream:
        length=str(video.stat().st_size)
        uploaded,_=request(url,token,stream=stream,headers={
            'Authorization':'OAuth '+token,'offset':'0','file_size':length,
            'Content-Length':length,'Content-Type':'application/octet-stream',
        })
    if uploaded.get('success') is not True:
        raise ValueError('Meta did not confirm the video upload')


def instagram(token, target, x, video):
    if len(caption(x)) > 2200:
        raise ValueError('Instagram caption exceeds the 2,200-character limit')
    container, _ = request(f'{META}/{target}/media', token, payload={
        'media_type': 'REELS', 'caption': caption(x), 'upload_type': 'resumable',
    })
    container_id = str(container.get('id', ''))
    if not re.fullmatch(r'[0-9]+', container_id):
        raise ValueError('Instagram did not return an upload container')
    upload_meta_video(f'{META_UPLOAD}/{container_id}',token,video)
    for _ in range(25):
        state, _ = request(f'{META}/{container_id}?fields=status_code', token)
        code = state.get('status_code')
        if code == 'FINISHED':
            break
        if code != 'IN_PROGRESS':
            raise ValueError('Instagram could not process the video')
        time.sleep(3)
    else:
        raise ValueError('Instagram video processing timed out before publication')
    posted, _ = request(f'{META}/{target}/media_publish', token, payload={'creation_id': container_id})
    post_id = str(posted.get('id', ''))
    if not re.fullmatch(r'[0-9]+', post_id):
        raise ValueError('Instagram did not confirm a post ID. Check the profile before retrying.')
    info, _ = request(f'{META}/{post_id}?fields=permalink', token)
    if not re.fullmatch(r'https://(?:www\.)?instagram\.com/(?:reel|p)/[A-Za-z0-9_-]+/?', info.get('permalink', '')):
        raise ValueError('Instagram returned a post ID but no permalink. Check the profile before retrying.')
    return info['permalink']


def facebook(token,target,x,photo=None):
    if photo:
        boundary=secrets.token_hex(16)
        mime=mimetypes.guess_type(photo.name)[0]
        headers={'Content-Type':f'multipart/form-data; boundary={boundary}'}
        body=(f'--{boundary}\r\nContent-Disposition: form-data; name="caption"\r\n\r\n{caption(x)}\r\n'
              f'--{boundary}\r\nContent-Disposition: form-data; name="source"; filename="image{photo.suffix.lower()}"\r\n'
              f'Content-Type: {mime}\r\n\r\n').encode()+photo.read_bytes()+f'\r\n--{boundary}--\r\n'.encode()
        posted,_=request(f'{META}/{target}/photos',token,stream=body,headers=headers)
        post=str(posted.get('post_id',''))
    else:
        body=urlencode({'message':caption(x)}).encode()
        posted,_=request(f'{META}/{target}/feed',token,stream=body,
                         headers={'Content-Type':'application/x-www-form-urlencoded'})
        post=str(posted.get('id',''))
    if not re.fullmatch(rf'{target}_[0-9]+',post):
        raise ValueError('Facebook did not confirm a Page post ID. Check the Page before retrying.')
    info,_=request(f'{META}/{post}?fields=permalink_url',token)
    permalink=info.get('permalink_url','')
    parsed=urlsplit(permalink)
    if parsed.scheme!='https' or parsed.netloc not in ('facebook.com','www.facebook.com','m.facebook.com') or not parsed.path.strip('/'):
        raise ValueError('Facebook did not confirm the post link. Check the Page before retrying.')
    return permalink


def facebook_reel(token,target,x,video):
    edge=f'{META}/{target}/video_reels'
    session,_=request(edge,token,payload={'upload_phase':'start'})
    video_id=str(session.get('video_id',''))
    if not re.fullmatch(r'[0-9]+',video_id):
        raise ValueError('Facebook did not return a Reel upload ID')
    version=META.rsplit('/',1)[-1]
    upload_meta_video(f'https://rupload.facebook.com/video-upload/{version}/{video_id}',token,video)
    published,_=request(edge,token,payload={'upload_phase':'finish','video_id':video_id,
                                            'video_state':'PUBLISHED','description':caption(x)})
    if published.get('success') is not True:
        raise ValueError('Facebook did not confirm the Reel publication request')
    for _ in range(20):
        info,_=request(f'{META}/{video_id}?fields=status,permalink_url',token)
        status=info.get('status') or {}
        if status.get('video_status')=='error':
            raise ValueError('Facebook could not process the Reel')
        if status.get('video_status')=='ready' and (status.get('publishing_phase') or {}).get('status')=='complete':
            link=info.get('permalink_url','')
            if link.startswith('/') and not link.startswith('//'):
                link='https://www.facebook.com'+link
            parsed=urlsplit(link)
            if parsed.scheme=='https' and parsed.netloc in ('facebook.com','www.facebook.com','m.facebook.com') and parsed.path.strip('/'):
                return link
        time.sleep(3)
    raise ValueError('Facebook did not confirm a live Reel link. Check the Page before retrying.')


def x_post(token,x):
    text=caption(x)
    if len(text)>280:
        raise ValueError('X text posts must fit within 280 characters')
    posted,_=request(X_API+'/tweets',token,payload={'text':text})
    post=str((posted.get('data') or {}).get('id',''))
    if not re.fullmatch(r'[0-9]+',post):
        raise ValueError('X did not confirm a post ID. Check the profile before retrying.')
    return 'https://x.com/i/web/status/'+post


def reddit_copy(x):
    title,_,body=x['caption'].strip().partition('\n')
    text='\n\n'.join(part for part in (body.strip(),str(x['cta']).strip()) if part) if body.strip() else ''
    return title.strip(),text


def reddit_post(token,target,label,x):
    community=target.split(':',1)[1]
    title,body=reddit_copy(x)
    username=label.split(' → ',1)[0]
    form=urlencode({'api_type':'json','sr':community,'kind':'self','title':title,'text':body,'resubmit':'false'}).encode()
    posted,_=request(REDDIT+'/api/submit',token,stream=form,
                     headers={'Content-Type':'application/x-www-form-urlencoded',
                              'User-Agent':'desktop:omnidesk:9.0 (by '+username+')'})
    result=posted.get('json') or {}
    if result.get('errors'):
        raise ValueError('Reddit declined the submission. Check the community rules and account permissions.')
    link=(result.get('data') or {}).get('url','')
    parsed=urlsplit(link)
    if parsed.scheme!='https' or parsed.netloc not in ('www.reddit.com','reddit.com') or not re.match(
            rf'^/r/{community}/comments/[A-Za-z0-9]+(?:/|$)',parsed.path,re.I):
        raise ValueError('Reddit did not confirm the requested community post. Check the account before retrying.')
    return link


def youtube_title(x):
    copy=(x['social_caption'] if 'social_caption' in x.keys() else '') or x['caption']
    title=' '.join(copy.split())
    return title if len(title)<=100 else title[:97].rsplit(' ',1)[0]+'…'


def youtube(token,x,video,synthetic):
    title=youtube_title(x)
    description=caption(x)
    if not title or len(description.encode('utf8'))>5000:
        raise ValueError('YouTube needs a title and a description no longer than 5,000 bytes')
    media_type='video/quicktime' if video.suffix.lower()=='.mov' else 'video/mp4'
    size=str(video.stat().st_size)
    _, headers=request(YOUTUBE+'/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status',token,
        payload={'snippet':{'title':title,'description':description,'categoryId':'22'},
                 'status':{'privacyStatus':'public','containsSyntheticMedia':synthetic}},
        headers={'X-Upload-Content-Type':media_type,'X-Upload-Content-Length':size})
    location=headers.get('Location','')
    target=urlsplit(location)
    if target.scheme!='https' or target.netloc not in ('youtube.googleapis.com','www.googleapis.com') or target.path!='/upload/youtube/v3/videos':
        raise ValueError('YouTube returned an invalid upload location')
    with video.open('rb') as stream:
        uploaded,_=request(location,token,method='PUT',stream=stream,headers={'Content-Type':media_type,'Content-Length':size})
    video_id=str(uploaded.get('id',''))
    if not re.fullmatch(r'[A-Za-z0-9_-]{11}',video_id):
        raise ValueError('YouTube did not confirm a video ID. Check YouTube Studio before retrying.')
    for _ in range(12):
        records,_=request(YOUTUBE+'/youtube/v3/videos?'+urlencode({'part':'status','id':video_id}),token)
        status=next((row.get('status',{}) for row in records.get('items',[]) if row.get('id')==video_id),{})
        if status.get('privacyStatus') in ('private','unlisted'):
            raise ValueError('YouTube received the video but did not make it public. Check YouTube Studio before retrying.')
        if status.get('uploadStatus')=='processed' and status.get('privacyStatus')=='public':
            return 'https://www.youtube.com/watch?v='+video_id
        if status.get('uploadStatus') in ('rejected','failed','deleted'):
            raise ValueError('YouTube did not process the upload. Check YouTube Studio before retrying.')
        time.sleep(5)
    raise ValueError('YouTube received the video but public processing is still unconfirmed. Check YouTube Studio before retrying.')


def publish(a, x, credential, assets):
    from pathlib import Path

    token = vault.publishing_token(credential)
    organization = credential['site'].split(':')[-1] if credential['site'].startswith('urn:li:organization:') else ''
    if x['platform']=='reddit':
        organization=credential['site'].split(':')[-1]
    target, label = identity(x['platform'], token, organization)
    if target != credential['site']:
        raise ValueError('The token now identifies a different social account')
    platform=x['platform']
    supported(x,assets)
    if platform=='linkedin':
        return linkedin(token,target,x)
    if platform=='x':
        return x_post(token,x)
    if platform=='reddit':
        return reddit_post(token,target,label,x)
    if not assets:
        return facebook(token,target,x)
    attachment=Path(assets[0]['path']).resolve(strict=True)
    root=(a.HOME/'companies'/str(x['company_id'])).resolve()
    if not attachment.is_relative_to(root) or not attachment.is_file():
        raise ValueError('The approved media is missing from the company library')
    if platform=='facebook' and x['ctype']=='reel':
        return facebook_reel(token,target,x,attachment)
    if platform=='facebook':
        if attachment.stat().st_size>10*1024*1024:
            raise ValueError('Facebook photo exceeds 10 MiB')
        return facebook(token,target,x,attachment)
    if platform=='youtube':
        return youtube(token,x,attachment,'Locally generated' in (assets[0]['license'] or ''))
    return instagram(token,target,x,attachment)
