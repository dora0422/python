"""CafeFinder V11: a search-first, multi-source Taipei cafe explorer."""
from __future__ import annotations
import hmac
import html
import json
import os
import sqlite3
from datetime import datetime, time
from pathlib import Path
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import pandas as pd
import requests
import streamlit as st

from data_sources import (FIELDS,apply_approved,coords_ok,get_nomad,get_osm,known,
                          local_to_rows,merge_rows,safe_float)
from feedback import add_report,approved,pending,review
from google_places import details_by_id,details_by_text,search_google_cafes
from search_logic import parse_google_results,search_rows,combined_google_items
from source_cache import PublicCache
from intent import interpret, marked_closed
from experience import coordinates, distance_items, clean_ids
from streamlit.components.v1 import declare_component

BASE=Path(__file__).resolve().parent
REPORT_DB=BASE/'reviews.sqlite3'
QUOTA_DB=BASE/'quota.sqlite3'
DISTRICTS=['中正區','大同區','中山區','松山區','大安區','萬華區','信義區','士林區','北投區','內湖區','南港區','文山區']
st.set_page_config(page_title='CafeFinder｜台北咖啡廳探索',page_icon='☕',layout='wide',initial_sidebar_state='collapsed')
st.markdown('''<style>
:root{--cf-ink:#30251F;--cf-muted:#75695D;--cf-paper:#F8F5EF;--cf-white:#FFFDF9;--cf-line:#E7DED1;--cf-accent:#805035;--cf-green:#536B55}
[data-testid="stAppViewContainer"], [data-testid="stApp"]{background:var(--cf-paper)}
[data-testid="stHeader"]{background:rgba(248,245,239,.96)}
.block-container{max-width:1280px;padding:1.5rem 2.1rem 3.5rem}
[data-testid="stSidebar"]{background:#EFE9DF;border-right:1px solid var(--cf-line)}
h1,h2,h3{color:var(--cf-ink);letter-spacing:-.025em}
[data-testid="stCaptionContainer"]{color:var(--cf-muted)}
.brandbar{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:12px;padding-bottom:10px;border-bottom:1px solid var(--cf-line)}
.brandmark{display:flex;align-items:center;gap:11px;font-size:1.35rem;font-weight:800;letter-spacing:-.055em;color:var(--cf-ink)}
.brandicon{display:grid;place-items:center;width:36px;height:36px;border-radius:13px;background:#805035;color:#fffdf8;font-size:19px}
.brandnote{font-size:.74rem;font-weight:650;color:var(--cf-muted);letter-spacing:.12em;text-align:right}
.hero{position:relative;isolation:isolate;overflow:hidden;display:grid;grid-template-columns:minmax(0,1.5fr) minmax(130px,.75fr);align-items:center;gap:18px;background:#392C23;border:1px solid #4A392C;border-radius:25px;color:#F8F0E4;padding:20px 30px;min-height:155px;margin-bottom:8px}
.hero:before{content:"";position:absolute;z-index:-1;inset:0;background:radial-gradient(ellipse at 88% 48%,#76543E 0%,transparent 52%)}
.kicker{font-size:.69rem;letter-spacing:.22em;font-weight:750;color:#DDC5A5;margin-bottom:13px}
.hero h1{color:#FFF8ED;font-size:clamp(1.65rem,2.6vw,2.55rem);font-weight:900!important;line-height:1.24;margin:0 0 13px;letter-spacing:-.035em;font-family:"Noto Sans TC","Microsoft JhengHei","PingFang TC",sans-serif;font-synthesis:weight}.hero h1 strong{font-weight:900!important}
.hero p{color:#E5D6C6;margin:0;max-width:34rem;line-height:1.75;font-size:.95rem}
.hero-art{display:grid;place-items:center;min-width:0}.hero-art svg{width:100%;max-width:155px;height:auto}
[data-testid="stForm"]{background:var(--cf-white);border:1px solid var(--cf-line);border-radius:20px;padding:22px;box-shadow:0 6px 22px #4B302009}
[data-testid="stTextInput"] input,[data-testid="stNumberInput"] input,[data-testid="stTimeInput"] input{border-radius:12px}
[data-baseweb="input"],[data-baseweb="select"]>div{border-radius:12px!important}
[data-testid="stCheckbox"] label{gap:.55rem}
[data-testid="stMetric"]{background:var(--cf-white);border:1px solid var(--cf-line);border-radius:18px;padding:16px 20px;box-shadow:0 2px 10px #35251A06}
[data-testid="stMetricLabel"]{color:var(--cf-muted);font-size:.84rem}
[data-testid="stMetricValue"]{font-weight:730;letter-spacing:-.055em;color:var(--cf-ink)}
[data-testid="stVerticalBlockBorderWrapper"]{border-color:var(--cf-line)!important;border-radius:19px!important;background:var(--cf-white);box-shadow:0 3px 13px #38251A06}
[data-testid="stVerticalBlockBorderWrapper"] [data-testid="stVerticalBlockBorderWrapper"]{background:#F7F4ED;box-shadow:none}
[data-testid="stExpander"] details{border-color:var(--cf-line);border-radius:12px;background:transparent}
[data-testid="stButton"] button,[data-testid="stLinkButton"] a,[data-testid="stFormSubmitButton"] button,[data-testid="stDownloadButton"] button{border-radius:12px;min-height:42px;font-weight:600;transition:background .15s,border-color .15s}
[data-testid="stFormSubmitButton"] button[kind="primary"]{min-height:50px;letter-spacing:.03em}
[data-testid="stTabs"] [data-baseweb="tab-list"]{gap:17px;border-bottom:1px solid var(--cf-line)}
[data-testid="stTabs"] [data-baseweb="tab"]{padding:10px 5px;font-weight:650}
.tag{display:inline-flex;align-items:center;border:1px solid #E5DBCD;background:#F4EEE5;color:#685340;padding:5px 10px;border-radius:99px;margin:0 5px 6px 0;font-size:.77rem;font-weight:550}
.tag.known{background:#EDF2E9;border-color:#DCE6D7;color:#405B43}.tag.danger{background:#FAEDE8;border-color:#E9D3C8;color:#8C4C3C}
.cardtitle{font-size:1.27rem;font-weight:740;line-height:1.38;margin:4px 0 5px;color:var(--cf-ink);letter-spacing:-.015em;overflow-wrap:anywhere}
.cardaddress{font-size:.86rem;color:var(--cf-muted);margin-bottom:6px;min-height:1.4em;line-height:1.5;overflow-wrap:anywhere}
.cardeyebrow{font-size:.66rem;color:#8A6E55;font-weight:750;letter-spacing:.12em;display:flex;align-items:center;gap:7px}.cardeyebrow:before{content:"";display:inline-block;width:7px;height:7px;background:#A78461;border-radius:50%}
.ratingline{display:flex;gap:8px;align-items:center;flex-wrap:wrap;color:var(--cf-muted);font-size:.85rem;margin:3px 0 8px}.ratingnum{font-weight:760;color:#64472F;background:#F3E8D5;border-radius:9px;padding:5px 9px}
.section-caption{font-size:.91rem;color:var(--cf-muted);margin:0 0 10px}
.footerbrand{border-top:1px solid var(--cf-line);padding-top:20px;color:var(--cf-muted);font-size:.78rem;line-height:1.7;margin-top:28px}
@media(max-width:700px){.block-container{padding:1.5rem 1rem 2rem}.hero{grid-template-columns:1fr;min-height:0;padding:27px 24px;border-radius:19px}.hero-art{display:none}.brandnote{font-size:.59rem;letter-spacing:.07em}.brandbar{margin-bottom:13px}.hero h1{font-size:1.9rem}[data-testid="stForm"]{padding:14px}[data-testid="stMetric"]{padding:12px}}
.distance-pill{display:inline-block;font-size:.78rem;font-weight:700;color:#405B43;background:#EDF2E9;padding:5px 10px;border-radius:99px;margin:3px 0 8px}
@media(max-width:700px){.hero h1{font-size:clamp(1.6rem,6vw,2.1rem)}.hero{padding:20px 18px}.hero p{font-size:.85rem}.cardtitle{font-size:1.12rem}.cardaddress{font-size:.83rem}[data-testid="stHorizontalBlock"]{flex-wrap:wrap;gap:.6rem}[data-testid="stColumn"]{min-width:min(100%,140px)!important}[data-testid="stForm"] [data-testid="stColumn"]{min-width:min(100%,115px)!important}[data-testid="stButton"] button,[data-testid="stLinkButton"] a{min-height:44px}.block-container{padding-top:1rem}}
@media(max-width:420px){.brandnote{display:none}.hero h1{letter-spacing:-.02em}[data-testid="stMetric"]{padding:10px}[data-testid="stMetricValue"]{font-size:1.6rem}}
@media(prefers-reduced-motion:reduce){*{transition:none!important}}
</style>''',unsafe_allow_html=True)

def esc(v):return html.escape(str(v or ''),quote=True)

def secret(name):
    if os.environ.get(name):return os.environ[name].strip()
    try:return str(st.secrets.get(name,'')).strip()
    except Exception:return ''

@st.cache_resource
def public_caches():
    return (PublicCache(BASE/'public_cache'/'nomad.json',get_nomad,ttl=3600),
            PublicCache(BASE/'public_cache'/'osm.json',get_osm))

@st.cache_data(show_spinner=False,max_entries=6)
def merge_public(local,nomad,osm):
    return merge_rows(local,nomad,osm)


def source_status(label,snapshot):
    records,updated,busy,error=snapshot
    if updated:
        dt=datetime.fromtimestamp(updated,ZoneInfo('Asia/Taipei')).strftime('%m/%d %H:%M')
        return f'{label}：{len(records)} 筆｜更新 {dt}'+('（更新中）' if busy else '（更新失敗，沿用上次資料）' if error else '')
    return f'{label}：'+('首次讀取中，搜尋不需等待' if busy else f'暫無資料（{error or "尚未更新"}）')


def reserve_google():
    date=datetime.now(ZoneInfo('Asia/Taipei')).date().isoformat()
    with sqlite3.connect(QUOTA_DB,timeout=15) as db:
        db.execute('CREATE TABLE IF NOT EXISTS quota (day TEXT PRIMARY KEY, n INTEGER NOT NULL)')
        db.execute('BEGIN IMMEDIATE')
        db.execute('INSERT OR IGNORE INTO quota VALUES (?,0)',(date,))
        return db.execute('UPDATE quota SET n=n+1 WHERE day=? AND n<30',(date,)).rowcount==1


def request_google(func,*args):
    try:
        if not reserve_google():
            st.warning('此伺服器已達今日30次的示範查詢上限；仍可使用免費資料庫。')
            return None
        with st.spinner('正在查詢 Google Places…'):
            return func(*args)
    except (requests.RequestException,RuntimeError,ValueError) as e:
        st.error(f'Google 查詢失敗：{str(e)[:230]}')
        return None
    except sqlite3.Error:
        st.error('無法存取配額資料庫，目前暫停 Google 查詢以避免超額。')
        return None


def map_link(row):
    name=str(row.get('name') or '')
    address=str(row.get('address') or '')
    if address.startswith('地址未提供'):address='台北市'
    return 'https://www.google.com/maps/search/?'+urlencode({'api':1,'query':name+' '+address})


def tag(text,style=''):
    return f'<span class="tag {style}">{esc(text)}</span>'


def amenities(row):
    result=[]
    for key,label,positives in [
       ('wifi','Wi-Fi',{'有'}),('socket','插座',{'多','部分'}),
       ('limit','不限時',{'不限時'}),('pet','寵物友善',{'有','狗可'}),
       ('savory','有鹹食',{'有'})]:
        v=row.get(key,'')
        if not known(v):continue
        if v in positives:result.append(tag(label,'known'))
        elif key=='socket' and v=='少':result.append(tag('插座較少'))
        elif key=='limit':result.append(tag('限時／依店規定'))
    if known(row.get('min_spend')):result.append(tag('低消 NT$'+str(row['min_spend'])))
    elif known(row.get('min_rule')):result.append(tag('低消 '+str(row['min_rule'])))
    return ''.join(result) if result else tag('設施資訊待補充')


def show_details(place):
    st.markdown('**'+esc((place.get('displayName') or {}).get('text','Google 店家資訊'))+'**',unsafe_allow_html=True)
    st.caption(place.get('formattedAddress',''))
    if 'rating' in place:
        st.write(f"Google 評分：**{place['rating']} / 5**　·　{place.get('userRatingCount','?')} 則評論")
    else:st.write('Google 評分：目前未提供')
    state=(place.get('currentOpeningHours') or {}).get('openNow')
    if state is not None:st.write('現在營業：'+('是' if state else '否'))
    lines=(place.get('regularOpeningHours') or {}).get('weekdayDescriptions') or []
    if lines:
        with st.expander('查看每週營業時間'):
            for line in lines:st.write(line)
    uri=place.get('googleMapsUri')
    if uri:st.link_button('在 Google Maps 查看',uri)
    google_attribution(place.get('attributions') or [])
    st.caption('即時查詢，不會寫入本地資料庫。請核對是否為同一家店。')


def feedback_ui(row,context):
    with st.popover('補充資訊'):
        st.caption('提供店家資訊給管理員審核，僅限本示範伺服器保存。')
        rid=esc(row['id'])+'_'+context
        with st.form('rep_'+rid,clear_on_submit=True):
            wifi=st.selectbox('Wi-Fi',['不回報','有','無'],key='rw_'+rid)
            socket=st.selectbox('插座',['不回報','多','部分','少'],key='rs_'+rid)
            limit=st.selectbox('限時',['不回報','不限時','限時','視情況'],key='rl_'+rid)
            pet=st.selectbox('寵物',['不回報','狗可','狗不可'],key='rp_'+rid)
            savory=st.selectbox('鹹食',['不回報','有','無'],key='rf_'+rid)
            minutes=st.number_input('限時分鐘（0 不回報）',0,720,0,30,key='rm_'+rid)
            spend=st.number_input('最低消費金額（0 不回報）',0,2000,0,50,key='rb_'+rid)
            rule=st.text_input('其他低消規則',key='rr_'+rid)
            evidence=st.text_input('官方證據網址（選填）',key='re_'+rid)
            note=st.text_area('補充說明',max_chars=500,key='rn_'+rid)
            send=st.form_submit_button('送出，交由管理員審核')
        if send:
            fields={'wifi':wifi,'socket':socket,'limit':limit,'pet':pet,'savory':savory}
            if minutes:fields['minutes']=str(minutes)
            if spend:fields['min_spend']=str(spend)
            if rule.strip():fields['min_rule']=rule.strip()
            if st.session_state.get('reports_count',0)>=5:
                st.warning('每次使用期間最多回報5筆。')
            else:
                try:
                    add_report(REPORT_DB,str(row['id']),str(row['name']),fields,evidence.strip(),note)
                    st.session_state['reports_count']=st.session_state.get('reports_count',0)+1
                    st.success('已送交審核。')
                except (sqlite3.Error,ValueError) as e:st.error(str(e))


def show_distance(item):
    d=item.get('distance_km')
    if d is not None:
        label=f'{d*1000:.0f} 公尺' if d<1 else f'{d:.1f} 公里'
        st.markdown('<span class="distance-pill">距離 '+esc(label)+'（直線）</span>',unsafe_allow_html=True)


def local_card(item,context,google_key):
    row=item['row'];rid=str(row['id']);name=str(row['name']);unique=rid+'_'+context
    with st.container(border=True):
        st.markdown('<div class="cardeyebrow">公開資料 · CAFE GUIDE</div><div class="cardtitle">'+esc(name)+'</div>',unsafe_allow_html=True)
        st.markdown('<div class="cardaddress">'+esc(row.get('address') or '地址待確認')+'</div>',unsafe_allow_html=True)
        show_distance(item)
        state='部分篩選條件待確認' if item['unverified'] else '已符合目前篩選條件'
        st.caption(state+'　·　'+str(row.get('source_labels') or '公開資料'))
        st.markdown(amenities(row),unsafe_allow_html=True)
        c1,c2=st.columns(2)
        with c1:st.link_button('地圖／導航',map_link(row),use_container_width=True)
        with c2:
            if st.button('收藏' if rid not in st.session_state.saved_ids else '取消收藏',key='fav_'+unique,use_container_width=True):
                if rid in st.session_state.saved_ids:st.session_state.saved_ids.remove(rid)
                else:st.session_state.saved_ids.add(rid)
                st.rerun()
        st.link_button('查看店家照片（Google Maps）',map_link(row),use_container_width=True)
        with st.expander('詳細資料與來源'):
            for fld,title in [('hours','營業時間'),('limit','用餐限制'),('minutes','限時分鐘'),
                              ('wifi','Wi-Fi'),('socket','插座'),('pet','寵物'),('savory','鹹食'),
                              ('min_spend','低消金額'),('min_rule','低消規則')]:
                if known(row.get(fld)):
                    st.write(f'**{title}**：{row[fld]}')
                    st.caption('來源：'+str((row.get('field_sources') or {}).get(fld,'待核對')))
            missing=[label for fld,label in [('min_spend','低消'),('pet','寵物'),('savory','鹹食'),('hours','營業時間')] if not known(row.get(fld))]
            if missing:st.caption('尚待確認：'+'、'.join(missing))
            for field,title in [('official_url','官網'),('source_nomad','Cafe Nomad'),('source_osm','OSM'),('instagram_url','Instagram'),('facebook_url','Facebook')]:
                uri=str(row.get(field) or '')
                if uri.startswith(('http://','https://')):st.markdown(f'[{title}]({uri})')
        cols=st.columns([1,1])
        with cols[0]:feedback_ui(row,context)
        with cols[1]:
            if st.button('查 Google 評分',key='lookup_'+unique,disabled=not bool(google_key)):
                details=request_google(details_by_text,name,str(row.get('address') or ''),google_key)
                st.session_state.google_detail=('local:'+rid,details or [])
        if st.session_state.get('google_detail',(None,None))[0]=='local:'+rid:
            entries=st.session_state.google_detail[1]
            if entries:
                for place in entries[:2]:show_details(place)
            else:st.info('尚未取得 Google 資料。')


def google_attribution(attributions):
    st.markdown('<small translate="no" style="color:#493326;font-weight:600;white-space:nowrap">Google Maps</small>',unsafe_allow_html=True)
    for attr in attributions:
        provider=attr.get('provider'); uri=attr.get('providerUri')
        if provider:
            if uri and uri.startswith('https://'):st.link_button(provider,uri)
            else:st.caption(provider)


def google_card(item,key,google_key):
    place=item['place']; local=item['local']; ident=str(place['id'])
    with st.container(border=True):
        st.markdown('<div class="cardeyebrow">即時搜尋 · GOOGLE MAPS</div><div class="cardtitle">'+esc(place['name'])+'</div>',unsafe_allow_html=True)
        st.markdown('<div class="cardaddress">'+esc(place['address'])+'</div>',unsafe_allow_html=True)
        google_attribution(place.get('attributions',[]))
        show_distance(item)
        if place.get('rating') is not None:
            st.markdown(f'<div class="ratingline"><span class="ratingnum">&#9733; {esc(place["rating"])}</span><span>{esc(place.get("count") or 0)} 則 Google 評論</span></div>',unsafe_allow_html=True)
        if (place.get('opening') or {}).get('weekdayDescriptions'):
            with st.expander('Google 每週營業時間'):
                for line in place['opening']['weekdayDescriptions']:st.write(line)
        st.caption('部分條件待確認' if item['unverified'] else '符合目前已啟用條件')
        if local:
            with st.container(border=True):
                st.caption('其他來源補充｜'+str(local.get('source_labels','')))
                st.markdown(amenities(local),unsafe_allow_html=True)
                with st.expander('補充資訊與來源'):
                    for fld,title in [('hours','營業時間'),('limit','用餐限制'),('minutes','限時分鐘'),('socket','插座'),('wifi','Wi-Fi'),('pet','寵物'),('savory','鹹食'),('min_spend','低消'),('min_rule','低消規則')]:
                        if known(local.get(fld)):
                            st.write(f'{title}：{local[fld]}')
                            st.caption(str((local.get('field_sources') or {}).get(fld,'待核對')))
                feedback_ui(local,'google'+key)
        else:st.caption('尚未與公開資料確認為同一家店；插座、低消等資訊未知。')
        c1,c2=st.columns(2)
        with c1:st.link_button('地圖／導航',place.get('maps') or map_link(place),use_container_width=True)
        with c2:
            if st.button('查評分與營業時間',key='gd_'+key,disabled=not bool(google_key),use_container_width=True):
                detail=request_google(details_by_id,ident,google_key)
                st.session_state.google_detail=(ident,[detail] if detail else [])
        st.link_button('查看店家照片（Google Maps）',place.get('maps') or map_link(place),use_container_width=True)
        if st.session_state.get('google_detail',(None,None))[0]==ident:
            for detail in st.session_state.google_detail[1]:show_details(detail)


def show_map(items):
    import pydeck as pdk
    pins=[]
    for x in items[:500]:
        r=x['row']
        if coords_ok(r.get('latitude'),r.get('longitude')):
            pins.append({'name':str(r['name']),'address':str(r.get('address') or ''),
                         'lat':float(r['latitude']),'lon':float(r['longitude'])})
    if not pins:
        st.info('目前結果沒有可用座標；請直接使用店家卡片的 Google Maps 連結。')
        return
    df=pd.DataFrame(pins)
    midlat=float(df.lat.median());midlon=float(df.lon.median())
    zoom=12 if len(pins)<30 else 11
    layer=pdk.Layer('ScatterplotLayer',df,get_position='[lon, lat]',get_fill_color=[129,85,56,190],
                    get_line_color=[255,250,242],get_line_width=1.5,get_radius=65,
                    radius_min_pixels=5,radius_max_pixels=13,pickable=True,auto_highlight=True)
    deck=pdk.Deck(map_style='https://basemaps.cartocdn.com/gl/positron-gl-style/style.json',
        initial_view_state=pdk.ViewState(latitude=midlat,longitude=midlon,zoom=zoom),layers=[layer],
        tooltip={'html':'<b>{name}</b><br/>{address}','style':{'backgroundColor':'#493326','color':'white'}})
    st.pydeck_chart(deck,height=460,use_container_width=True)
    st.caption(f'顯示 {len(pins)} 個有座標的結果；地圖資料 © OpenStreetMap contributors（ODbL）。')

if 'saved_ids' not in st.session_state:st.session_state.saved_ids=set()
browser_tools=declare_component('cafefinder_browser_tools',path=str(BASE/'browser_tools'))
# Only public-source identifiers are saved in this browser, never Google content.
fav_data=browser_tools(mode='favorites',ready=st.session_state.get('fav_loaded',False),
                       ids=sorted(st.session_state.saved_ids),key='cf_fav_storage',default=None)
if isinstance(fav_data,dict) and not st.session_state.get('fav_loaded'):
    st.session_state.saved_ids.update(clean_ids(fav_data.get('ids')))
    st.session_state.fav_loaded=True
    st.session_state.fav_storage_ok=bool(fav_data.get('available'))
    st.rerun()
if isinstance(fav_data,dict) and fav_data.get('available') is False:
    st.session_state.fav_storage_ok=False
if 'google_places' not in st.session_state:st.session_state.google_places=[]
if 'google_next_page' not in st.session_state:st.session_state.google_next_page=''
if 'google_searched_key' not in st.session_state:st.session_state.google_searched_key=''
if 'google_search_status' not in st.session_state:st.session_state.google_search_status=''
if 'google_for_query' not in st.session_state:st.session_state.google_for_query=''
if 'submitted_filters' not in st.session_state:st.session_state.submitted_filters={
  'query':'','area':'不限','wifi':False,'socket':False,'unlimited':False,'savory':False,'pet':False,
  'hours':False,'day':'一','at':time(14),'budget':0,'duration':0,'rating':0.,'rich':False}

nomad_cache,osm_cache=public_caches()
with st.sidebar:
    st.subheader('CafeFinder')
    st.caption('台北咖啡廳搜尋｜網站訪客不需申請金鑰')
    st.divider()
    if st.button('更新公開資料／重新整理結果',use_container_width=True):
        nomad_cache.snapshot(force=True);osm_cache.snapshot(force=True);st.rerun()
    st.caption('資料來源：Cafe Nomad、OpenStreetMap、自建 CSV、審核後回報。Google 僅在送出搜尋、載入更多或手動查詢時呼叫。')
    st.caption('未知 ≠ 沒有；任何消費及營業規則都請向店家確認。')
    st.divider()
    admin=secret('ADMIN_REVIEW_PASSWORD')
    with st.expander('管理員審核'):
        if not admin:st.caption('未設定 ADMIN_REVIEW_PASSWORD，審核功能停用。')
        else:
            password=st.text_input('密碼',type='password')
            if password and hmac.compare_digest(password,admin):
                for entry in pending(REPORT_DB):
                    st.write('**'+esc(entry['cafe_name'])+'**')
                    st.json(entry['fields'])
                    if entry['evidence_url']:st.write(entry['evidence_url'])
                    a,b=st.columns(2)
                    if a.button('核准',key='ok_'+str(entry['id'])):review(REPORT_DB,entry['id'],True);st.rerun()
                    if b.button('退回',key='no_'+str(entry['id'])):review(REPORT_DB,entry['id'],False);st.rerun()
            elif password:st.error('密碼不正確')

st.markdown('''<div class="brandbar"><div class="brandmark"><span class="brandicon" aria-hidden="true">&#9749;</span>CafeFinder<span style="color:#A18263">.</span></div><div class="brandnote">TAIPEI / COFFEE GUIDE</div></div>
<div class="hero"><div><div class="kicker">THE CITY, ONE CUP AT A TIME</div><h1><strong>在台北，<br>找到你的理想咖啡角落。</strong></h1><p>從適合讀書的不限時咖啡廳，到週末想去的小店。<br>依照你的需求，探索下一個值得停留的地方。</p></div><div class="hero-art" aria-hidden="true"><svg viewBox="0 0 240 190" xmlns="http://www.w3.org/2000/svg"><g fill="none" stroke="#CDB18D" stroke-width="1.5"><circle cx="120" cy="95" r="84" opacity=".22"/><circle cx="120" cy="95" r="73" opacity=".33"/><path d="M30 153H210M47 160H193" opacity=".48"/><ellipse cx="120" cy="139" rx="68" ry="12" fill="#A77C51" fill-opacity=".14"/><path d="M69 80h100v17c0 27-21 45-50 45S69 124 69 97z" fill="#F0DFC5" stroke="#F0DFC5"/><ellipse cx="119" cy="80" rx="50" ry="15" fill="#A1724D" stroke="#F0DFC5"/><path d="M169 87h8c22 0 22 31-1 35l-13 1" stroke="#F0DFC5" stroke-width="8"/><ellipse cx="119" cy="80" rx="39" ry="10" fill="#69442F" stroke="none"/><path d="M119 75c-17-11-23 4 0 13 23-9 17-24 0-13z" fill="#F3DDC0" stroke="none"/><path d="M97 53c-13-14 14-15 0-29M121 50c-13-14 14-15 0-29M143 54c-13-14 14-15 0-29" stroke-linecap="round" opacity=".85"/><path d="M40 48v12M34 54h12M195 36v12M189 42h12M204 109v10M199 114h10" opacity=".8"/></g></svg></div></div>''',unsafe_allow_html=True)

with st.form('search',border=True):
    c1,c2=st.columns([3,1])
    query=c1.text_input('搜尋店名、地址或需求',placeholder='例如：星巴克、大安區有插座不限時低消200元以下的咖啡廳',value=st.session_state.submitted_filters['query'])
    area=c2.selectbox('行政區',['不限']+DISTRICTS,index=(['不限']+DISTRICTS).index(st.session_state.submitted_filters['area']))
    st.caption('智慧搜尋支援行政區、插座、Wi-Fi、不限時、低消上限、最低評分等明確條件。')
    st.markdown('**依照你的需求篩選**')
    boxes=st.columns(5)
    choices={}
    for i,(fld,label) in enumerate([('socket','有插座'),('wifi','有 Wi-Fi'),('unlimited','不限時'),('savory','有鹹食'),('pet','狗可入內')]):
        choices[fld]=boxes[i].checkbox(label,value=st.session_state.submitted_filters[fld])
    with st.expander('進階搜尋條件（低消、時間、未知資料）'):
        a,b,c=st.columns(3)
        budget=a.number_input('最高低消 NT$（0 不限制）',0,2000,int(st.session_state.submitted_filters['budget']),50)
        duration=b.number_input('至少停留分鐘（0 不限制）',0,720,int(st.session_state.submitted_filters['duration']),30)
        hours=c.checkbox('指定營業時間',value=st.session_state.submitted_filters['hours'])
        day=st.selectbox('星期',list('一二三四五六日'),index=list('一二三四五六日').index(st.session_state.submitted_filters['day']))
        at=st.time_input('預計抵達時間',value=st.session_state.submitted_filters['at'])
        rating=st.slider('最低 Google 評分（0 不限制）',0.0,5.0,float(st.session_state.submitted_filters.get('rating',0)),0.1)
    rich=st.checkbox('搜尋結果直接顯示 Google 評分與每週營業時間（Enterprise 欄位，可能計費）',value=st.session_state.submitted_filters.get('rich',False))
    st.caption('若管理員已設定 Google 金鑰，按搜尋會同時查詢 Google（每次可能計費）；未設定則仍可搜尋免費資料。')
    go=st.form_submit_button('探索咖啡廳  →',type='primary',use_container_width=True)
def effective_query(f):
    return f['query'] or '咖啡廳'


def search_key(f):
    return effective_query(f).casefold()+'|'+f['area']+'|'+str(bool(f.get('rich')))


def run_google(f,token=None):
    key=secret('GOOGLE_MAPS_API_KEY')
    if not key:return None
    return request_google(search_google_cafes,effective_query(f),key,f['area'],token,bool(f.get('rich')))


def store_google(data,f,append=False):
    if data is None:
        if not append:st.session_state.google_search_status='查詢失敗'
        return
    more=parse_google_results(data,f['area'])
    places=st.session_state.google_places if append else []
    seen={p['id'] for p in places}
    for p in more:
        if p['id'] not in seen:places.append(p);seen.add(p['id'])
    st.session_state.google_places=places
    st.session_state.google_next_page=str(data.get('nextPageToken') or '')
    st.session_state.google_search_status='已查詢'

if go:
    st.session_state.submitted_filters={'query':query.strip(),'area':area,**choices,
        'budget':budget,'duration':duration,'hours':hours,'day':day,'at':at,'rating':rating,
        'rich':bool(rich or rating or hours)}
    f, labels=interpret(query,st.session_state.submitted_filters)
    st.session_state.submitted_filters=f
    st.session_state.intent_labels=labels
    new_search_key=search_key(f)
    if new_search_key != st.session_state.google_searched_key:
        st.session_state.google_places=[]
        st.session_state.google_next_page=''
        st.session_state.google_search_status=''
        st.session_state.google_searched_key=new_search_key
    st.session_state.pop('google_detail',None)
    st.session_state.pop('results_page',None)
    st.session_state.pop('map_page',None)
    if secret('GOOGLE_MAPS_API_KEY') and st.session_state.google_search_status!='已查詢':
        store_google(run_google(f),f)

filters=st.session_state.submitted_filters
with st.expander('附近探索｜依距離排序',expanded=False):
    st.caption('定位需你授權；僅用於本次直線距離計算，不寫入資料庫，也不傳給 Google 查詢。')
    location_event=browser_tools(mode='location',key='cf_location',default=None)
    if isinstance(location_event,dict) and location_event!=st.session_state.get('last_location_event'):
        st.session_state.last_location_event=location_event
        if location_event.get('kind')=='position':
            st.session_state.cf_origin=coordinates(location_event.get('lat'),location_event.get('lon'))
        elif location_event.get('kind')=='clear':st.session_state.cf_origin=None
        elif location_event.get('kind')=='error':st.info('瀏覽器定位未成功，可改用下方手動座標。')
    with st.form('manual_location'):
        a,b=st.columns(2)
        lat=a.text_input('緯度（選填）',placeholder='25.0330')
        lon=b.text_input('經度（選填）',placeholder='121.5654')
        if st.form_submit_button('使用手動座標'):
            coord=coordinates(lat,lon)
            if coord:st.session_state.cf_origin=coord
            else:st.warning('請輸入有效的緯度及經度。')
    origin=st.session_state.get('cf_origin')
    if origin:
        st.success('位置已設定；只在目前工作階段使用。')
        if st.button('清除目前位置',key='clear_origin'):
            st.session_state.cf_origin=None;st.rerun()
    radius=st.selectbox('距離範圍',[0,0.5,1,2,3,5,10],format_func=lambda n:'不限距離' if not n else f'{n:g} 公里內',disabled=not bool(origin))
    near_sort=st.checkbox('優先顯示距離最近的店家',value=True,disabled=not bool(origin))
    st.caption('僅篩選目前已取得的結果，不等於完整附近店家清單；不是步行或車程距離。沒有座標的店家不會進入指定距離範圍。')
if st.session_state.get('intent_labels'):
    st.markdown('**已辨識條件**　'+''.join(tag(x,'known') for x in st.session_state.intent_labels),unsafe_allow_html=True)
    if filters['query']:st.caption('保留搜尋關鍵字：'+filters['query'])
local=local_to_rows(BASE/'cafes.csv')
ns=nomad_cache.snapshot();osnap=osm_cache.snapshot()
nomad,osm=ns[0],osnap[0]
rows=merge_public(local,nomad,osm)
try:rows=apply_approved(rows,approved(REPORT_DB))
except sqlite3.Error:st.warning('回報資料目前無法讀取。')
with st.expander('公開來源狀態',expanded=not bool(nomad)):
    st.caption(source_status('Cafe Nomad',ns))
    st.caption(source_status('OpenStreetMap',osnap))
    st.caption('公開資料在背景更新，失敗時保留上次成功資料；不阻擋 Google 搜尋。')
    if st.button('重新整理資料狀態'):st.rerun()

key=secret('GOOGLE_MAPS_API_KEY')
google_query_key=search_key(filters)
google_current=st.session_state.google_searched_key==google_query_key
found=st.session_state.google_places if google_current else []
sort_col,unknown_col,closed_col=st.columns([1,1,1])
sort=sort_col.selectbox('排序',['推薦','Google 評分由高到低','資訊最完整','店名'])
unknown_allowed=unknown_col.checkbox('包含條件資訊未知的店家',value=True,
    help='關閉後只顯示所有啟用條件皆可確認的店家。')
hide_closed=closed_col.checkbox('隱藏已標示停業店家',value=True,help='只依公開資料的店名停業標記判斷，非即時營業驗證。')
active_rows=[r for r in rows if not (hide_closed and marked_closed(r))]
# Use public closure markings only when the Google result has a high-confidence match.
google_hits,matched_ids=combined_google_items(found,rows,filters,unknown_allowed,sort)
if hide_closed:google_hits=[i for i in google_hits if not (i['local'] and marked_closed(i['local']))]
local_hits=search_rows(active_rows,filters,unknown_allowed,sort)
google_hits=distance_items(google_hits,origin,radius,near_sort,google=True)
local_hits=distance_items(local_hits,origin,radius,near_sort)
results=[i for i in local_hits if str(i['row']['id']) not in matched_ids]
col1,col2,col3=st.columns(3)
col1.metric('本次搜尋結果',f'{len(google_hits)+len(results):,}')
col2.metric('Google Maps 即時結果',f'{len(google_hits):,}' if google_current else '尚未搜尋')
col3.metric('其他公開資料結果',f'{len(results):,}')
st.caption('兩組搜尋結果依高可信店名＋地址比對，已配對店家不重複列出；仍可能有異名或不同地址寫法的重複。不是全台北所有門市。')
if filters['query'] or google_current:
    st.subheader('Google Maps 搜尋結果')
    if not key:st.warning('管理員尚未設定 Google Places API Key；仍可使用免費來源。')
    else:
        st.caption(f'Google 原始回傳 {len(found)} 筆，篩選後 {len(google_hits)} 筆。評分及時間篩選會使用 Enterprise 欄位，可能計費。')
        if st.session_state.google_search_status=='查詢失敗':st.warning('Google 查詢失敗，可重試；其他來源仍可使用。')
        if st.button('重新查詢 Google',key='google_retry'):
            data=run_google(filters)
            if data is not None:
                st.session_state.google_searched_key=google_query_key
                store_google(data,filters);st.rerun()
        if found and not google_hits:st.info('Google 結果不符合目前條件，或必要資訊未知。可放寬條件。')
        for i in range(0,len(google_hits),2):
            cols=st.columns(2)
            for j,item in enumerate(google_hits[i:i+2]):
                with cols[j]:google_card(item,'g'+str(i+j),key)
        token=st.session_state.google_next_page if google_current else ''
        if token and st.button('載入更多 Google 店家（再用 1 次 API）',key='google_more',use_container_width=True):
            data=run_google(filters,token)
            if data is not None:store_google(data,filters,append=True);st.rerun()
        st.caption('單一 Text Search 最多約 60 筆；可依行政區分開查詢。')
    st.link_button('到 Google Maps 查看更多店家','https://www.google.com/maps/search/?'+urlencode({'api':1,'query':effective_query(filters)+' 台北市'+(filters['area'] if filters['area']!='不限' else '')}))

st.subheader('探索更多咖啡廳')
if filters['query'] and not results:
    st.info('目前公開／自建資料庫沒有符合結果；請參考上方 Google 搜尋，或放寬條件。')
elif not results:
    st.info('沒有符合目前條件的店家，請取消部分條件，或勾選包含未知資料。')
else:
    exact=sum(item['unverified']==0 for item in results)
    st.caption(f'{len(results)} 間符合或可能符合｜{exact} 間所有啟用條件均已確認，{len(results)-exact} 間仍有條件待確認。')
    tabs=st.tabs(['店家列表','列表＋地圖'])
    with tabs[0]:
        page_size=8
        pages=(len(results)+page_size-1)//page_size
        if st.session_state.get('results_page',1)>pages:st.session_state.results_page=1
        current=st.number_input(f'頁數（共 {pages} 頁）',min_value=1,max_value=pages,value=1,step=1,key='results_page')
        visible=results[(current-1)*page_size:current*page_size]
        for i in range(0,len(visible),2):
            columns=st.columns(2)
            for j,item in enumerate(visible[i:i+2]):
                with columns[j]:local_card(item,'list'+str(i+j),key)
        st.caption(f'第 {current} / {pages} 頁，全部 {len(results)} 間。')
    with tabs[1]:
        st.caption('左側顯示本頁公開資料店家，右側顯示同頁座標。Google 即時結果不繪製在此非 Google 地圖。')
        map_pages=(len(results)+5)//6
        if st.session_state.get('map_page',1)>map_pages:st.session_state.map_page=1
        mp=st.number_input(f'地圖列表頁數（共 {map_pages} 頁）',min_value=1,max_value=map_pages,value=1,step=1,key='map_page')
        map_items=results[(mp-1)*6:mp*6]
        left,right=st.columns([1,1.3])
        with left:
            for i,item in enumerate(map_items):local_card(item,'map'+str(i),key)
        with right:show_map(map_items)
    export_rows=[item['row'] for item in local_hits]
    csv=pd.DataFrame([{k:v for k,v in row.items() if k not in ('field_sources',)} for row in export_rows])
    st.download_button('下載公開資料搜尋結果 CSV（獨立篩選，不含 Google 資料）',csv.to_csv(index=False).encode('utf-8-sig'),
                       'cafefinder_search_results.csv','text/csv')

with st.expander('我的收藏 · '+str(len(st.session_state.saved_ids))+' 間',expanded=False):
    st.caption('公開資料店家收藏儲存在此瀏覽器；若瀏覽器封鎖儲存或換裝置，可下載／匯入收藏備份。')
    if st.session_state.get('fav_storage_ok') is False:st.info('瀏覽器儲存不可用，請下載備份。')
    st.download_button('下載收藏備份',json.dumps(sorted(st.session_state.saved_ids),ensure_ascii=False).encode('utf-8'),'cafefinder_favorites.json','application/json',key='fav_export')
    uploaded=st.file_uploader('匯入收藏備份',type=['json'],key='fav_import')
    if uploaded is not None and st.button('合併收藏',key='fav_merge'):
        try:
            if uploaded.size>250000:raise ValueError('檔案太大')
            data=json.loads(uploaded.getvalue())
            if not isinstance(data,list):raise ValueError('格式不正確')
            st.session_state.saved_ids.update(clean_ids(data));st.rerun()
        except (ValueError,UnicodeError):st.warning('無法讀取收藏備份。')
    favorites=[item for item in search_rows(rows,{'query':'','area':'不限'}) if str(item['row']['id']) in st.session_state.saved_ids]
    if not favorites:st.info('還沒有可顯示的收藏。可在公開資料店家卡片點收藏。')
    for i in range(0,min(len(favorites),40),2):
        columns=st.columns(2)
        for j,item in enumerate(favorites[i:i+2]):
            with columns[j]:local_card(item,'saved'+str(i+j),key)
    if len(favorites)>40:st.caption('畫面顯示前40間；備份包含全部收藏。')

with st.expander('資料透明度與使用限制'):
    st.write(f'Cafe Nomad {len(nomad)} 筆、OSM {len(osm)} 筆、CSV {len(local)} 筆，合併後 {len(rows)} 間。')
    rates=[]
    for field,label in [('wifi','Wi-Fi'),('socket','插座'),('limit','限時'),('hours','營業時間'),
                        ('pet','寵物友善'),('savory','鹹食'),('min_spend','低消')]:
        count=sum(known(row.get(field)) for row in rows)
        rates.append({'欄位':label,'已確認筆數':count,'完整度':f'{count/len(rows):.1%}' if rows else '0%'})
    st.dataframe(pd.DataFrame(rates),hide_index=True,use_container_width=True)
    st.caption('目前免費來源的欄位不全，無法證實的資料會標記為未知。OSM 資料 © OpenStreetMap contributors（ODbL）。')
    st.caption('Google 基本 Text Search 使用 Pro 欄位；搜尋評分、營業時間或查看單店資料使用 Enterprise 欄位，可能計費。30次/日僅是本地單一伺服器程式限制，不是 Google 官方帳單上限；請在 Google Cloud 另外設定額度。')
    st.markdown('[Google Maps 服務條款](https://www.google.com/intl/zh-TW/help/terms_maps/) · [Google 隱私權政策](https://policies.google.com/privacy?hl=zh-TW) · [OpenStreetMap 授權](https://www.openstreetmap.org/copyright)')
    st.caption('使用者回報儲存於本機 SQLite，部署至 Streamlit Community Cloud 後不保證持久保存。')
st.markdown('<div class="footerbrand"><strong>CafeFinder.</strong> &nbsp; 台北咖啡探索指南<br>多來源課堂專題 · 店家資訊請以店家公告為準 · 地圖 © OpenStreetMap contributors · V11</div>',unsafe_allow_html=True)
