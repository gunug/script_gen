import os
import sys
import whisperx
import torch

sys.stdout.reconfigure(encoding="utf-8")

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
INPUT_DIR = os.path.join(SCRIPT_DIR, "..", "00_vocal_separation", "result")
MODEL_SIZE = "large-v3"
LANGUAGE = "ja"

device = "cuda" if torch.cuda.is_available() else "cpu"
compute_type = "float16" if device == "cuda" else "int8"

model = whisperx.load_model(
    MODEL_SIZE, device,
    compute_type=compute_type,
    language=LANGUAGE,
    vad_options={"vad_onset": 0.25, "vad_offset": 0.15},
)

# v1만 분석
vocal_path = os.path.join(INPUT_DIR, "21_Last_Order_v1_vocals.wav")
audio = whisperx.load_audio(vocal_path)
result = model.transcribe(audio, batch_size=16, language=LANGUAGE)

align_model, metadata = whisperx.load_align_model(language_code=LANGUAGE, device=device)
result = whisperx.align(result["segments"], align_model, metadata, audio, device, return_char_alignments=False)

# 정답 가사 (md에서 추출한 것)
correct_lyrics = [
    "三杯目のグラス氷が鳴る",
    "ネオンがにじんだカウンター",
    "隣のスツール空いたまま",
    "バーテンダーだけが聞いている",
    "氷の音だけが相槌",
    "待ってた人は来ないと知ってる",
    "ラストオーダーもう一杯",
    "誰も来ないなら私の夜",
    "空いたスツールに乾杯しよう",
    "一人の時間も悪くない",
    "レコードが回るジャズの夜",
    "バーテンダーの手グラス磨く",
    "あの日の約束忘れたふり",
    "カウンターの端私の席",
    "グラスの底に街が映る",
    "このまま朝までいてもいいかな",
    "ラストオーダーもう一杯",
    "誰も来ないなら私の夜",
    "空いたスツールに乾杯しよう",
    "一人の時間も悪くない",
    "ラストオーダー聞かれて笑う",
    "もう一杯今度は自分に",
    "ラストオーダーもう一杯",
    "誰も来なくても私の夜",
    "空いたスツールに乾杯しよう",
    "この夜は静かに私のもの",
]
correct_flat = "".join(correct_lyrics)

# word별 score 출력
print("=" * 80)
print(f"{'#':>4} {'문자':>4} {'start':>8} {'end':>8} {'dur':>6} {'score':>6} {'정답':>4}")
print("=" * 80)

words = []
for seg in result["segments"]:
    for w in seg.get("words", []):
        if "start" in w and "end" in w:
            words.append(w)

# score 분포 통계
scores = [w.get("score", None) for w in words]
valid_scores = [s for s in scores if s is not None]

correct_idx = 0
for i, w in enumerate(words):
    char = w["word"].strip()
    start = w["start"]
    end = w["end"]
    dur = end - start
    score = w.get("score", None)
    score_str = f"{score:.3f}" if score is not None else "  N/A"

    # 정답 가사와 비교
    if correct_idx < len(correct_flat) and char == correct_flat[correct_idx]:
        match = "○"
        correct_idx += 1
    else:
        match = "✗"

    print(f"{i+1:4d} {char:>4} {start:8.3f} {end:8.3f} {dur:6.3f} {score_str:>6} {match:>4}")

print("=" * 80)
print(f"\n총 {len(words)}개 문자")
if valid_scores:
    print(f"score 있음: {len(valid_scores)}개, 없음: {len(scores)-len(valid_scores)}개")
    print(f"score 범위: {min(valid_scores):.3f} ~ {max(valid_scores):.3f}")
    print(f"score 평균: {sum(valid_scores)/len(valid_scores):.3f}")

    # score 구간별 분포
    bins = [(0, 0.3, "낮음"), (0.3, 0.6, "중간"), (0.6, 0.8, "높음"), (0.8, 1.01, "매우높음")]
    print("\nscore 분포:")
    for lo, hi, label in bins:
        count = sum(1 for s in valid_scores if lo <= s < hi)
        print(f"  {label:>6} ({lo:.1f}~{hi:.1f}): {count}개 ({count*100//len(valid_scores)}%)")
