"""Review the pinned app download catalog against the upstream model metadata."""
import json, re, time, urllib.request, urllib.error
sources=[
 ("calcuis/wan-1.3b-gguf", r".*vace.*gguf$"),
 ("city96/umt5-xxl-encoder-gguf", r".*Q[345].*gguf$"),
 ("Comfy-Org/Wan_2.1_ComfyUI_repackaged", r".*/wan_2.1_vae.safetensors$"),
 ("Qwen/Qwen3-1.7B-GGUF", r".*Q4_K_M.gguf$"),
 ("Qwen/Qwen3-4B-GGUF", r".*Q4_K_M.gguf$"),
 ("unsloth/Qwen3-1.7B-GGUF", r".*Q4_K_M.gguf$"),
 ("unsloth/Qwen3-4B-GGUF", r".*Q4_K_M.gguf$"),
 ("ggml-org/SmolVLM-500M-Instruct-GGUF",r".*(Q8_0|mmproj|f16).*gguf$"),
 ("ggml-org/SmolVLM2-500M-Video-Instruct-GGUF",r".*(Q8_0|mmproj|f16).*gguf$"),
 ("ByteDance/Hyper-SD",r"Hyper-SD15-[48]steps-lora.safetensors$"),
 ("latent-consistency/lcm-lora-sdv1-5",r"pytorch_lora_weights.safetensors$"),
 ("second-state/stable-diffusion-v1-5-GGUF",r".*-Q[458]_0.gguf$"),
 ("Qwen/Qwen3-0.6B-GGUF",r".*Q8_0.gguf$"),
]
def lookup(repo,pattern):
    for attempt in range(3):
        try:
            with urllib.request.urlopen("https://huggingface.co/api/models/"+repo+"?blobs=true",timeout=30) as f:
                body=json.load(f)
            rows=[s for s in body['siblings'] if re.fullmatch(pattern,s['rfilename'],re.I)]
            if not rows: print('NO MATCH',repo,[s['rfilename'] for s in body['siblings']][:12])
            for s in rows:
                print('MODEL', repo,body['sha'],s['rfilename'],s['size'],s['lfs']['sha256'])
            return
        except urllib.error.HTTPError as e:
            if e.code in (401,403,404): print("UNAVAILABLE",repo,e.code);return
        except (OSError,KeyError,ValueError):
            pass
        time.sleep(1+attempt)
    print('RETRY',repo)
if __name__=='__main__':
    for source in sources: lookup(*source)
