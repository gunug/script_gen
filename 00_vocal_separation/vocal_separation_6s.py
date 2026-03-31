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
MODEL_NAME = "htdemucs_6s"
SHIFTS = 5
OVERLAP = 0.25

os.makedirs(OUTPUT_DIR, exist_ok=True)

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
print(f"디바이스: {device}")
print(f"모델: {MODEL_NAME}, shifts: {SHIFTS}, overlap: {OVERLAP}\n")

# 모델 로드
model = get_model(MODEL_NAME)
model.eval()

source_names = model.sources
print(f"분리 소스: {source_names}\n")

mp3_files = [f for f in os.listdir(INPUT_DIR) if f.lower().endswith(".mp3")]
print(f"총 {len(mp3_files)}개 MP3 파일 발견\n")

for filename in mp3_files:
    input_path = os.path.join(INPUT_DIR, filename)
    name = os.path.splitext(filename)[0]

    # 이미 분리된 파일은 스킵 (첫 번째 소스로 확인)
    first_out = os.path.join(OUTPUT_DIR, f"{name}_6s_{source_names[0]}.wav")
    if os.path.exists(first_out):
        print(f"스킵 (이미 존재): {filename}")
        continue

    print(f"처리 중: {filename}")

    # MP3 -> WAV 변환 후 로드
    tmp_wav = os.path.join(tempfile.gettempdir(), "demucs_6s_tmp.wav")
    subprocess.run(["ffmpeg", "-y", "-i", input_path, tmp_wav],
                   capture_output=True, text=True)
    data, sr = sf.read(tmp_wav)
    wav = torch.tensor(data.T, dtype=torch.float32)
    if wav.dim() == 1:
        wav = wav.unsqueeze(0)
    wav = convert_audio(wav, sr, model.samplerate, model.audio_channels)

    # 분리
    ref = wav.mean(0)
    mean = ref.mean()
    std = ref.std()
    normalized = (wav - mean) / std

    sources = apply_model(
        model,
        normalized[None].to(device),
        shifts=SHIFTS,
        split=True,
        overlap=OVERLAP,
        progress=True,
    )[0].cpu()

    sources = sources * std + mean

    # 각 소스 저장
    for i, src_name in enumerate(source_names):
        src = sources[i]
        mx = src.abs().max()
        if mx > 1.0:
            src = src / mx

        out_path = os.path.join(OUTPUT_DIR, f"{name}_6s_{src_name}.wav")
        sf.write(out_path, src.numpy().T, model.samplerate, subtype="FLOAT")
        print(f"  -> result/{name}_6s_{src_name}.wav")

    print()

print("모든 6s 분리 완료")
