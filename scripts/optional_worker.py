"""Run in a separately provisioned Python environment, never in the main renderer."""
import json
from pathlib import Path
import sys


def index_tts(job, work):
    from indextts.infer_v2_5 import IndexTTS2
    folder = Path(job["model"])
    model = IndexTTS2(cfg_path=str(folder/"config.yaml"), model_dir=str(folder),
                      use_qwen_emo=job["strength"] > 0)
    for i, line in enumerate(job["requests"]):
        # IndexTTS takes an emotion description separately from the spoken words.
        opts = {}
        if line["emotion"] and job["strength"] > 0:
            opts.update(emo_text=line["emotion"], use_emo_text=True, emo_alpha=job["strength"])
        model.infer(spk_audio_prompt=job["reference"], text=line["text"], lang="ZH",
                    output_path=str(work/f"{i}.wav"), verbose=False, **opts)


def qwen_tts(job, work):
    import soundfile
    import torch
    from qwen_tts import Qwen3TTSModel
    cuda = torch.cuda.is_available()
    model = Qwen3TTSModel.from_pretrained(job["model"], device_map="cuda:0" if cuda else "cpu",
                                          dtype=torch.float16 if cuda else torch.float32)
    for i, line in enumerate(job["requests"]):
        directions = [job["style"], line["emotion"]]
        if line["focus"]:
            directions.append("重读“" + line["focus"] + "”")
        waves, rate = model.generate_custom_voice(text=line["text"], language="Chinese",
                    speaker=job["speaker"], instruct="，".join(s for s in directions if s))
        soundfile.write(str(work/f"{i}.wav"), waves[0], rate)


def asr(job, work):
    from faster_whisper import WhisperModel
    model = WhisperModel(job["model"], device="cpu", compute_type="int8", local_files_only=True)
    items = []
    for i in range(job["count"]):
        segments, _ = model.transcribe(str(work/f"{i}.wav"), language="zh", word_timestamps=True,
                                        condition_on_previous_text=False)
        items.append([{"word":w.word, "start":w.start, "end":w.end}
                      for segment in segments for w in segment.words or []])
    (work/"words.json").write_text(json.dumps(items,ensure_ascii=False),encoding="utf8")


if __name__ == "__main__":
    path = Path(sys.argv[1]).resolve()
    job = json.loads(path.read_text(encoding="utf8"))
    if job["engine"] != "asr":
        import torch
        import numpy as np
        import random
        torch.manual_seed(job["seed"])
        np.random.seed(job["seed"])
        random.seed(job["seed"])
    {"indextts25":index_tts, "qwen3":qwen_tts, "asr":asr}[job["engine"]](job, path.parent)
