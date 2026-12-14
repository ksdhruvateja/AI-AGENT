"""Build a staged LoRA candidate from reviewed, licensed prompt/completion pairs."""
import argparse
import hashlib
import json
from pathlib import Path
import re


def read_examples(path):
    data=[]
    supplied=set()
    for number,line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(),1):
        if not line.strip():
            continue
        row=json.loads(line)
        keys=('prompt','completion','source','license')
        if row.get('reviewed') is not True or not all(isinstance(row.get(k),str) and row[k].strip() for k in keys):
            raise ValueError(f'{path.name}:{number} needs reviewed=true, prompt, completion, source and license')
        key=' '.join(row['prompt'].casefold().split())
        if key in supplied:
            raise ValueError(f'{path.name}:{number} duplicates an earlier prompt')
        supplied.add(key)
        data.append({k:row[k].strip() for k in keys})
    return data,supplied


def dataset_report(train, held):
    training, prompts=read_examples(train)
    holdout, test_prompts=read_examples(held)
    if prompts & test_prompts:
        raise ValueError('Training and held-out files share prompts')
    if not training or not holdout:
        raise ValueError('Provide nonempty training and held-out files')
    return training,holdout,dict(
        train=len(training),held_out=len(holdout),licenses=sorted({r['license'] for r in training+holdout}),
        files={name:hashlib.sha256(path.read_bytes()).hexdigest()
               for name,path in (('train',train),('holdout',held))})


def fit(args,train,held,receipt):
    import torch
    from datasets import Dataset
    from peft import LoraConfig
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    from trl import SFTConfig, SFTTrainer

    if not torch.cuda.is_available():
        raise RuntimeError('CUDA training is unavailable in this Python environment')
    if args.output.exists():
        raise ValueError('Choose a new output directory for this candidate')
    tokenizer=AutoTokenizer.from_pretrained(args.base,revision=args.revision)
    model=AutoModelForCausalLM.from_pretrained(args.base,revision=args.revision,device_map={'':0},
        quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type='nf4',
                                              bnb_4bit_compute_dtype=torch.float16))
    def dataset(rows):
        return Dataset.from_list([dict(prompt=[dict(role='user',content=row['prompt'])],
                                       completion=[dict(role='assistant',content=row['completion'])]) for row in rows])
    config=SFTConfig(output_dir=str(args.output),seed=42,data_seed=42,max_length=1024,
                     completion_only_loss=True,per_device_train_batch_size=1,gradient_accumulation_steps=8,
                     per_device_eval_batch_size=1,num_train_epochs=1,learning_rate=0.0001,
                     gradient_checkpointing=True,report_to='none',save_strategy='no')
    trainer=SFTTrainer(model=model,args=config,processing_class=tokenizer,train_dataset=dataset(train),
                       eval_dataset=dataset(held),peft_config=LoraConfig(r=8,lora_alpha=16,
                       target_modules=['q_proj','v_proj'],task_type='CAUSAL_LM'))
    baseline=trainer.evaluate()['eval_loss']
    result=trainer.train()
    candidate=trainer.evaluate()['eval_loss']
    trainer.save_model(str(args.output/'adapter'))
    receipt.update(base=args.base,revision=args.revision,holdout_loss_before=baseline,holdout_loss_after=candidate,
                   training_metrics=result.metrics,staged=True)
    (args.output/'evaluation.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--train',type=Path,required=True)
    parser.add_argument('--holdout',type=Path,required=True)
    parser.add_argument('--base')
    parser.add_argument('--revision')
    parser.add_argument('--output',type=Path)
    parser.add_argument('--validate-only',action='store_true')
    args=parser.parse_args()
    training,holdout,receipt=dataset_report(args.train,args.holdout)
    if not args.validate_only:
        if not args.base or not args.output or not re.fullmatch(r'[a-f0-9]{40}',args.revision or ''):
            parser.error('Training requires --base, a pinned 40-character --revision and --output')
        fit(args,training,holdout,receipt)
    print(json.dumps(receipt,indent=2))

