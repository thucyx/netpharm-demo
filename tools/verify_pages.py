"""Verify every published dependency via HTTPS after Pages deployment."""
import json,time,urllib.request,urllib.error
from urllib.parse import quote
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 m=json.loads((ROOT/'outputs/verification/latest/pages-links.json').read_text(encoding='utf-8'))
 def check(p):
  u='https://thucyx.github.io/netpharm-showcase/'+quote(p,safe='/')
  try:
   with urllib.request.urlopen(urllib.request.Request(u,method='HEAD'),timeout=35) as r:return {'path':p,'status':r.status,'type':r.headers.get('Content-Type')}
  except Exception as e:return {'path':p,'status':getattr(e,'code',0),'error':str(e)}
 with ThreadPoolExecutor(max_workers=8) as pool:results=list(pool.map(check,m['files']))
 failed=[r for r in results if r['status']!=200]
 out={'site':'https://thucyx.github.io/netpharm-showcase/','checked':len(results),'passed':len(results)-len(failed),'failed':failed,'results':results}
 (ROOT/'outputs/verification/latest/pages-online-check.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps({k:v for k,v in out.items() if k!='results'},ensure_ascii=False))
if __name__=='__main__':main()
