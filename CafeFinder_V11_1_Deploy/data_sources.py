"""CafeFinder multi-source ingestion, normalization and conservative deduplication.

Google Places data is NEVER ingested into this database. It is only shown separately
in a user-triggered, transient lookup in app.py.
"""
from __future__ import annotations

from difflib import SequenceMatcher
from math import asin, cos, radians, sin, sqrt, floor
from collections import defaultdict
from pathlib import Path
import re
from typing import Any

import pandas as pd
import requests

NOMAD_URL = 'https://cafenomad.tw/api/v1.2/cafes/taipei'
OVERPASS_URL = 'https://overpass-api.de/api/interpreter'
OVERPASS_BACKUP = 'https://overpass.private.coffee/api/interpreter'
# Conservative Taipei-area bbox. Some bordering New Taipei locations could be present;
# entries explicitly labelled New Taipei are removed, other locations are marked uncertain.
BBOX = (24.96, 121.45, 25.22, 121.68)
DISTRICTS = ['中正區','大同區','中山區','松山區','大安區','萬華區','信義區','士林區','北投區','內湖區','南港區','文山區']
FIELDS = ['hours','limit','minutes','socket','wifi','pet','savory',
          'google_rating','min_spend','min_rule']
COLUMNS = ['id','name','address','district','latitude','longitude',*FIELDS,
           'source_labels','source_nomad','source_osm','source_local',
           'official_url','instagram_url','facebook_url','field_sources','note']


def blank_row() -> dict[str,Any]:
    obj = {k:'' for k in COLUMNS}
    obj['field_sources']={}
    return obj


def known(value: Any) -> bool:
    return value is not None and str(value).strip() not in ('','未知','nan','None','待確認')


def normalized(value: Any) -> str:
    return re.sub(r'[^\w\u4e00-\u9fff]+', '', str(value or '').casefold()).replace('_','')


def safe_float(value: Any) -> float | None:
    try:
        val = float(value)
        return val if val == val else None
    except (TypeError,ValueError):
        return None


def district_of(address: str) -> str:
    return next((d for d in DISTRICTS if d in address), '')


def is_taipei_address(address: str) -> bool:
    return bool(re.search(r'(?:台北市|臺北市)', str(address)))


def coords_ok(lat: Any, lon: Any) -> bool:
    a,b=safe_float(lat),safe_float(lon)
    return a is not None and b is not None and BBOX[0]<=a<=BBOX[2] and BBOX[1]<=b<=BBOX[3]


def nomad_to_rows(data: list[dict]) -> list[dict]:
    rows=[]
    for x in data:
        address=str(x.get('address') or '').strip()
        if not is_taipei_address(address):
            continue
        name=str(x.get('name') or '').strip()
        if not name:
            continue
        r=blank_row()
        r.update(id=str(x.get('id') or f"nomad-{normalized(name)}"),name=name,address=address,
                 district=district_of(address),latitude=x.get('latitude') or '',
                 longitude=x.get('longitude') or '',hours=x.get('open_time') or '',
                 limit={'yes':'限時','no':'不限時','maybe':'視情況'}.get(x.get('limited_time'),'未知'),
                 socket={'yes':'多','maybe':'部分','no':'少'}.get(x.get('socket'),'未知'),
                 wifi='有' if (safe_float(x.get('wifi')) or 0)>0 else '未知',
                 source_labels='Cafe Nomad',
                 source_nomad=f"https://cafenomad.tw/shop/{x.get('id','')}",
                 official_url=str(x.get('url') or ''))
        r['field_sources']={k:'Cafe Nomad' for k in FIELDS if known(r.get(k))}
        rows.append(r)
    return rows


def make_osm_query() -> str:
    s,w,n,e=BBOX
    return f'[out:json][timeout:25];area["ISO3166-2"="TW-TPE"]["boundary"="administrative"]->.city;nwr["amenity"="cafe"](area.city)({s},{w},{n},{e});out center;'


def osm_to_rows(elements: list[dict]) -> list[dict]:
    rows=[]
    for x in elements:
        tags=x.get('tags') or {}
        if tags.get('amenity')!='cafe': continue
        name=str(tags.get('name:zh') or tags.get('name') or tags.get('name:en') or '').strip()
        if not name: continue
        center=x.get('center') or {}
        lat=x.get('lat',center.get('lat'))
        lon=x.get('lon',center.get('lon'))
        if not coords_ok(lat,lon): continue
        addr_city=str(tags.get('addr:city') or tags.get('addr:county') or '')
        if '新北' in addr_city or 'New Taipei' in addr_city: continue
        house=str(tags.get('addr:housenumber') or '')
        addr_parts=[str(tags.get(key) or '').strip() for key in ('addr:city','addr:district','addr:street')]
        address=str(tags.get('addr:full') or '').strip() or ''.join([*addr_parts,house]).strip()
        if '新北市' in address: continue
        if not address:
            address='地址未提供（以地圖座標定位；台北市界待確認）'
        elif not is_taipei_address(address) and any(d in address for d in DISTRICTS):
            address='台北市'+address
        pet='狗可' if tags.get('dog')=='yes' else '狗不可' if tags.get('dog')=='no' else '未知'
        internet=tags.get('internet_access','')
        wifi='有' if internet=='wlan' else '無' if internet=='no' else '未知'
        r=blank_row()
        r.update(id=f"osm:{x.get('type','node')}:{x.get('id','')}",name=name,address=address,
                 district=district_of(address),latitude=lat,longitude=lon,
                 hours=str(tags.get('opening_hours') or ''),
                 wifi=wifi,pet=pet,source_labels='OpenStreetMap',
                 source_osm=f"https://www.openstreetmap.org/{x.get('type','node')}/{x.get('id','')}",
                 official_url=str(tags.get('website') or tags.get('contact:website') or ''),
                 instagram_url=str(tags.get('contact:instagram') or ''),
                 facebook_url=str(tags.get('contact:facebook') or ''),
                 note='OSM 的營業時間可能採用 opening_hours 格式，無法全部自動判斷。')
        r['field_sources']={k:'OpenStreetMap' for k in FIELDS if known(r.get(k))}
        rows.append(r)
    return rows


def local_to_rows(path: Path) -> list[dict]:
    df=pd.read_csv(path,dtype=str,keep_default_na=False)
    result=[]
    for x in df.to_dict('records'):
        row=blank_row()
        for k in COLUMNS:
            if k in x and k not in ('field_sources','source_labels'):
                row[k]=x[k]
        row['id']=str(x.get('id') or 'local:'+normalized(x.get('name','')))
        row['district']=district_of(row['address'])
        row['source_local']=str(x.get('source') or '')
        row['source_labels']='內建 CSV（資料待核對）'
        row['field_sources']={k:'內建 CSV（資料待核對）' for k in FIELDS if known(row.get(k))}
        result.append(row)
    return result


def get_nomad(timeout:int=15) -> list[dict]:
    resp=requests.get(NOMAD_URL,timeout=timeout,headers={'User-Agent':'CafeFinderStudentProject/5.0'})
    resp.raise_for_status()
    return nomad_to_rows(resp.json())


def get_osm(timeout:int=32) -> list[dict]:
    # At most two attempts, run by a shared background worker.
    last=None
    for endpoint in (OVERPASS_URL, OVERPASS_BACKUP):
        try:
            resp=requests.post(endpoint,data={'data':make_osm_query()},timeout=(5,timeout),
                headers={'User-Agent':'CafeFinderStudentProject/8.0 (educational project)','Accept':'application/json'})
            resp.raise_for_status()
            payload=resp.json()
            if payload.get('remark'): raise ValueError('Incomplete Overpass response')
            rows=osm_to_rows(payload.get('elements',[]))
            if not rows: raise ValueError('Empty Overpass response')
            return rows
        except (requests.RequestException,ValueError,TypeError) as exc:last=exc
    raise last



def distance_m(a:dict,b:dict) -> float | None:
    la1,lo1,la2,lo2=map(safe_float,(a.get('latitude'),a.get('longitude'),b.get('latitude'),b.get('longitude')))
    if any(v is None for v in (la1,lo1,la2,lo2)): return None
    p1,p2=radians(la1),radians(la2)
    dlat=radians(la2-la1);dlon=radians(lo2-lo1)
    v=sin(dlat/2)**2+cos(p1)*cos(p2)*sin(dlon/2)**2
    return 6371000*2*asin(min(1,sqrt(v)))


def address_key(value):
    # Normalize postal prefixes, Taiwan/Taipei spelling and whitespace, not branch numbers.
    text=str(value or '').replace('臺','台').strip()
    text=re.sub(r'^(?:Taiwan|台灣|中華民國)\s*','',text,flags=re.I)
    text=re.sub(r'^\d{3,6}\s*','',text)
    if not text or '地址未提供' in text:return ''
    return normalized(text)


def same_place(a:dict,b:dict) -> bool:
    na,nb=normalized(a.get('name')),normalized(b.get('name'))
    if not na or not nb:return False
    aa,ab=address_key(a.get('address')),address_key(b.get('address'))
    if aa and ab and aa==ab and (na==nb or SequenceMatcher(None,na,nb).ratio()>=0.85):return True
    distance=distance_m(a,b)
    if distance is None:return False
    # Different specific addresses can be distinct branches; err on the side of not merging.
    if aa and ab and aa!=ab and re.search(r'\d+號',aa) and re.search(r'\d+號',ab):return False
    return distance<=35 and (na==nb or (distance<=20 and SequenceMatcher(None,na,nb).ratio()>=0.9))

def add_field(row:dict,key:str,value:Any,source:str,override:bool=False):
    if not known(value): return
    if override or not known(row.get(key)):
        row[key]=value
        row['field_sources'][key]=source


def merge_rows(local: list[dict],nomad: list[dict],osm:list[dict]) -> list[dict]:
    # Index plausible matches by exact address or nearby coordinate cells.
    # Never use name alone (important for branches of chain stores).
    records=[]; ids={}; addresses=defaultdict(set); cells=defaultdict(set)
    def cell(row):
        lat,lon=safe_float(row.get('latitude')),safe_float(row.get('longitude'))
        if lat is None or lon is None or not coords_ok(lat,lon):return None
        return floor(lat/0.001),floor(lon/0.001)
    def index(i,row):
        ids[row['id']]=i
        addr=address_key(row.get('address'))
        if addr:addresses[addr].add(i)
        c=cell(row)
        if c:cells[c].add(i)
    def find(row):
        if row['id'] in ids:return ids[row['id']]
        candidates=set(addresses.get(address_key(row.get('address')),set()))
        c=cell(row)
        if c:
            for dx in (-1,0,1):
                for dy in (-1,0,1):candidates.update(cells.get((c[0]+dx,c[1]+dy),set()))
        return next((i for i in sorted(candidates) if same_place(records[i],row)),None)
    for dataset,source in [(nomad,'Cafe Nomad'),(local,'內建 CSV'),(osm,'OpenStreetMap')]:
        for x in dataset:
            idx=find(x)
            if idx is None:
                records.append({**x,'field_sources':dict(x.get('field_sources',{}))});index(len(records)-1,records[-1]);continue
            row=records[idx]
            ids[x['id']]=idx
            for k in ('latitude','longitude','official_url','instagram_url','facebook_url','district'):
                if not known(row.get(k)) and known(x.get(k)):row[k]=x[k]
            if not known(row.get('address')) or str(row['address']).startswith('地址未提供'):
                if known(x.get('address')) and not str(x['address']).startswith('地址未提供'):row['address']=x['address']
            for k in FIELDS:
                add_field(row,k,x.get(k),(x.get('field_sources') or {}).get(k,source),override=(source=='內建 CSV'))
            for key in ('source_local','source_nomad','source_osm'):
                if known(x.get(key)) and not known(row.get(key)):row[key]=x[key]
            if source not in row['source_labels']:row['source_labels']+='、'+source
            index(idx,row)
    return records


def apply_approved(records:list[dict],overrides:dict[str,dict]) -> list[dict]:
    for row in records:
        if row['id'] not in overrides:continue
        values=overrides[row['id']]
        for k,v in values.get('fields',{}).items():
            if k in FIELDS: add_field(row,k,v,'使用者回報（管理員已審核）',override=True)
        if '使用者回報' not in row['source_labels']:
            row['source_labels']+='、使用者回報（已審核）'
    return records


def display_dataset(records:list[dict]) -> pd.DataFrame:
    return pd.DataFrame(records,columns=COLUMNS)
