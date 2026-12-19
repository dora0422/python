"""User-triggered Google Places New calls; never persist Google content."""
from __future__ import annotations
import requests

URL='https://places.googleapis.com/v1/places:searchText'

def _post(query:str,key:str,mask:str,size:int=10,*,page_token:str|None=None):
    # Each page is an independent potentially billable request.
    body={'textQuery':query,'languageCode':'zh-TW','regionCode':'TW',
          'pageSize':min(max(int(size),1),20),
          'locationBias':{'rectangle':{'low':{'latitude':24.97,'longitude':121.45},
                                       'high':{'latitude':25.22,'longitude':121.68}}}}
    if page_token:body['pageToken']=page_token
    r=requests.post(URL,headers={'X-Goog-Api-Key':key,'X-Goog-FieldMask':mask},
        json=body,timeout=20)
    if not r.ok:
        try:detail=str(r.json().get('error',{}).get('message',''))[:180]
        except ValueError:detail=''
        raise RuntimeError(f'HTTP {r.status_code} {detail}'.strip())
    return r.json()


def search_google_cafes(query:str,key:str,area:str='不限',page_token:str|None=None,rich:bool=False):
    """Text Search (New) with pagination; only transient responses; 20 items/page.

    No API call happens just by typing; caller controls explicit form submission.
    """
    text=query.strip()
    if not text:raise ValueError('請先輸入店名或關鍵字')
    location='台北市' + (area if area and area!='不限' else '')
    # Do not force the generic word '咖啡廳' onto an exact chain name, which can reduce recall.
    if not any(tok in text for tok in ('台北','臺北','Taipei','taipei')):
        text+=' '+location
    elif area and area!='不限' and area not in text:
        text+=' '+area
    fields='nextPageToken,places.id,places.displayName,places.formattedAddress,places.googleMapsUri,places.location'
    fields+=',places.attributions'
    if rich:fields+=',places.rating,places.userRatingCount,places.regularOpeningHours'
    return _post(text,key,fields,20,page_token=page_token)

def details_by_id(place_id:str,key:str):
    if not place_id or not place_id.replace('-','').replace('_','').isalnum():
        raise ValueError('店家識別碼格式不正確')
    fields='displayName,formattedAddress,rating,userRatingCount,regularOpeningHours,currentOpeningHours,googleMapsUri,attributions'
    r=requests.get(f'https://places.googleapis.com/v1/places/{place_id}',
        headers={'X-Goog-Api-Key':key,'X-Goog-FieldMask':fields},timeout=20)
    if not r.ok:
        try:detail=str(r.json().get('error',{}).get('message',''))[:180]
        except ValueError:detail=''
        raise RuntimeError(f'HTTP {r.status_code} {detail}'.strip())
    return r.json()

def details_by_text(name:str,address:str,key:str):
    fields='places.displayName,places.formattedAddress,places.rating,places.userRatingCount,places.regularOpeningHours,places.currentOpeningHours,places.googleMapsUri,places.attributions'
    result=_post(f'{name} {address}',key,fields,3)
    return result.get('places',[])
