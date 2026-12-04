"""Publish only the audited Pages dependency bundle, preserving remote history."""
from pathlib import Path
import json,subprocess,os,urllib.request,base64,hashlib,time
ROOT=Path(__file__).resolve().parents[1]
REPO='thucyx/netpharm-showcase'
def main():
 manifest=json.loads((ROOT/'outputs/verification/latest/pages-links.json').read_text(encoding='utf-8'))
 bundle=ROOT/'work/github-pages-site'
 p=subprocess.run(['git','-c','credential.interactive=false','credential','fill'],input='protocol=https\nhost=github.com\n\n',text=True,capture_output=True,env={**os.environ,'GIT_TERMINAL_PROMPT':'0','GCM_INTERACTIVE':'never'})
 credential=dict(line.split('=',1) for line in p.stdout.splitlines() if '=' in line)
 if 'password' not in credential:raise RuntimeError('GitHub authentication unavailable')
 def api(path,data=None,method=None):
  req=urllib.request.Request('https://api.github.com/repos/'+REPO+'/'+path,data=json.dumps(data,ensure_ascii=False).encode() if data is not None else None,headers={'Authorization':'Bearer '+credential['password'],'Accept':'application/vnd.github+json','Content-Type':'application/json'},method=method)
  with urllib.request.urlopen(req,timeout=90) as res:return json.load(res)
 parent=api('git/ref/heads/main')['object']['sha'];base=api('git/commits/'+parent)['tree']['sha'];tree=[]
 for rel in manifest['files']:
  raw=(bundle/rel).read_bytes();entry={'path':rel,'mode':'100644','type':'blob'}
  try:entry['content']=raw.decode('utf-8')
  except UnicodeDecodeError:
   entry['sha']=api('git/blobs',{'content':base64.b64encode(raw).decode(),'encoding':'base64'})['sha']
  tree.append(entry)
 newtree=api('git/trees',{'base_tree':base,'tree':tree})['sha']
 commit=api('git/commits',{'message':'Fix Pages evidence links and include all linked source files','tree':newtree,'parents':[parent]})['sha']
 api('git/refs/heads/main',{'sha':commit,'force':False},'PATCH')
 result={'repository':REPO,'previous_commit':parent,'commit':commit,'files':manifest['count'],'bytes':manifest['bytes'],'published_paths':manifest['files']}
 (ROOT/'outputs/verification/latest/pages-publish.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps({k:v for k,v in result.items() if k!='published_paths'},ensure_ascii=False))
if __name__=='__main__':main()
