"""Second opinion on the movie transcripts: two speech models that share nothing with the first one (docs/re/movies.md).

    PY tools/listen.py cues [NAME ...]                 every subtitle's window: ear, voice variant, what it says
    PY tools/listen.py window NAME START END           one stretch of a movie, seconds
    PY tools/listen.py score NAME START END TEXT ...   which wording fits the sound best (log-likelihood, higher wins)

"ears": anime-whisper (acted Japanese) and reazon wav2vec2 (letters straight from the sound, no language-model guessing).
Each hears the movie's track as it is and with music and effects removed by demucs.
PY: a Python with torch, torchaudio, transformers, scipy and demucs. Input: work/fmv/NAME.wav, made with ffmpeg from the .STR.
"""
import json
import sys
from pathlib import Path

import numpy as np
import torch
import torchaudio.functional as AF
from scipy.io import wavfile

ROOT = Path(__file__).resolve().parents[1]
FMV = ROOT / "work/fmv"
RATE, PAD = 16000, 0.35  # seconds of sound kept on both sides of a cue
DEVICE, TYPE = ("cuda", torch.float16) if torch.cuda.is_available() else ("cpu", torch.float32)


def vocals(name, rate, stereo):
    """The track's voice stem, kept in work/fmv/NAME.voice.npy."""
    path = FMV / f"{name}.voice.npy"
    if not path.exists():
        from demucs.apply import apply_model
        from demucs.pretrained import get_model
        model = get_model("htdemucs").eval()
        x = AF.resample(torch.from_numpy(stereo.T.copy()), rate, model.samplerate)
        mean, std = x.mean(), x.std() + 1e-8
        with torch.no_grad():
            stem = apply_model(model, ((x - mean) / std)[None], shifts=0, device=DEVICE)[0].cpu()
            stem = stem[model.sources.index("vocals")] * std + mean
        np.save(path, AF.resample(stem, model.samplerate, RATE).mean(0).numpy())
    return np.load(path)


def tracks(name):
    rate, pcm = wavfile.read(FMV / f"{name}.wav")
    pcm = (pcm / 32768).astype(np.float32)
    stereo = pcm if pcm.ndim == 2 else np.stack([pcm, pcm], 1)
    return {"track": AF.resample(torch.from_numpy(stereo.mean(1)), rate, RATE).numpy(), "voice": vocals(name, rate, stereo)}


class Whisper:
    def __init__(self):
        from transformers import WhisperForConditionalGeneration, WhisperProcessor
        self.p = WhisperProcessor.from_pretrained("litagin/anime-whisper", language="ja", task="transcribe")
        self.m = WhisperForConditionalGeneration.from_pretrained("litagin/anime-whisper", torch_dtype=TYPE).eval().to(DEVICE)

    def features(self, x):
        return self.p(x, sampling_rate=RATE, return_tensors="pt").input_features.to(DEVICE, TYPE)

    @torch.no_grad()
    def hear(self, x):
        ids = self.m.generate(self.features(x), language="ja", task="transcribe", no_repeat_ngram_size=5, max_new_tokens=120)
        return self.p.batch_decode(ids, skip_special_tokens=True)[0].strip()

    @torch.no_grad()
    def score(self, x, text):
        ids = torch.tensor([self.p.tokenizer(text).input_ids], device=DEVICE)
        logp = self.m(self.features(x), decoder_input_ids=ids[:, :-1]).logits.float().log_softmax(-1)[0]
        return logp[torch.arange(len(logp)), ids[0, 1:]][3:].sum().item()  # after the language, task and timing marks


class Letters:
    def __init__(self):
        from transformers import AutoProcessor, Wav2Vec2ForCTC
        self.p = AutoProcessor.from_pretrained("reazon-research/japanese-wav2vec2-large-rs35kh")
        self.m = Wav2Vec2ForCTC.from_pretrained("reazon-research/japanese-wav2vec2-large-rs35kh").eval().to(DEVICE)

    @torch.no_grad()
    def logits(self, x):
        x = np.pad(x, RATE // 2)  # the model card asks for half a second of silence around short audio
        return self.m(self.p(x, sampling_rate=RATE, return_tensors="pt").input_values.to(DEVICE)).logits.cpu()

    def hear(self, x):
        return self.p.batch_decode(self.logits(x).argmax(-1))[0].replace("<unk>", "").strip()  # <unk>, id 0, is the blank

    def score(self, x, text):
        logp = self.logits(x).log_softmax(-1).transpose(0, 1)
        ids = torch.tensor([self.p.tokenizer(text).input_ids])
        return -torch.nn.functional.ctc_loss(logp, ids, torch.tensor([len(logp)]), torch.tensor([ids.shape[1]]),
                                             blank=0, reduction="sum").item()


def main(mode, args):
    ears = {"whisper": Whisper(), "letters": Letters()}
    if mode == "cues":
        for name in args or sorted(p.stem for p in (ROOT / "script/movie").glob("*.json")):
            heard = tracks(name)
            for e in json.loads((ROOT / f"script/movie/{name}.json").read_text("utf-8"))["entries"]:
                print(f"{e['id']} {e['start']}-{e['end']} {e.get('speaker')}: {e['jp']}")
                show(ears, heard, e["start"] - PAD, e["end"] + PAD)
        return
    name, start, end, *texts = args
    heard = tracks(name)
    if mode == "window":
        show(ears, heard, float(start), float(end))
    for t in texts:
        print(t, *(f"{ear}/{v} {m.score(cut(x, float(start), float(end)), t):.1f}" for ear, m in ears.items()
                   for v, x in heard.items()), sep="\t")


def cut(x, start, end):
    return x[max(0, int(start * RATE)):int(end * RATE)]


def show(ears, heard, start, end):
    for ear, m in ears.items():
        for v, x in heard.items():
            print(f"    {ear}/{v}: {m.hear(cut(x, start, end))}", flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2 or sys.argv[1] not in ("cues", "window", "score"):
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2:])
