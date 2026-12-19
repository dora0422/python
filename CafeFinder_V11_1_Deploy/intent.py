"""Local rule-based Traditional Chinese query interpretation. No external API."""
import re
import unicodedata

DISTRICTS=('中正區','大同區','中山區','松山區','大安區','萬華區','信義區','士林區','北投區','內湖區','南港區','文山區')
CLOSED=re.compile(r'^(?:[\s(（【\[])*(?:暫停營業|暫時停業|暫時關閉|永久停業|永久歇業|已歇業|已停業|已結束營業|歇業|停業|temporarily closed|permanently closed)(?=[\s)）】\]：:－-]|$)',re.I)

def marked_closed(row):
    return bool(CLOSED.search(str(row.get('name') or '')))

def interpret(query, filters):
    """Recognize explicit positive requirements; preserve other search terms."""
    f=dict(filters); q=unicodedata.normalize('NFKC',query).strip(); labels=[]
    patterns=[('socket',r'(?:有|需要|提供)\s*插座','有插座'),('wifi',r'(?:有|需要|提供)\s*(?:wifi|wi-fi|無線網路)','有 Wi-Fi'),('unlimited',r'(?:不限時|不限制用餐時間)','不限時'),('savory',r'(?:有|提供|需要)\s*鹹食','有鹹食'),('pet',r'(?:狗可入內|可帶狗|狗狗友善)','狗可入內')]
    for field,pattern,label in patterns:
        # Do not interpret clauses with negative or conditional context.
        matches=list(re.finditer(pattern,q,re.I))
        for m in reversed(matches):
            before=q[max(0,m.start()-5):m.start()]
            after=q[m.end():m.end()+5]
            if re.search(r'(?:不|無|沒|不要|不必|不用|不需要|不一定|沒有)\s*$',before) or re.match(r'\s*(?:也可|也行|皆可|不重要)',after):continue
            f[field]=True;labels.append(label);q=q[:m.start()]+' '+q[m.end():]
    patterns=[('budget',r'(?:低消\s*(?:不超過|最多|小於等於|≤)\s*(\d{1,4})\s*元?|低消\s*(\d{1,4})\s*元?\s*(?:以下|以內))',2000,'低消上限 NT$'),('duration',r'(?:至少\s*(\d{1,3})\s*分鐘)',720,'至少停留 '),('rating',r'(?:Google\s*)?評分\s*(\d(?:\.\d)?)\s*(?:以上|起)',5,'Google 評分至少 ')]
    for field,pattern,maximum,label in patterns:
        m=re.search(pattern,q,re.I)
        if m:
            value=float(next(g for g in m.groups() if g is not None));value=int(value) if field!='rating' else value
            if 0<value<=maximum:
                f[field]=value;labels.append(label+str(value)+(' 分鐘' if field=='duration' else ''));q=q[:m.start()]+' '+q[m.end():]
    district=next((d for d in DISTRICTS if d in q),None)
    if district and f.get('area','不限') in ('不限',district):
        f['area']=district;labels.append(district);q=q.replace(district,' ')
    if labels:
        q=re.sub(r'台北市|臺北市|適合讀書|適合工作|找一間|找個|我想找|咖啡廳|咖啡店|的\s*$', ' ',q)
        q=re.sub(r'[、，,。；;\s]+',' ',q).strip()
        f['query']=re.sub(r'(?:^|\s)的$', '', q).strip()
    else:f['query']=query.strip()
    f['rich']=bool(f.get('rich') or f.get('rating') or f.get('hours'))
    return f,labels
