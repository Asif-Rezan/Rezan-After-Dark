"""Owner-requested removal of completed-run media from dedicated Drive folders."""
import argparse,datetime as dt,hashlib,json,os,re,time
from pathlib import Path
import requests
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
ROOT_MARKERS=['rezan_after_dark_root']
MEDIA={'.mp4','.webm','.mov','.mkv','.avi','.wav','.mp3','.flac','.ogg','.audio','.png','.jpg','.jpeg','.webp','.gif','.srt','.zip','.zst','.gz'}
PREFIXES=('runs/','relaxation/runs/','fitness/previews/','fitness/runs/','songs/','asmr/runs/')

def retry(call):
 for attempt in range(4):
  try:return call()
  except Exception as error:
   status=getattr(getattr(error,'resp',None),'status',None)
   if status not in (408,429,500,502,503,504) and not isinstance(error,(TimeoutError,ConnectionError,OSError)):raise
   if attempt==3:raise
   time.sleep(2**attempt)

def eligible(item,folder,now,include_recent=False):
 if folder not in item.get('parents',[]) or item.get('trashed') or item.get('mimeType')=='application/vnd.google-apps.folder':return None
 key=item.get('name','').replace('__','/')
 if not key.startswith(PREFIXES) or Path(key).suffix.lower() not in MEDIA:return None
 if item.get('appProperties',{}).get('workflow_key')!=hashlib.sha256(key.encode()).hexdigest():return None
 modified=dt.datetime.fromisoformat(item['modifiedTime'].replace('Z','+00:00'))
 if not include_recent and (now-modified).total_seconds()<2*3600:return None
 match=re.search(r'(?<![0-9])([0-9]{10,})(?![0-9])',key)
 if not match and (now-modified).total_seconds()<7*86400:return None
 return dict(id=item['id'],folder=folder,key=key,size=int(item.get('size',0)),modifiedTime=item['modifiedTime'],run_id=match.group(1) if match else None)

class Sweep:
 def __init__(self):
  self.client=build('drive','v3',credentials=Credentials.from_authorized_user_info(json.loads(os.environ['DRIVE_TOKEN_JSON'])),cache_discovery=False)
  self.root=os.environ['DRIVE_FOLDER_ID'];self.now=dt.datetime.now(dt.timezone.utc);self.statuses={}
  self.session=requests.Session();self.session.headers.update(Authorization='Bearer '+os.environ['GITHUB_TOKEN'],Accept='application/vnd.github+json')
  self.repo=os.environ['GITHUB_REPOSITORY']
  self.include_recent=os.getenv('CLEANUP_RECENT_COMPLETED')=='true'
 def private(self,fid):
  permissions=retry(lambda:self.client.permissions().list(fileId=fid,fields='permissions(type,role)',pageSize=100).execute())
  if any(p.get('role')!='owner' for p in permissions.get('permissions',[])):raise ValueError('Non-private automation storage rejected')
 def files(self,folder):
  result=[];token=None
  while True:
   page=retry(lambda:self.client.files().list(q=f"'{folder}' in parents and trashed=false",fields='nextPageToken,files(id,name,size,mimeType,appProperties,parents,modifiedTime,trashed)',pageSize=1000,pageToken=token).execute())
   result+=page.get('files',[]);token=page.get('nextPageToken')
   if not token:return result
 def quota(self):return retry(lambda:self.client.about().get(fields='storageQuota').execute())['storageQuota']
 def completed(self,run):
  if run is None:return True # Only tagged media older than seven days in an explicit run namespace.
  if run not in self.statuses:
   response=self.session.get(f'https://api.github.com/repos/{self.repo}/actions/runs/{run}',timeout=30)
   # Unknown/missing run identity is retained, never guessed as completed.
   if response.status_code==404:self.statuses[run]=False
   else:
    response.raise_for_status();self.statuses[run]=response.json().get('status')=='completed'
  return self.statuses[run]
 def plan(self):
  root=retry(lambda:self.client.files().get(fileId=self.root,fields='id,mimeType,trashed,appProperties').execute())
  if root.get('trashed') or root.get('mimeType')!='application/vnd.google-apps.folder' or not any(root.get('appProperties',{}).get(k)=='v1' for k in ROOT_MARKERS):raise ValueError('Wrong dedicated project root')
  folders=[self.root];candidates=[];retained=0
  for folder in folders:
   self.private(folder)
   for item in self.files(folder):
    if item.get('mimeType')=='application/vnd.google-apps.folder':
     if any(k.endswith('_root') and v=='v1' for k,v in item.get('appProperties',{}).items()):folders.append(item['id'])
     continue
    entry=eligible(item,folder,self.now,self.include_recent)
    if entry and self.completed(entry['run_id']):candidates.append(entry)
    elif Path(item.get('name','')).suffix.lower() in MEDIA:retained+=1
  return dict(repository=self.repo,root=self.root,quota_before=self.quota(),include_recent=self.include_recent,files=candidates,bytes=sum(x['size'] for x in candidates),retained_media=retained)
 def apply(self,plan):
  if plan['repository']!=self.repo or plan['root']!=self.root:raise ValueError('Cleanup manifest destination mismatch')
  self.include_recent=bool(plan.get('include_recent',False))
  deleted=0;reclaimed=0
  for item in plan['files']:
   remote=retry(lambda:self.client.files().get(fileId=item['id'],fields='id,name,size,mimeType,appProperties,parents,modifiedTime,trashed').execute())
   candidate=eligible(remote,item['folder'],self.now,self.include_recent)
   if candidate!=item or not self.completed(item['run_id']):raise ValueError('Cleanup identity changed; retained')
   self.private(item['id'])
   retry(lambda:self.client.files().delete(fileId=item['id']).execute())
   deleted+=1;reclaimed+=item['size']
   if deleted%25==0:print(json.dumps(dict(deleted=deleted,reclaimed_bytes=reclaimed)),flush=True)
  remaining=[]
  for folder in {x['folder'] for x in plan['files']}:
   remaining += [x['id'] for x in self.files(folder) if eligible(x,folder,self.now,self.include_recent) and self.completed(eligible(x,folder,self.now,self.include_recent)['run_id'])]
  report=dict(repository=self.repo,deleted_files=deleted,reclaimed_bytes=reclaimed,remaining_old_media=len(remaining),quota_after=self.quota(),retained_media=plan['retained_media'])
  Path('cleanup-report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
  if remaining:raise RuntimeError('Old media remains; inspect cleanup report')

def main():
 p=argparse.ArgumentParser();p.add_argument('stage',choices=['plan','apply']);a=p.parse_args();s=Sweep()
 if a.stage=='plan':
  plan=s.plan();Path('cleanup-plan.json').write_text(json.dumps(plan,indent=2));print(json.dumps({k:v for k,v in plan.items() if k not in ('files','root')}),flush=True)
 else:s.apply(json.loads(Path('cleanup-plan.json').read_text()))
if __name__=='__main__':main()
