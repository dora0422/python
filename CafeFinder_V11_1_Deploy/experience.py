"""Local-only favorites validation and straight-line distances; no API calls."""
from math import radians, sin, cos, asin, sqrt, isfinite


def coordinates(lat, lon):
    try:
        a,b=float(lat),float(lon)
        if isfinite(a) and isfinite(b) and -90<=a<=90 and -180<=b<=180:return a,b
    except (TypeError,ValueError,OverflowError):pass
    return None


def distance_km(origin, lat, lon):
    target=coordinates(lat,lon)
    if not origin or not target:return None
    a,b=map(radians,origin);c,d=map(radians,target)
    h=sin((c-a)/2)**2+cos(a)*cos(c)*sin((d-b)/2)**2
    return 6371.0088*2*asin(sqrt(min(1,max(0,h))))


def distance_items(items, origin, radius=0, sort=False, google=False):
    if not origin:return items
    out=[]
    for item in items:
        r=item['place'] if google else item['row']
        d=distance_km(origin,r.get('lat' if google else 'latitude'),r.get('lon' if google else 'longitude'))
        if radius and (d is None or d>radius):continue
        out.append({**item,'distance_km':d})
    if sort:out.sort(key=lambda i:(i['distance_km'] is None,i['distance_km'] if i['distance_km'] is not None else 0))
    return out


def clean_ids(value):
    if not isinstance(value,(list,set,tuple)):return set()
    return {x for x in list(value)[:1000] if isinstance(x,str) and 0<len(x)<=200 and all(ord(c)>=32 for c in x)}
