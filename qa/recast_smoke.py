"""Check the public notebook API cheaply. No user media, full Wan weights, GPU or output artifacts."""
import json, os, sys, subprocess, tempfile, gc, shutil
from pathlib import Path
import torch
torch.set_num_threads(2)
os.environ.update(HF_HUB_DISABLE_TELEMETRY="1",HF_HUB_DISABLE_IMPLICIT_TOKEN="1",DO_NOT_TRACK="1")
notebook = json.loads(Path("examples/DotLab-Recast-Free.ipynb").read_text())
cells = ["".join(c["source"]) for c in notebook["cells"] if c["cell_type"]=="code"]
for i,body in enumerate(cells):
    compile(body,"cell-"+str(i),"exec")
exec(cells[0][cells[0].index("subprocess.check_call"):])
GiB,free=2**30,16*2**30
exec(cells[1])
exec(cells[2])
exec(cells[3])

def tiny_components(root):
    from transformers import UMT5Config, PreTrainedTokenizerFast
    from tokenizers import Tokenizer
    from tokenizers.models import WordLevel
    tk=Tokenizer(WordLevel({"<pad>":0, "<unk>":1, "</s>":2}, unk_token="<unk>"))
    PreTrainedTokenizerFast(tokenizer_object=tk, pad_token="<pad>", unk_token="<unk>", eos_token="</s>").save_pretrained(root/"tokenizer")
    cfg=UMT5Config(vocab_size=3,d_model=32,d_ff=64,d_kv=8,num_layers=1,num_heads=4)
    UMT5EncoderModel(cfg).save_pretrained(root/"text_encoder")
    AutoencoderKLWan(base_dim=4,z_dim=16,dim_mult=[1,1,1,1],num_res_blocks=1,
                     temperal_downsample=[False,True,True]).save_pretrained(root/"vae")
    WanVACETransformer3DModel(num_attention_heads=2,attention_head_dim=12,in_channels=16,
        out_channels=16,text_dim=32,freq_dim=256,ffn_dim=32,num_layers=3,
        rope_max_seq_len=64,vace_layers=[0,2],vace_in_channels=96).save_pretrained(root/"transformer")
    FlowMatchEulerDiscreteScheduler(shift=3).save_pretrained(root/"scheduler")

with tempfile.TemporaryDirectory() as folder:
    work=Path(folder)
    # Same public repository metadata as the notebook, without downloading model weights.
    imports, rest=cells[5].split("device=torch.device",1)
    exec(imports)
    from huggingface_hub import list_repo_files
    paths=list_repo_files(repo,revision=revision,token=False)
    for component in ["text_encoder", "transformer", "vae"]:
        assert any(p.startswith(component+"/") and p.endswith(".safetensors") for p in paths),component
    print("PASS official repository structure")
    test=[Image.new("RGB",(256,256),"black") for _ in range(33)]
    for i,im in enumerate(test):
        im.paste((0,240,190),(64+i,70,78+i,180))
        im.paste((240,80,50),(50+i,84,120+i,98))
    path=work/"DotLab-Normalized-1.mp4"
    encode(test,path,16)
    guides=guide_frames(path,64,17,16)
    reference=guides[0]
    print("PASS real frame guard, synthetic signal, H.264 and guide decoding")
    # Use the notebook functions with local toy weights in float32 on CPU.
    side,steps,device,dtype,bf16=64,2,torch.device("cpu"),torch.float32,False
    torch.manual_seed(817)
    repo=str(work/"tiny")
    tiny_components(Path(repo))
    source={"local_files_only":True}
    code=rest[rest.index("def clean()"):]
    code=code.replace("torch.cuda.mem_get_info()[0]","free")
    code=code.replace('device_map="auto",max_memory={0:f"{reserve}GiB","cpu":"3GiB"}','device_map={"":"cpu"}')
    code=code.replace("pipe.enable_model_cpu_offload()","pipe.to(device)")
    exec(code)
    output=render()
    assert len(output)==17 and all(im.size==(64,64) for im in output)
    print("PASS WanVACEPipeline reference + pose, embeddings, UniPC and VAE output shapes with tiny random weights")
