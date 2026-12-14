"""Isolated local audio-driven talking-head renderer for fictional presenters."""
import json
import os
from pathlib import Path
import runpy
import shutil
import sys


def main(job):
    home=Path(job['models'])/'talking-local'
    checkout=home/'SadTalker-cd4c0465ae0b54a6f85af57f5c65fec9fe23e7f8'
    sys.path[:0]=[str(home/'packages'),str(Path(job['models'])/'video-runtime'),str(checkout)]
    ffmpeg=home/'bin'/'ffmpeg.exe'
    if not ffmpeg.exists():
        ffmpeg.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(job['ffmpeg'],ffmpeg)
    os.environ['PATH']=str(ffmpeg.parent)+os.pathsep+os.environ['PATH']
    os.environ['TORCH_HOME']=str(home/'torch-cache')
    os.environ['HF_HUB_OFFLINE']='1'
    os.chdir(checkout)
    # BasicSR uses the former torchvision import path for this unchanged function.
    import torchvision.transforms.functional as tv_transforms
    sys.modules.setdefault('torchvision.transforms.functional_tensor',tv_transforms)
    script=checkout/'inference.py'
    destination=Path(job['output']).resolve()
    results=destination.parent/'talker'
    sys.argv=[str(script),'--driven_audio',str(Path(job['audio']).resolve()),
              '--source_image',str(Path(job['portrait']).resolve()),
              '--checkpoint_dir',str(checkout/'checkpoints'),'--result_dir',str(results),
              '--still','--size','512','--preprocess','full','--expression_scale','0.85','--batch_size','2']
    if job.get('cpu'):sys.argv.append('--cpu')
    runpy.run_path(str(script),run_name='__main__')
    videos=sorted(results.glob('*.mp4'),key=lambda p:p.stat().st_mtime_ns)
    if not videos:
        raise RuntimeError('The local talking-head model returned no video')
    videos[-1].replace(destination)


if __name__=='__main__':
    main(json.loads(Path(sys.argv[1]).read_text(encoding='utf-8-sig')))
