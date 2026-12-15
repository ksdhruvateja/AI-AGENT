from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import shutil,urllib.request
from local_paths import MODELS
import subprocess,sys
home=MODELS/'talking-local'
revision='cd4c0465ae0b54a6f85af57f5c65fec9fe23e7f8'
base=home/('SadTalker-'+revision)
if not base.exists():
 subprocess.run(['git','clone','--no-checkout','https://github.com/OpenTalker/SadTalker.git',str(base)],check=True)
 subprocess.run(['git','-C',str(base),'checkout','--detach',revision],check=True)
if subprocess.check_output(['git','-C',str(base),'rev-parse','HEAD'],text=True).strip()!=revision:
 raise RuntimeError('Unexpected SadTalker revision')
release='https://github.com/OpenTalker/SadTalker/releases/download/v0.0.2-rc/'
weights='https://github.com/xinntao/facexlib/releases/download/v0.1.0/'
items=[('checkpoints',release,n) for n in ('mapping_00109-model.pth.tar','mapping_00229-model.pth.tar','SadTalker_V0.0.2_512.safetensors')]
items += [('gfpgan/weights',weights,n) for n in ('alignment_WFLW_4HG.pth','detection_Resnet50_Final.pth')]
def get(data):
 folder,prefix,name=data
 target=base/folder/name;target.parent.mkdir(parents=True,exist_ok=True)
 if target.is_file():return
 part=target.with_suffix(target.suffix+'.tmp')
 with urllib.request.urlopen(prefix+name,timeout=35) as r,part.open('wb') as out:shutil.copyfileobj(r,out,1024*1024)
 part.replace(target)
 print(name,target.stat().st_size,flush=True)
with ThreadPoolExecutor(max_workers=4) as pool:
 list(pool.map(get,items))

(home/'READY').write_text(revision,encoding='ascii')
