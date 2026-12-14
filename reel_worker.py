"""Run local image and video inference in the isolated media Python environment."""
import json
import os
from pathlib import Path
import sys


STILL_PRESETS={
    'presenter':dict(steps=32,guidance=4.8,detail='Natural skin texture, gently imperfect hair, soft photographic light, and believable fabric.'),
    'detail':dict(steps=26,guidance=4.4,detail='Close phone-camera editorial detail, subtle texture and believable materials.'),
    'environment':dict(steps=30,guidance=4.8,detail='Editorial documentary photography with natural light and texture.'),
}


def inspect_still(image, expected=(768,1344)):
    """Detect unusable frames before passing them to the talking or motion renderer."""
    from PIL import Image,ImageStat

    sample=image.convert('L').resize((192,336),Image.Resampling.BILINEAR)
    histogram=sample.histogram()
    pixels=sum(histogram)
    dark=sum(histogram[:6])/pixels
    bright=sum(histogram[250:])/pixels
    deviation=ImageStat.Stat(sample).stddev[0]
    issues=[]
    if image.size!=expected:
        issues.append('unexpected image dimensions')
    if dark>.88 or bright>.88:
        issues.append('mostly black or white')
    if deviation<7:
        issues.append('too little tonal detail')
    return dict(size=list(image.size),dark_fraction=round(dark,3),bright_fraction=round(bright,3),
                luminance_deviation=round(deviation,2),issues=issues)


def generate_still(job,pipeline,generator):
    """Use a tightly scoped preset and one reproducible variation if the first frame fails."""
    shot=job.get('shot','environment')
    preset=STILL_PRESETS[shot]
    prompt=job['prompt'].strip()+' '+preset['detail']
    output=Path(job['portrait'])
    checks=[]
    for offset in range(2):
        seed=job['seed']+offset
        candidate=pipeline(prompt=prompt,negative_prompt=job['negative'],width=768,height=1344,
                           num_inference_steps=preset['steps'],guidance_scale=preset['guidance'],
                           generator=generator(seed)).images[0]
        evidence=inspect_still(candidate)
        checks.append(dict(seed=seed,**evidence))
        if not evidence['issues']:
            candidate.save(output)
            break
    selected=checks[-1]['seed'] if not checks[-1]['issues'] else None
    output.with_suffix('.quality.json').write_text(json.dumps(
        dict(shot=shot,selected_seed=selected,preset=preset,attempts=checks),indent=2),encoding='utf-8')
    if selected is None:
        raise ValueError('Local still failed visual preflight: '+', '.join(checks[-1]['issues']))


def main(job):
    root = Path(job['models'])
    sys.path.insert(0, str(root / 'video-runtime'))
    os.environ['HF_HOME'] = str(root / 'hf')
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'
    import torch
    from PIL import Image

    if not torch.cuda.is_available():
        raise RuntimeError('The media environment cannot access the NVIDIA GPU')
    if job['stage'] == 'portrait':
        from diffusers import StableDiffusionXLPipeline

        cache=root/'hf'/'hub'/'models--stabilityai--stable-diffusion-xl-base-1.0'
        commit=(cache/'refs'/'main').read_text(encoding='ascii').strip()
        snapshot=cache/'snapshots'/commit
        pipeline = StableDiffusionXLPipeline.from_pretrained(
            str(snapshot), variant='fp16',
            torch_dtype=torch.float16, local_files_only=True, add_watermarker=False)
        pipeline.enable_model_cpu_offload()
        generate_still(job,pipeline,lambda seed:torch.Generator(device='cpu').manual_seed(seed))
        return

    import numpy as np
    from diffusers import AutoencoderKLWan, GGUFQuantizationConfig, WanImageToVideoPipeline, WanTransformer3DModel
    from diffusers.utils import export_to_video
    from transformers import UMT5EncoderModel

    model = root / 'wan-local'
    if (model / 'NATIVE_READY').is_file():
        transformer=WanTransformer3DModel.from_pretrained(
            str(model),subfolder='transformer',torch_dtype=torch.bfloat16,local_files_only=True)
    else:
        transformer=WanTransformer3DModel.from_single_file(
            str(model / 'Wan2.2-TI2V-5B-Q5_K_M.gguf'),
            config=str(model),subfolder='transformer',
            quantization_config=GGUFQuantizationConfig(compute_dtype=torch.bfloat16),
            torch_dtype=torch.bfloat16,local_files_only=True)
    vae=AutoencoderKLWan.from_pretrained(str(model),subfolder='vae',torch_dtype=torch.float32,local_files_only=True)
    # The official checkpoint stores shared.weight once. New Transformers versions
    # obey the legacy config's tie_word_embeddings=False and otherwise initialize
    # encoder.embed_tokens separately, which corrupts video conditioning.
    encoder=UMT5EncoderModel.from_pretrained(
        str(model),subfolder='text_encoder',tie_word_embeddings=True,
        torch_dtype=torch.bfloat16,local_files_only=True)
    encoder.encoder.embed_tokens=encoder.shared
    pipeline=WanImageToVideoPipeline.from_pretrained(
        str(model),transformer=transformer,vae=vae,text_encoder=encoder,
        torch_dtype=torch.bfloat16,local_files_only=True)
    pipeline.enable_model_cpu_offload()
    pipeline.vae.enable_tiling()
    reference = Image.open(job['portrait']).convert('RGB')
    for clip in job['clips']:
        print(f"Generating motion clip {clip['number']}",flush=True)
        prompt=clip['prompt'].replace('standing beside a parked exotic car in soft natural showroom daylight',
                                      'remaining in the reference pose and automotive setting, in the same soft daylight')
        frames = pipeline(
            image=reference, prompt=prompt, negative_prompt=job['negative'],
            height=640, width=384, num_frames=49, num_inference_steps=18, guidance_scale=4.0,
            max_sequence_length=192,
            generator=torch.Generator(device='cpu').manual_seed(clip['seed']),
        ).frames[0]
        samples=np.asarray(frames)[[len(frames)//3,len(frames)*2//3,-1],::4,::4,:3]
        if not np.isfinite(samples).all() or min(samples.mean(axis=-1).std(axis=(1,2)))<0.035:
            raise RuntimeError('Motion output lost its image detail before the scene finished')
        export_to_video(frames, clip['path'], fps=16)
        print(f"Motion clip {clip['number']} complete",flush=True)


if __name__ == '__main__':
    main(json.loads(Path(sys.argv[1]).read_text(encoding='utf-8')))
