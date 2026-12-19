"""Testable search logic for CafeFinder V6; no Streamlit imports."""
from __future__ import annotations
import re
from datetime import time
from difflib import SequenceMatcher
from data_sources import known, normalized, safe_float, address_key

DAYS='一二三四五六日'

def query_score(row:dict,query:str)->float:
    """Match names/address, with case/whitespace-insensitive matching and mild typos."""
    q=normalized(query)
    if not q:return 1.
    name=normalized(row.get('name'))
    address=normalized(row.get('address'))
    if q==name:return 4.
    if q in name:return 3.5
    if q in address:return 2.
    if len(q)>=4 and name and SequenceMatcher(None,q,name).ratio()>=0.74:
        return 1.0 + SequenceMatcher(None,q,name).ratio()
    return 0.

def intervals_for_day(hours:str,day:str):
    """Supports normalized '一 09:00-18:00;二 休息' format only."""
    if not known(hours):return None
    for piece in str(hours).split(';'):
        piece=piece.strip()
        if not piece.startswith(day+' '):continue
        content=piece[2:].strip()
        if content=='休息':return []
        hits=re.findall(r'(\d{1,2}):(\d{2})\s*[-–~]\s*(\d{1,2}):(\d{2})',content)
        if not hits:return None
        return [(int(h)*60+int(m),int(eh)*60+int(em)) for h,m,eh,em in hits]
    return None

def open_at(hours:str,day:str,at:time):
    curr=intervals_for_day(hours,day)
    if curr is None:return None
    prev=intervals_for_day(hours,DAYS[(DAYS.index(day)-1)%7])
    minute=at.hour*60+at.minute
    for start,end in curr:
        if end==0: end=1440
        if start<=minute< (1440 if end<start else end):return True
    if prev is not None:
        for start,end in prev:
            if end not in (0,1440) and end<start and minute<end:return True
    return False if prev is not None else None

def item_result(row:dict, f:dict, unknown_allowed:bool=True):
    score=query_score(row,f.get('query',''))
    if not score:return None
    area=f.get('area','不限')
    if area!='不限' and area not in str(row.get('district',''))+str(row.get('address','')):
        return None
    checks=[]
    for checked,key,acceptable in (
       (f.get('wifi'), 'wifi', {'有'}),
       (f.get('socket'), 'socket', {'多','部分'}),
       (f.get('pet'), 'pet', {'有','狗可'}),
       (f.get('savory'), 'savory', {'有'}),
       (f.get('unlimited'), 'limit', {'不限時'}),
    ):
        if checked:
            value=row.get(key,'')
            checks.append(None if not known(value) else value in acceptable)
    if f.get('hours'):
        checks.append(open_at(row.get('hours',''),f['day'],f['at']))
    if f.get('rating',0):
        val=safe_float(row.get('google_rating'))
        checks.append(None if val is None else val>=f['rating'])
    if f.get('budget',0):
        val=safe_float(row.get('min_spend'))
        checks.append(None if val is None else val<=f['budget'])
    if f.get('duration',0):
        minutes=safe_float(row.get('minutes'))
        checks.append(True if row.get('limit')=='不限時' else None if minutes is None else minutes>=f['duration'])
    if any(x is False for x in checks):return None
    pending=sum(x is None for x in checks)
    if pending and not unknown_allowed:return None
    completeness=sum(known(row.get(k)) for k in ('wifi','socket','limit','hours','pet','savory','min_spend'))
    return {'row':row,'unverified':pending,'matched':len(checks)-pending,
            'completeness':completeness,'search_score':score}

def search_rows(rows:list[dict],filters:dict,unknown_allowed=True,sort='推薦'):
    items=[x for row in rows if (x:=item_result(row,filters,unknown_allowed)) is not None]
    if sort=='店名':
        items.sort(key=lambda x: str(x['row'].get('name','')).casefold())
    elif sort=='資訊最完整':
        items.sort(key=lambda x:(-x['completeness'],x['unverified'],-x['search_score'],str(x['row'].get('name',''))))
    else:
        items.sort(key=lambda x:(x['unverified'],-x['search_score'],-x['completeness'],str(x['row'].get('name',''))))
    return items


def parse_google_results(data:dict, area:str="不限"):
    """Transient Google result presentation only; no merging into our database."""
    out=[]
    for place in data.get('places',[]):
        address=str(place.get('formattedAddress',''))
        name=str((place.get('displayName') or {}).get('text',''))
        if not name:continue
        loc=place.get('location') or {}
        # Google locationBias is not a strict geographical filter.
        if not any(city in address for city in ('台北市','臺北市','Taipei City')):
            continue
        if area != '不限' and area not in address:
            continue
        out.append({'id':str(place.get('id','')),'name':name,'address':address,
                    'lat':loc.get('latitude'),'lon':loc.get('longitude'),
                    'maps':str(place.get('googleMapsUri') or ''), 'rating':place.get('rating'),
                    'count':place.get('userRatingCount'), 'opening':place.get('regularOpeningHours') or {},
                    'attributions':place.get('attributions') or []})
    return out


def google_hours(opening):
    # Convert weekly periods to local format; missing or malformed schedules stay unknown.
    periods=opening.get('periods')
    if not periods:return ''
    weekdays='日一二三四五六'; out={d:[] for d in weekdays}
    try:
        if len(periods)==1 and 'close' not in periods[0] and all(periods[0]['open'].get(k,0)==0 for k in ('day','hour','minute')):
            return ';'.join(f'{d} 00:00-24:00' for d in weekdays)
        for period in periods:
            a,b=period['open'],period['close']; day=weekdays[a['day']]
            span=(b['day']-a['day'])%7
            if span>1:return ''
            start=a.get('hour',0)*60+a.get('minute',0); end=b.get('hour',0)*60+b.get('minute',0)
            if span==1 and end>=start and end!=0:return ''
            out[day].append(f'{start//60:02}:{start%60:02}-{end//60:02}:{end%60:02}')
        return ';'.join(f'{d} '+(', '.join(out[d]) if out[d] else '休息') for d in weekdays)
    except (KeyError,TypeError,ValueError,IndexError):return ''


def match_google_local(place, rows):
    # Presentation-only cross-reference; exact normalized address + name, not an imported record.
    addr=address_key(place.get('address')); name=normalized(place.get('name'))
    if not addr or not name:return None
    matches=[r for r in rows if address_key(r.get('address'))==addr and normalized(r.get('name'))==name]
    return matches[0] if len(matches)==1 else None


def combined_google_items(places, rows, filters, unknown_allowed=True, sort='推薦'):
    """Transient view: never write Google fields into local records, exports or map pins."""
    items=[]; seen=set(); matched_ids=set()
    for p in places:
        ident=p.get('id') or (p.get('name'),p.get('address'))
        if ident in seen:continue
        seen.add(ident)
        local=match_google_local(p,rows)
        if local:matched_ids.add(str(local['id']))
        view=dict(local or {})
        view.update(name=p['name'],address=p['address'],google_rating=p.get('rating'))
        hours=google_hours(p.get('opening') or {})
        if hours:view['hours']=hours
        # Google has already selected the relevant results; don't reject its synonyms by rechecking query.
        f={**filters,'query':''}
        result=item_result(view,f,unknown_allowed)
        if result:items.append({'place':p,'local':local,'unverified':result['unverified'],'matched':result['matched'],'completeness':result['completeness']})
    if sort=='Google 評分由高到低':items.sort(key=lambda i:(i['unverified'],-(safe_float(i['place'].get('rating')) or -1)))
    elif sort=='店名':items.sort(key=lambda i:i['place']['name'])
    elif sort=='資訊最完整':items.sort(key=lambda i:(i['unverified'],-i['completeness']))
    else:items.sort(key=lambda i:i['unverified'])
    return items,matched_ids
