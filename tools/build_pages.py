"""Build a relocatable GitHub Pages bundle including linked source evidence."""
from pathlib import Path
import re,json,posixpath,shutil,html
from urllib.parse import unquote,urlsplit
ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/'work/github-pages-site'
def main():
 inventory={p.relative_to(ROOT).as_posix():p for p in ROOT.rglob('*') if p.is_file() and 'work' not in p.relative_to(ROOT).parts and '__pycache__' not in p.parts}
 page='outputs/showcase/index.html';source=inventory[page].read_text(encoding='utf-8')
 selected={page};broken=[];links=[]
 def add(href,base,strict=False):
  href=html.unescape(href)
  if not href or href.startswith(('#','//')) or urlsplit(href).scheme:return
  path=unquote(href.split('#')[0].split('?')[0])
  target=posixpath.normpath(posixpath.join(posixpath.dirname(base),path))
  if target in inventory:
   selected.add(target);links.append({'from':base,'href':href,'target':target})
  elif strict:broken.append({'from':base,'href':href,'target':target})
 def html_links(text,base):
  text=re.sub(r'<script\b[^>]*>[\s\S]*?</script>','',text,flags=re.I)
  for h in re.findall(r'(?:href|src)=["\']([^"\']+)',text):add(h,base,True)
 html_links(source,page)
 payload=json.loads(re.search(r'var D=([\s\S]*?), S=D\.summary',source)[1])
 def walk(o):
  if isinstance(o,str) and len(o)<400 and re.search(r'\.(?:md|json|tsv|csv|pdf|html|png|svg|py|txt)(?:#.*)?$',o):
   add(o,page);add(o,'index.html')
  elif isinstance(o,dict):
   for v in o.values():walk(v)
  elif isinstance(o,list):
   for v in o:walk(v)
 walk(payload)
 # These links are assembled from case identifiers by JavaScript.
 selected.update(p for p in inventory if p.startswith('outputs/edge-cases/') and p.endswith('/report.md'))
 visited=set()
 while selected-visited:
  for p in sorted(selected-visited):
   visited.add(p)
   if p.endswith('.md'):
    text=inventory[p].read_text(encoding='utf-8-sig')
    for h in re.findall(r'\]\(([^)]+)\)',text):
     add(h.strip('<>'),p)  # preserve raw archives; only include resolvable source links
   elif p.endswith('.html'):html_links(inventory[p].read_text(encoding='utf-8-sig'),p)
 if broken:raise ValueError(json.dumps(broken,ensure_ascii=False,indent=2))
 DEST.mkdir(parents=True,exist_ok=True)
 for p in sorted(selected):
  target=DEST/p;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(inventory[p],target)
 (DEST/'index.html').write_text(source.replace('<head>','<head>\n<base href="./outputs/showcase/">',1),encoding='utf-8')
 (DEST/'.nojekyll').write_text('',encoding='utf-8')
 files=sorted(selected|{'index.html','.nojekyll'})
 manifest={'files':files,'count':len(files),'bytes':sum((DEST/p).stat().st_size for p in files),'links':links,'broken_links':broken,'root_base':'./outputs/showcase/'}
 (ROOT/'outputs/verification/latest/pages-links.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps({k:v for k,v in manifest.items() if k not in ['files','links']},ensure_ascii=False))
if __name__=='__main__':main()
