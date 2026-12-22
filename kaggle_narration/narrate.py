"""Kaggle notebook (GPU): record the story narration with AI4Bharat's Indic Parler-TTS, on every GPU at once.

Input:  stories.json from the attached dataset (made by scripts/export_story_scripts.py): monuments, scenes, words.
Output: /kaggle/working/narration/{monument}/{NN}-{key}.mp3 and /kaggle/working/narration/recorded.json.
The model is gated on Hugging Face: the account must accept its terms once. The read-only token comes from the
Kaggle secret HF_TOKEN when the notebook is run from the editor, or else from hf_token.txt in the attached private
dataset {user}/virasat-hf-key (runs started from the command line do not receive secrets). It is never printed.
With "GPU T4 x2" the monuments are split in two halves, one per GPU, which roughly halves the time.
Recording stops after MAX_HOURS so the run ends, with its files saved, before Kaggle's 12-hour limit;
export again and run again for what is left.
"""
import glob
import json
import os
import subprocess
import sys
import threading

subprocess.run([sys.executable, "-m", "pip", "install", "-q", "git+https://github.com/huggingface/parler-tts.git", "lameenc"], check=True)

import time  # noqa: E402

from huggingface_hub import login  # noqa: E402

MAX_HOURS = 11
os.environ["NARRATION_STOP_AT"] = str(time.time() + MAX_HOURS * 3600)
try:
    from kaggle_secrets import UserSecretsClient
    login(token=UserSecretsClient().get_secret("HF_TOKEN"))      # saved in the Hugging Face cache, which the workers use
    print("Hugging Face: signed in with the HF_TOKEN secret", flush=True)
except Exception:
    key_files = glob.glob("/kaggle/input/**/hf_token.txt", recursive=True)
    if key_files:
        login(token=open(key_files[0], encoding="utf-8").read().strip())
        print("Hugging Face: signed in with the key from the private dataset", flush=True)
    else:   # no key at all: the gated model will refuse, say so plainly
        print("No Hugging Face key: attach the HF_TOKEN secret or the virasat-hf-key dataset. The model download will fail.")

# One worker per GPU. Each loads the model on its own GPU and records the monuments it is given.
WORKER = r'''
import json, os, sys, time
os.environ["USE_TF"] = "0"; os.environ["TRANSFORMERS_NO_TF"] = "1"; os.environ["USE_TORCH"] = "1"
import lameenc, numpy as np, torch
from parler_tts import ParlerTTSForConditionalGeneration
from transformers import AutoTokenizer

MODEL = "ai4bharat/indic-parler-tts"
VOICE = ("Mary speaks in a warm, clear, expressive voice with an Indian English accent, at a calm, slightly slow pace, "
         "like a storyteller narrating a documentary. The recording is very high quality with no background noise.")
gpu, job_file, out_root = sys.argv[1], sys.argv[2], sys.argv[3]
model = ParlerTTSForConditionalGeneration.from_pretrained(MODEL).to("cuda")
tokenizer = AutoTokenizer.from_pretrained(MODEL)
description_tokenizer = AutoTokenizer.from_pretrained(model.config.text_encoder._name_or_path)
rate = model.config.sampling_rate
voice_ids = description_tokenizer(VOICE, return_tensors="pt").to("cuda")


def to_mp3(samples):
    pcm = (np.clip(samples, -1, 1) * 32767).astype(np.int16).tobytes()
    encoder = lameenc.Encoder()
    encoder.set_bit_rate(64); encoder.set_in_sample_rate(rate); encoder.set_channels(1); encoder.set_quality(2)
    return encoder.encode(pcm) + encoder.flush()


def say(text):
    """One scene. Long scenes are read in parts of about 25 words (as AI4Bharat's own demo does) and joined."""
    parts, current = [], []
    for word in text.split():
        current.append(word)
        if len(current) >= 25 and word.endswith((",", ";", ".", "?", "!")):
            parts.append(" ".join(current)); current = []
    if current:
        parts.append(" ".join(current))
    pieces = []
    for part in parts:
        torch.manual_seed(7)                      # the same seed keeps the narrator's voice the same from scene to scene
        prompt = tokenizer(part, return_tensors="pt").to("cuda")
        with torch.no_grad():
            audio = model.generate(input_ids=voice_ids.input_ids, attention_mask=voice_ids.attention_mask,
                                   prompt_input_ids=prompt.input_ids, prompt_attention_mask=prompt.attention_mask)
        pieces.append(audio.cpu().numpy().squeeze())
        pieces.append(np.zeros(int(rate * 0.25), dtype=np.float32))   # a short breath between parts
    return np.concatenate(pieces)


recorded = {}
stop_at = float(os.environ.get("NARRATION_STOP_AT", "inf"))
for story in json.load(open(job_file, encoding="utf-8")):
    if time.time() > stop_at:
        print("time limit reached: stopping here; export again and run again for the rest", flush=True)
        break
    folder = os.path.join(out_root, story["slug"])
    os.makedirs(folder, exist_ok=True)
    for scene in story["scenes"]:
        started = time.time()
        try:
            samples = say(scene["say"])
        except Exception as error:
            print(f"{story['name']} scene {scene['index'] + 1}: failed ({type(error).__name__})", flush=True)
            continue
        name = f"{scene['index']:02d}-{scene['key']}.mp3"
        with open(os.path.join(folder, name), "wb") as handle:
            handle.write(to_mp3(samples))
        recorded.setdefault(story["slug"], []).append({"key": scene["key"], "file": name, "seconds": round(len(samples) / rate, 1),
                                                       "words": scene["say"][:80]})
        print(f"{story['name']} scene {scene['index'] + 1}: {len(samples) / rate:.1f} s ({time.time() - started:.0f} s)", flush=True)
        json.dump(recorded, open(os.path.join(out_root, f"recorded-{gpu}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("worker done:", sum(len(v) for v in recorded.values()), "scenes", flush=True)
'''

import torch  # noqa: E402

stories = json.load(open(glob.glob("/kaggle/input/**/stories.json", recursive=True)[0], encoding="utf-8"))
out_root = "/kaggle/working/narration"
os.makedirs(out_root, exist_ok=True)
gpus = max(torch.cuda.device_count(), 1)
print("GPUs:", gpus, [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())], flush=True)

# Split the monuments so each GPU gets about the same number of words; each keeps the export's order (Gujarat first).
jobs, load = [[] for _ in range(gpus)], [0] * gpus
for story in stories:
    i = load.index(min(load))
    jobs[i].append(story)
    load[i] += sum(len(s["say"].split()) for s in story["scenes"])
worker_file = "/kaggle/working/worker.py"
open(worker_file, "w", encoding="utf-8").write(WORKER)


def run(gpu: int) -> None:
    job_file = f"/kaggle/working/job-{gpu}.json"
    json.dump(jobs[gpu], open(job_file, "w", encoding="utf-8"), ensure_ascii=False)
    env = {**os.environ, "CUDA_VISIBLE_DEVICES": str(gpu)}
    process = subprocess.Popen([sys.executable, worker_file, str(gpu), job_file, out_root], env=env,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for line in process.stdout:
        if "Warning" not in line and "warn(" not in line:
            print(f"[GPU {gpu}] {line.rstrip()}", flush=True)
    process.wait()


threads = [threading.Thread(target=run, args=(g,)) for g in range(gpus)]
for t in threads:
    t.start()
for t in threads:
    t.join()

recorded = {}
for part in glob.glob(os.path.join(out_root, "recorded-*.json")):
    recorded.update(json.load(open(part, encoding="utf-8")))
json.dump(recorded, open(os.path.join(out_root, "recorded.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for name in ("worker.py", "job-0.json", "job-1.json"):
    if os.path.exists(f"/kaggle/working/{name}"):
        os.remove(f"/kaggle/working/{name}")
print("done:", sum(len(v) for v in recorded.values()), "scenes,",
      round(sum(s["seconds"] for v in recorded.values() for s in v) / 60, 1), "minutes of narration")
