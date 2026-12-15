"""Voice and image worker (owner 13 Dec). Runs ONLY under D:\\OmniPro\\AI-Models\\media-env (Python 3.12, PyTorch CUDA),
started by voices.py / media.py as a short-lived process while models.gpu_hold keeps Ollama off the GPU.
When it exits, all of its GPU memory is freed.

Usage: media-env\\Scripts\\python.exe media_worker.py job.json   ->  one JSON line per job on stdout.
Job file: {"jobs": [ {op: "tts", engine, model, speaker, text, speed, energy, ref, out}, {op: "image", prompt, negative, width, height, steps, seed, out} ]}

Engines and their licences are in BUILD-LOG.md (13 Dec): Kokoro-82M Apache-2.0, Chatterbox MIT (PerTh watermark in every file),
Piper voices CC0 / public domain / CC BY 4.0 only, SDXL base 1.0 CreativeML Open RAIL++-M.
No cloning of a real person: the Chatterbox reference ("ref") is either the built-in default voice (none), a WAV this
app rendered from a built-in voice, or a consent recording the owner approved with written permission (voices.py checks that).
"""
import local_paths
import json, os, sys, wave

MODELS = os.environ.get('OMNI_MODELS', str(local_paths.MODELS))
os.environ.setdefault('HF_HOME', os.path.join(MODELS, 'hf'))
os.environ.setdefault('HF_HUB_DISABLE_TELEMETRY', '1')
PIPER_DIR = os.path.join(MODELS, 'piper')
_cache = {}

def save_wav(path, audio, sr):
    import numpy as np
    a = np.asarray(audio, dtype='float32').reshape(-1)
    a = np.clip(a, -1.0, 1.0)
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(int(sr))
        w.writeframes((a * 32767).astype('<i2').tobytes())

def kokoro(job):
    import numpy as np
    from kokoro import KPipeline
    lang = 'b' if job['model'][:1] == 'b' else 'a'          # bf_/bm_ British, af_/am_ American
    key = 'kokoro' + lang
    if key not in _cache: _cache[key] = KPipeline(lang_code=lang, repo_id='hexgrad/Kokoro-82M', device='cuda')
    parts = [np.asarray(a) for _, _, a in _cache[key](job['text'], voice=job['model'], speed=float(job.get('speed') or 1.0)) if a is not None]
    gap = np.zeros(int(24000 * 0.12), dtype='float32')
    out = []
    for p in parts: out += [p, gap]
    save_wav(job['out'], np.concatenate(out[:-1]) if out else gap, 24000)

def chatterbox(job):
    from chatterbox.tts import ChatterboxTTS
    if 'cb' not in _cache: _cache['cb'] = ChatterboxTTS.from_pretrained(device='cuda')
    m = _cache['cb']
    kw = dict(exaggeration=float(job.get('energy') if job.get('energy') is not None else 0.5),
              cfg_weight=float(job.get('cfg') if job.get('cfg') is not None else 0.5))
    if job.get('ref'): kw['audio_prompt_path'] = job['ref']
    wav = m.generate(job['text'], **kw)
    save_wav(job['out'], wav.squeeze(0).cpu().numpy(), m.sr)

def piper(job):
    from piper import PiperVoice, SynthesisConfig
    path = os.path.join(PIPER_DIR, job['model'] + '.onnx')
    if path not in _cache: _cache[path] = PiperVoice.load(path)
    v = _cache[path]
    energy = float(job.get('energy') if job.get('energy') is not None else 0.5)
    cfg = SynthesisConfig(speaker_id=job.get('speaker'), length_scale=1.0 / float(job.get('speed') or 1.0),
                          noise_scale=0.4 + 0.5 * energy, noise_w_scale=0.5 + 0.6 * energy)   # energy 0..1 -> Piper variation
    os.makedirs(os.path.dirname(job['out']) or '.', exist_ok=True)
    with wave.open(job['out'], 'wb') as w:
        v.synthesize_wav(job['text'], w, syn_config=cfg)

def image(job):
    import torch
    from diffusers import StableDiffusionXLPipeline
    if 'sdxl' not in _cache:
        p = StableDiffusionXLPipeline.from_pretrained('stabilityai/stable-diffusion-xl-base-1.0', torch_dtype=torch.float16,
                                                      variant='fp16', use_safetensors=True)
        p.enable_model_cpu_offload()
        _cache['sdxl'] = p
    g = torch.Generator('cuda').manual_seed(int(job.get('seed') or 0)) if job.get('seed') else None
    img = _cache['sdxl'](prompt=job['prompt'], negative_prompt=job.get('negative') or 'text, watermark, logo, signature, blurry, deformed hands',
                         width=int(job.get('width') or 1024), height=int(job.get('height') or 1024),
                         num_inference_steps=int(job.get('steps') or 30), generator=g).images[0]
    os.makedirs(os.path.dirname(job['out']) or '.', exist_ok=True)
    img.save(job['out'])

def analyse(job):
    """Median pitch (Hz) of the voiced frames and its spread in semitones (for estimated tags and gender)."""
    import numpy as np
    w = wave.open(job['out']); sr = w.getframerate(); a = np.frombuffer(w.readframes(w.getnframes()), dtype='<i2').astype('float32') / 32768; w.close()
    step = max(1, sr // 8000); a = a[::step]; sr //= step
    f0 = []
    for i in range(0, len(a) - 640, 320):
        fr = a[i:i + 640] - a[i:i + 640].mean()
        if np.sqrt((fr ** 2).mean()) < 0.02: continue
        ac = np.correlate(fr, fr, 'full')[639:]
        lo, hi = sr // 400, sr // 70
        k = lo + int(np.argmax(ac[lo:hi]))
        for div in (3, 2):                                   # octave check: a period of k/2 (or k/3) that is almost as strong is the real one
            j = int(round(k / div))
            if j >= lo:
                jj = j - 2 + int(np.argmax(ac[j - 2:j + 3]))
                if ac[jj] >= 0.85 * ac[k]: k = jj; break
        if ac[k] > 0.35 * ac[0]: f0.append(sr / k)
    if len(f0) < 10: return dict(f0=0, spread=0)
    f0 = np.array(f0); med = float(np.median(f0))
    st = 12 * np.log2(f0 / med); st = st[np.abs(st) < 12]
    return dict(f0=round(med, 1), spread=round(float(st.std()), 2))

ENGINES = dict(kokoro=kokoro, chatterbox=chatterbox, piper=piper)

def main(path):
    jobs = json.load(open(path, encoding='utf-8'))['jobs']
    for j in jobs:
        try:
            if j['op'] == 'tts': ENGINES[j['engine']](j)
            elif j['op'] == 'image': image(j)
            elif j['op'] == 'analyse':
                print(json.dumps(dict(out=j['out'], ok=True, **analyse(j))), flush=True); continue
            else: raise ValueError('unknown op')
            print(json.dumps(dict(out=j['out'], ok=True)), flush=True)
        except Exception as e:
            print(json.dumps(dict(out=j.get('out'), ok=False, error=f'{type(e).__name__}: {e}'[:400])), flush=True)

if __name__ == '__main__':
    main(sys.argv[1])
