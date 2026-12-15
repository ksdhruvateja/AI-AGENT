from local_paths import MODELS
(MODELS/'piper').mkdir(exist_ok=True,parents=True)
import os, shutil
os.environ['HF_HOME'] = str(MODELS/'hf'); os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'
from huggingface_hub import hf_hub_download, snapshot_download
K = ['af_heart','af_bella','af_nicole','af_aoede','af_kore','af_sarah','af_alloy','af_nova','af_sky','af_jessica','af_river',
     'am_fenrir','am_michael','am_puck','am_echo','am_eric','am_liam','am_onyx','am_santa','am_adam',
     'bf_emma','bf_isabella','bf_alice','bf_lily','bm_fable','bm_george','bm_lewis','bm_daniel']
snapshot_download('hexgrad/Kokoro-82M', allow_patterns=['config.json', 'kokoro-v1_0.pth'] + [f'voices/{v}.pt' for v in K]); print('kokoro ok', flush=True)
snapshot_download('ResembleAI/chatterbox', allow_patterns=['*.safetensors', '*.json', '*.pt', '*.txt', '*.wav', '*.flac']); print('chatterbox ok', flush=True)
P = ['en_US/kristin/medium', 'en_US/ljspeech/medium', 'en_US/kathleen/medium', 'en_US/joe/medium', 'en_US/john/medium', 'en_US/norman/medium',
     'en_US/libritts/high', 'en_GB/cori/medium', 'en_GB/alba/medium', 'en_GB/vctk/medium', 'en_GB/aru/medium']
for p in P:
    loc, name, q = p.split('/'); base = f'{loc}-{name}-{q}'
    for ext in ('.onnx', '.onnx.json', 'MODEL_CARD'):
        f = hf_hub_download('rhasspy/piper-voices', f'en/{loc}/{name}/{q}/' + (base + ext if ext != 'MODEL_CARD' else 'MODEL_CARD'))
        shutil.copy(f, os.path.join(str(MODELS/'piper'), base + (ext if ext != 'MODEL_CARD' else '.MODEL_CARD.txt')))
    print('piper', base, flush=True)
snapshot_download('stabilityai/stable-diffusion-xl-base-1.0', allow_patterns=['model_index.json', '*/config.json', 'scheduler/*', 'tokenizer*/*',
    'text_encoder/model.fp16.safetensors', 'text_encoder_2/model.fp16.safetensors', 'unet/diffusion_pytorch_model.fp16.safetensors',
    'vae/diffusion_pytorch_model.fp16.safetensors', 'LICENSE.md']); print('sdxl ok', flush=True)
