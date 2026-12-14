"""Download the pinned Wan model once, with resumable, bounded HTTP ranges."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import os
from pathlib import Path
import sys
import time
from urllib.request import Request, urlopen

WAN='Wan-AI/Wan2.2-TI2V-5B-Diffusers'
REV='b8fff7315c768468a5333511427288870b2e9635'
QUANT='QuantStack/Wan2.2-TI2V-5B-GGUF'
QUANT_REV='57437632ddd08bdcbd1508c866aa22e126ed51d2'
CHECKPOINT='Wan2.2-TI2V-5B-Q5_K_M.gguf'
RANGE=32*1024*1024


def fetch_part(url, target, size, start, stop, marker):
    if marker.is_file():
        return
    for attempt in range(5):
        try:
            req=Request(url,headers={'Range':f'bytes={start}-{stop}'})
            with urlopen(req,timeout=45) as response:
                if response.status!=206 or response.headers.get('Content-Range')!=f'bytes {start}-{stop}/{size}':
                    raise OSError('The model host did not honor the range request')
                with target.open('r+b',buffering=0) as out:
                    out.seek(start)
                    count=0
                    while part:=response.read(1024*1024):
                        out.write(part);count+=len(part)
                if count!=stop-start+1:
                    raise OSError('The download range was truncated')
            marker.touch()
            return
        except OSError:
            if attempt==4:
                raise
            time.sleep(2+attempt)


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def download(root,records):
    with ThreadPoolExecutor(max_workers=10) as pool:
        for repo,revision,entry in records:
            target=root/entry.rfilename
            target.parent.mkdir(parents=True,exist_ok=True)
            size=entry.size
            checksum=entry.lfs.sha256 if entry.lfs else None
            if target.is_file() and target.stat().st_size==size and (not checksum or sha(target)==checksum):
                continue
            url=f'https://huggingface.co/{repo}/resolve/{revision}/{entry.rfilename}?download=true'
            if size<RANGE:
                with urlopen(url,timeout=45) as response:
                    payload=response.read(size+1)
                if len(payload)!=size:
                    raise OSError('An installation file was truncated')
                target.write_bytes(payload)
                continue
            partial=target.with_name(target.name+'.ranges')
            if not partial.exists():
                with partial.open('wb') as out:
                    out.truncate(size)
            pending=[]
            markers=[]
            for start in range(0,size,RANGE):
                marker=partial.with_name(partial.name+f'.{start}.ok')
                markers.append(marker)
                pending.append(pool.submit(fetch_part,url,partial,size,start,min(start+RANGE,size)-1,marker))
            for n,future in enumerate(as_completed(pending),1):
                future.result()
                if n%16==0 or n==len(pending):
                    print(f'{entry.rfilename}: {n}/{len(pending)} ranges',flush=True)
            if checksum and sha(partial)!=checksum:
                for marker in markers: marker.unlink(missing_ok=True)
                raise OSError('The model file checksum did not match the pinned download')
            partial.replace(target)


def install(root):
    import msvcrt
    from huggingface_hub import HfApi

    root.mkdir(parents=True,exist_ok=True)
    with (root/'install.lock').open('a+b') as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:
            return
        if (root/'READY').is_file():
            return
        api=HfApi()
        quant=api.model_info(QUANT,revision=QUANT_REV,files_metadata=True)
        official=api.model_info(WAN,revision=REV,files_metadata=True)
        records=[(QUANT,QUANT_REV,f) for f in quant.siblings if f.rfilename==CHECKPOINT]
        records.extend((WAN,REV,f) for f in official.siblings if
                       f.rfilename in ('model_index.json','README.md','transformer/config.json')
                       or f.rfilename.startswith(('tokenizer/','scheduler/','text_encoder/','vae/')))
        if len(records)<10:
            raise RuntimeError('The pinned model manifest is incomplete')
        download(root,records)
        (root/'READY').write_text(REV,encoding='ascii')
        print('Local motion model installed',flush=True)


if __name__=='__main__':
    os.environ.setdefault('HF_HUB_DISABLE_TELEMETRY','1')
    install(Path(sys.argv[1]))
