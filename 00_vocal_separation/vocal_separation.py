import os
import subprocess
import tempfile
import torch
import soundfile as sf
from demucs.pretrained import get_model
from demucs.apply import apply_model
from demucs.audio import convert_audio

# 설정
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
INPUT_DIR = os.path.join(SCRIPT_DIR, "..", "mp3")
OUTPUT_DIR = os.path.join(SCRIPT_DIR, "result")
MODEL_NAME = "htdemucs_ft"
SHIFTS = 5
OVERLAP = 0.25

os.makedirs(OUTPUT_DIR, exist_ok=True)

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
print(f"디바이스: {device}")
print(f"모델: {MODEL_NAME}, shifts: {SHIFTS}, overlap: {OVERLAP}")
print(f"2-pass 분리 활성화\n")

# 모델 로드
model = get_model(MODEL_NAME)
model.eval()

mp3_files = [f for f in os.listdir(INPUT_DIR) if f.lower().endswith(".mp3")]
print(f"총 {len(mp3_files)}개 MP3 파일 발견\n")


def separate(wav_tensor, shifts):
    """모델로 분리 후 보컬/반주 텐서 반환"""
    ref = wav_tensor.mean(0)
    mean = ref.mean()
    std = ref.std()
    normalized = (wav_tensor - mean) / std

    sources = apply_model(
        model,
        normalized[None].to(device),
        shifts=shifts,
        split=True,
        overlap=OVERLAP,
        progress=True,
    )[0].cpu()

    sources = sources * std + mean

    source_names = model.sources
    vocals_idx = source_names.index("vocals")
    vocals = sources[vocals_idx]
    no_vocals = sum(sources[i] for i in range(len(source_names)) if i != vocals_idx)
    return vocals, no_vocals


for filename in mp3_files:
    input_path = os.path.join(INPUT_DIR, filename)
    name = os.path.splitext(filename)[0]

    # 이미 분리된 파일은 스킵
    vocals_path = os.path.join(OUTPUT_DIR, f"{name}_vocals.wav")
    if os.path.exists(vocals_path):
        print(f"스킵 (이미 존재): {filename}")
        continue

    print(f"처리 중: {filename}")

    # MP3 -> WAV 변환 후 로드 (torchcodec 호환 문제 우회)
    tmp_wav = os.path.join(tempfile.gettempdir(), "demucs_tmp.wav")
    subprocess.run(["ffmpeg", "-y", "-i", input_path, tmp_wav],
                   capture_output=True, text=True)
    data, sr = sf.read(tmp_wav)
    wav = torch.tensor(data.T, dtype=torch.float32)
    if wav.dim() == 1:
        wav = wav.unsqueeze(0)
    wav = convert_audio(wav, sr, model.samplerate, model.audio_channels)

    # 1차 분리
    print("  [1차 분리]")
    vocals_1, no_vocals_1 = separate(wav, SHIFTS)

    # 2차 분리: no_vocals에서 잔여 보컬 추출
    print("  [2차 분리] no_vocals에서 잔여 보컬 추출")
    residual_vocals, clean_no_vocals = separate(no_vocals_1, SHIFTS)

    # 최종 합산
    vocals_final = vocals_1 + residual_vocals
    no_vocals_final = clean_no_vocals

    # 클리핑 방지 (rescale)
    for src in [vocals_final, no_vocals_final]:
        mx = src.abs().max()
        if mx > 1.0:
            src /= mx

    # soundfile로 저장
    vocals_path = os.path.join(OUTPUT_DIR, f"{name}_vocals.wav")
    no_vocals_path = os.path.join(OUTPUT_DIR, f"{name}_no_vocals.wav")

    sf.write(vocals_path, vocals_final.numpy().T, model.samplerate, subtype="FLOAT")
    sf.write(no_vocals_path, no_vocals_final.numpy().T, model.samplerate, subtype="FLOAT")

    print(f"  완료 -> result/{name}_vocals.wav")
    print(f"         result/{name}_no_vocals.wav\n")

print("모든 작업 완료")
