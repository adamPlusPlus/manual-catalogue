"""Ask archive.org how many pages each item's scans have: python3 -I scripts/import/pages.py ids.json pages.jsonl <seconds>

Resumable. lists.py reads pages.jsonl. The number that counts is "filecount" of the _jp2.zip: that is how many page
pictures there are. The item's "imagecount" is one too high for comic-book uploads, and archive.org answers a page past
the end with page 0, so a wrong count isn't visible as an error.
"""
import json
import re
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor as P
ids=json.load(open(sys.argv[1]));o=sys.argv[2];T=time.time()+int(sys.argv[3])
try: done={json.loads(l)['id'] for l in open(o)}
except FileNotFoundError: done=set()
L=threading.Lock();out=open(o,'a')
def g(i):
    if i in done or time.time()>T: return
    r=subprocess.run(['curl','-sS','-m','60','-A','manuals-index/1.0','https://archive.org/metadata/'+i],capture_output=True)
    try: j=json.loads(r.stdout)
    except Exception: return
    rec={'id':i,'n':len(j.get('files',[])),'dark':j.get('is_dark'),'ic':(j.get('metadata')or{}).get('imagecount'),'f':[[f['name'],f.get('source'),f.get('format'),f.get('filecount'),f.get('size')] for f in j.get('files',[]) if re.search(r'(\.pdf|_jp2\.zip|_jp2\.tar|\.cb[rz])$',f['name'],re.I)]}
    if not rec['n'] and not rec['dark'] and not r.stdout.strip().startswith(b'{}'): return
    with L: out.write(json.dumps(rec)+'\n');out.flush()
with P(16) as p: list(p.map(g,ids))
print(len({json.loads(l)['id'] for l in open(o)}),'of',len(ids))
