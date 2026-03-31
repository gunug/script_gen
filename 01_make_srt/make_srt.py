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

os.makedirs(OUTPUT_DIR, exist_ok=True)


def detect_lang(md_path):
    """md 파일에서 언어 자동 감지"""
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
    """곡 이름에서 md 파일을 찾아 언어 감지"""
    # 21_Last_Order_v1 → 21_Last_Order
    base = re.sub(r"_v\d+$", "", name)
    md_path = os.path.join(MP3_DIR, f"{base}.md")
    if os.path.exists(md_path):
        return detect_lang(md_path)
    return "ja"


def format_srt_time(seconds):
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds - int(seconds)) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def is_hallucination(text):
    for phrase in HALLUCINATION_PHRASES:
        if phrase in text:
            return True
    return False


def filter_segments(segments):
    filtered = []
    removed = 0
    for seg in segments:
        text = seg.get("text", "")
        if is_hallucination(text):
            removed += 1
            print(f"    환각 제거: \"{text.strip()}\"")
        else:
            filtered.append(seg)
    if removed:
        print(f"    총 {removed}개 segment 제거")
    return filtered


def extract_words(segments):
    words = []
    for seg in segments:
        for w in seg.get("words", []):
            if "start" in w and "end" in w:
                words.append({
                    "char": w["word"].strip(),
                    "start": w["start"],
                    "end": w["end"],
                    "score": w.get("score", None),
                })
    return words


def write_srt(words, output_path):
    with open(output_path, "w", encoding="utf-8") as f:
        for i, w in enumerate(words, 1):
            start = format_srt_time(w["start"])
            end = format_srt_time(w["end"])
            f.write(f"{i}\n{start} --> {end}\n{w['char']}\n\n")


def write_json(words, output_path):
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(words, f, ensure_ascii=False, indent=2)


# vocals 파일 수집 (no_vocals 제외)
all_vocals = sorted(glob.glob(os.path.join(INPUT_DIR, "*_vocals.wav")))
vocal_files = [f for f in all_vocals if not f.endswith("_no_vocals.wav")]
print(f"총 {len(vocal_files)}개 vocals 파일 발견\n")

# 언어별로 그룹화
lang_groups = {}
for vocal_path in vocal_files:
    filename = os.path.basename(vocal_path)
    name = filename.replace("_vocals.wav", "").replace("_6s", "")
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
        name = filename.replace("_vocals.wav", "")

        json_path = os.path.join(OUTPUT_DIR, f"{name}.json")
        if os.path.exists(json_path):
            print(f"  스킵: {filename}")
            continue

        print(f"  처리 중: {filename} (lang={lang})")

        audio = whisperx.load_audio(vocal_path)
        result = model.transcribe(audio, batch_size=16, language=lang)

        result["segments"] = filter_segments(result["segments"])

        align_model, metadata = whisperx.load_align_model(language_code=lang, device=device)
        result = whisperx.align(result["segments"], align_model, metadata, audio, device, return_char_alignments=False)

        words = extract_words(result["segments"])

        srt_path = os.path.join(OUTPUT_DIR, f"{name}.srt")
        write_srt(words, srt_path)
        write_json(words, json_path)

        print(f"    완료: {len(words)}개 단어\n")

    # 모델 메모리 해제
    del model
    torch.cuda.empty_cache()

print("모든 SRT 생성 완료")
