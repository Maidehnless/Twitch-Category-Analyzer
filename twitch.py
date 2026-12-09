import json, time, hashlib, threading

lock = threading.Lock()
cache = {}
import datetime
from urllib.request import Request, urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError

def request(url,headers=None,body=None):
    try:
        with urlopen(Request(url,body,headers or {}),timeout=25) as r:
            return json.load(r)
    except HTTPError as e:
        raise ValueError({400:'Check the category or credentials.',401:'Check your Twitch Client ID and secret.',429:'Twitch request limit reached. Wait a minute and retry.'}.get(e.code,'Twitch returned HTTP '+str(e.code))) from None

def scan(p, route="scan", progress=None):
    cid=p['client'].strip()
    body=urlencode(dict(client_id=cid,client_secret=p['secret'].strip(),grant_type='client_credentials')).encode()
    key=hashlib.sha256(body).digest()
    with lock:
        if route=='verify' or cache.get('key')!=key or time.monotonic()>=cache.get('expiry',0):
            auth=request('https://id.twitch.tv/oauth2/token',body=body)
            cache.update(key=key,token=auth['access_token'],expiry=time.monotonic()+min(3600,auth['expires_in']-60))
        token=cache['token']
    def get(endpoint,**params):
        return request('https://api.twitch.tv/helix/'+endpoint+'?'+urlencode(params,doseq=True),
                       {'Client-Id':cid,'Authorization':'Bearer '+token})
    if route=='verify':
        get('games/top',first=1)
        return True
    if route=='profiles':
        profiles={}
        for i in range(0,len(p['ids']),100):
            result=get('users',id=p['ids'][i:i+100])
            for user in result['data']:
                kind=user.get('broadcaster_type')
                profiles[user['id']]={'':'non-affiliate','partner':'partner','affiliate':'affiliate'}.get(kind,'unknown')
            time.sleep(.10)
        return profiles
    if route=='/categories':
        query=p.get('query','').strip()
        endpoint='search/categories' if query else 'games/top'
        args=dict(query=query,first=50) if query else dict(first=20)
        if query and p.get('cursor'): args['after']=p['cursor']
        items={}
        seen=set()
        while True:
            page=get(endpoint,**args)
            for item in page['data']:
                items[item['id']]=item['name']
            cursor=page.get('pagination',{}).get('cursor')
            if query or len(items)>=20 or not cursor or cursor in seen: break
            seen.add(cursor)
            args['after']=cursor
        return dict(names=list(items.values())[:50 if query else 20],cursor=cursor if query else None)
    results=[]
    ids=set()
    targets=p['names'][:20]
    for index,name in enumerate(targets,1):
        def report(fraction):
            if progress:progress(index,len(targets),name,fraction)
        report(0)
        try:
            games=get('games',**({'id':name} if name.isdecimal() else {'name':name}))['data']
            if not games:
                raise ValueError('No match. Use the exact Twitch category name or numeric ID.')
            game=games[0]
            if game['id'] in ids: continue
            ids.add(game['id'])
            params=dict(game_id=game['id'],first=100)

            rows={}
            seen=set()
            report(0.5)
            while True:
                page=get('streams',**params)
                for s in page['data']:
                    rows[s['user_id']]=dict(uid=s['user_id'],stream=s['id'],login=s['user_login'],
                        v=s['viewer_count'],started=s['started_at'],lang=s.get('language') or 'unknown',
                        timestamp=datetime.datetime.fromisoformat(s['started_at'].replace('Z','+00:00')).timestamp())
                cursor=page.get('pagination',{}).get('cursor')
                if not cursor: break
                if cursor in seen: raise ValueError('Repeated page. Incomplete scan discarded.')
                seen.add(cursor)
                report(1-0.5/(1+len(seen)))
                params['after']=cursor
                time.sleep(.10)
            at=time.time()
            for row in rows.values():
                row['age']=max(0,(at-row['timestamp'])/60)
            results.append(dict(name=game['name'],rows=list(rows.values()),at=at))
        except ValueError as e: results.append(dict(name=name,error=str(e)))
        except Exception: results.append(dict(name=name,error='Connection or response error. Retry this category.'))
        finally:report(1)
    return results

