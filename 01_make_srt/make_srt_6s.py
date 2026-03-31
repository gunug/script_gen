import os
import sys
import re
import glob
import json
import whisperx
import torch

sys.stdout.reconfigure(encoding="utf-8")

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
INPUT_DIR = os.path.join(SCRIPT_DIR, "..", "00_vocal_separation", "result")
OUTPUT_DIR = os.path.join(SCRIPT_DIR, "result")
MP3_DIR = os.path.join(SCRIPT_DIR, "..", "mp3")
MODEL_SIZE = "large-v3"

HALLUCINATION_PHRASES = [
    "ご視聴ありがとう",
    "チャンネル登録",
    "字幕は自動生成",
    "Thank you for watching",
    "Thanks for watching",
    "Subscribe to",
    "Subtitles by",
    "Amara.org",
    "시청해주셔서 감사",
    "Thank you.",
]

device = "cuda" if torch.cuda.is_available() else "cpu"
compute_type = "float16" if device == "cuda" else "int8"


def detect_lang(md_path):
    with open(md_path, "r", encoding="utf-8") as f:
        content = f.read()
    cl = content.lower()
    if "korean" in cl or "한국" in cl:
        return "ko"
    if "japanese" in cl or "日本" in cl:
        return "ja"
    if "english" in cl:
        return "en"
    lyrics_start = content.find("## Lyrics")
    if lyrics_start >= 0:
        lyrics = content[lyrics_start:]
        if re.search(r"[가-힣]", lyrics):
            return "ko"
        if re.search(r"[\u3040-\u309F\u30A0-\u30FF\u4E00-\u9FFF]", lyrics):
            return "ja"
    return "en"


def get_song_lang(name):
    base = re.sub(r"_v\d+$", "", name)
    md_path = os.path.join(MP3_DIR, f"{base}.md")
    if os.path.exists(md_path):
        return detect_lang(md_path)
    return "ja"


vocal_files = sorted(glob.glob(os.path.join(INPUT_DIR, "*_6s_vocals.wav")))
print(f"총 {len(vocal_files)}개 6s vocals 파일\n")

lang_groups = {}
for vocal_path in vocal_files:
    filename = os.path.basename(vocal_path)
    name = filename.replace("_6s_vocals.wav", "")
    lang = get_song_lang(name)
    if lang not in lang_groups:
        lang_groups[lang] = []
    lang_groups[lang].append(vocal_path)

for lang, files in sorted(lang_groups.items()):
    print(f"=== 언어: {lang} ({len(files)}개 파일) ===")

    model = whisperx.load_model(
        MODEL_SIZE, device,
        compute_type=compute_type,
        language=lang,
        vad_options={"vad_onset": 0.1, "vad_offset": 0.05},
    )

    for vocal_path in files:
        filename = os.path.basename(vocal_path)
        name = filename.replace("_6s_vocals.wav", "")

        json_path = os.path.join(OUTPUT_DIR, f"{name}_6s.json")
        if os.path.exists(json_path):
            print(f"  스킵: {filename}")
            continue

        print(f"  처리 중: {filename} (lang={lang})")

        audio = whisperx.load_audio(vocal_path)
        result = model.transcribe(audio, batch_size=16, language=lang)

        filtered = []
        for seg in result["segments"]:
            text = seg.get("text", "")
            if any(p in text for p in HALLUCINATION_PHRASES):
                print(f"    환각 제거: \"{text.strip()}\"")
            else:
                filtered.append(seg)
        result["segments"] = filtered

        align_model, metadata = whisperx.load_align_model(language_code=lang, device=device)
        result = whisperx.align(result["segments"], align_model, metadata, audio, device, return_char_alignments=False)

        words = []
        for seg in result["segments"]:
            for w in seg.get("words", []):
                if "start" in w and "end" in w:
                    words.append({
                        "char": w["word"].strip(),
                        "start": w["start"],
                        "end": w["end"],
                        "score": w.get("score", None),
                    })

        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(words, f, ensure_ascii=False, indent=2)

        print(f"    완료: {len(words)}개 단어\n")

    del model
    torch.cuda.empty_cache()

print("완료")
