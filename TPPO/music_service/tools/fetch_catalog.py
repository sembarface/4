import concurrent.futures
import json
import time
import threading
import urllib.request
import urllib.error
from pathlib import Path
from datetime import datetime, timezone

ROOT=Path(__file__).resolve().parents[1] / 'resources'
ROOT.mkdir(exist_ok=True)
GENRES_URL='https://itunes.apple.com/WebObjects/MZStoreServices.woa/ws/genres?id=34'
with urllib.request.urlopen(GENRES_URL,timeout=30) as response: taxonomy_bytes=response.read()
(ROOT/'apple_genres.json').write_bytes(taxonomy_bytes)
CACHE=ROOT/'catalog_cache'/datetime.now(timezone.utc).strftime('%Y-%m-%d');CACHE.mkdir(exist_ok=True,parents=True)
taxonomy=json.loads((ROOT/'apple_genres.json').read_text())['34']
genres=[]
def visit(node,parent=None):
 if node['id']!='34':genres.append({'source_id':int(node['id']),'name':node['name'],'parent_source_id':parent})
 for child in node.get('subgenres',{}).values():visit(child,int(node['id']))
visit(taxonomy)
lock=threading.Lock();last=[0.0]
def get(genre):
 gid=genre['source_id'];url=f'https://itunes.apple.com/us/rss/topsongs/limit=100/genre={gid}/json'
 file=CACHE/f'{gid}.json'
 if file.exists():return gid,json.loads(file.read_text())
 with lock:
  delay=.35-(time.monotonic()-last[0])
  if delay>0:time.sleep(delay)
  last[0]=time.monotonic()
 result={'source_url':url,'retrieved_at':datetime.now(timezone.utc).isoformat(),'entries':[]}
 for attempt in range(2):
  try:
   request=urllib.request.Request(url,headers={'User-Agent':'MusicCourseService/1.1 (catalog metadata import)'})
   with urllib.request.urlopen(request,timeout=18) as response:data=json.load(response)
   feed=data.get('feed',{});entries=feed.get('entry',[])
   if isinstance(entries,dict):entries=[entries]
   seen=set()
   for e in entries:
    title=e.get('im:name',{}).get('label','').strip();artist=e.get('im:artist',{}).get('label','').strip()
    source=e.get('id',{}).get('attributes',{}).get('im:id')
    if not(source and title and artist) or len(title)>200 or len(artist)>200:continue
    key=(title.casefold(),artist.casefold())
    if key in seen:continue
    seen.add(key)
    result['entries'].append({'source_id':int(source),'title':title,'artist':artist,'url':e.get('id',{}).get('label',''),'release_date':e.get('im:releaseDate',{}).get('label')})
   result['feed_updated_at']=feed.get('updated',{}).get('label');result['status']='ok';break
  except Exception as error:
   result['status']='unavailable';result['error']=str(error)
   if isinstance(error,urllib.error.HTTPError) and error.code in (400,404):break
   if attempt==0:time.sleep(1)
 file.write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8')
 return gid,result
results={};done=0
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
 for gid,result in pool.map(get,genres):
  results[gid]=result;done+=1
  if done%25==0:print(f'{done}/{len(genres)} genres; entries={sum(len(r["entries"]) for r in results.values())}',flush=True)
tracks=[]
for g in genres:
 r=results[g['source_id']];g.update({'genre_id':10000+g['source_id'],'source_url':r['source_url'],'status':r['status'],'track_count':len(r['entries']),'feed_updated_at':r.get('feed_updated_at')})
 for entry in r['entries']:
  tracks.append({'track_id':g['source_id']*100_000_000_000+entry['source_id'],'genre_id':g['genre_id'],**entry})
output={'provider':'Apple iTunes Store public genre charts','storefront':'US','retrieved_at':datetime.now(timezone.utc).isoformat(),'taxonomy_source':'https://itunes.apple.com/WebObjects/MZStoreServices.woa/ws/genres?id=34','genres':genres,'tracks':tracks}
from tools.format_catalog import format_catalog
output=format_catalog(output)
if len(output['tracks'])<1000: raise ValueError('Недостаточно данных; предыдущий каталог сохранён')
final=ROOT/'catalog.json'
pending=ROOT/'catalog.pending.json'
pending.write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf-8')
if final.exists():
 import shutil
 shutil.copy2(final,ROOT/'catalog.previous.json')
pending.replace(final)
print('DONE',len(genres),len(tracks),'unique source tracks',len({r['source_id'] for r in tracks}),'empty',sum(g['track_count']==0 for g in genres),flush=True)
