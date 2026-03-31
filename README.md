# script_gen - AI 기반 음악 자막 생성 파이프라인

MP3 음악 파일과 가사 원본(md)을 입력받아, 보컬 분리 → 음성 인식 → 가사 정렬 → 다국어 자막(SRT)을 자동 생성하는 파이프라인.

## 파이프라인 개요

```
mp3/곡명.mp3 + mp3/곡명.md (가사 원본)
         │
    ┌────▼────┐
    │ 00단계  │  보컬 분리 (htdemucs_ft + htdemucs_6s)
    └────┬────┘
         │  *_vocals.wav (2개 모델)
    ┌────▼────┐
    │ 01단계  │  WhisperX 음성인식 → 플랫리스트(JSON)
    └────┬────┘
         │  *_merged.json (2모델 병합)
    ┌────▼────┐
    │ 02단계  │  가사 정렬 → SRT 생성
    └────┬────┘
         │
    mp3/곡명_v1.srt (다국어 자막)
```

## 실행 순서

```bash
# 1. 보컬 분리 (htdemucs_ft, 2-pass)
python 00_vocal_separation/vocal_separation.py

# 2. 보컬 분리 (htdemucs_6s, 6소스)
python 00_vocal_separation/vocal_separation_6s.py

# 3. WhisperX 음성 인식 (언어 자동 감지)
python 01_make_srt/make_srt.py
python 01_make_srt/make_srt_6s.py

# 4. 2모델 결과 병합
python 02_align_lyrics/merge_models.py

# 5. 가사 정렬 + SRT 생성
python 02_align_lyrics/align_lyrics.py
```

## 폴더 구조

```
script_gen/
├── mp3/                          # 입력: MP3 + 가사 MD / 출력: SRT
│   ├── 곡명.md                   # 가사 원본 (섹션 구조 포함)
│   ├── 곡명_v1.mp3               # 음원
│   └── 곡명_v1.srt               # 최종 자막 출력
├── 00_vocal_separation/          # 보컬 분리
│   ├── vocal_separation.py       # htdemucs_ft (보컬 특화, 2-pass)
│   ├── vocal_separation_6s.py    # htdemucs_6s (6소스 분리)
│   └── result/                   # 분리된 WAV
├── 01_make_srt/                  # WhisperX 음성 인식
│   ├── make_srt.py               # ft 보컬 → JSON (언어 자동 감지)
│   ├── make_srt_6s.py            # 6s 보컬 → JSON
│   └── result/                   # 플랫리스트 JSON + SRT
├── 02_align_lyrics/              # 가사 정렬 + 자막 생성
│   ├── align_lyrics.py           # 핵심: 가사 정렬 → SRT
│   ├── merge_models.py           # ft/6s 병합
│   ├── compare_models.py         # 모델 비교 분석
│   ├── analyze_score.py          # WhisperX score 분석
│   ├── analyze_score_accuracy.py # score vs 정답률 분석
│   └── analyze_hiragana_impact.py # 히라가나 변환 효과 분석
└── plan.md                       # 설계 메모
```

## 각 단계의 원리

### 00. 보컬 분리

**목적:** MP3에서 보컬만 추출하여 WhisperX 인식률 향상

**사용 모델:**
- `htdemucs_ft` — 보컬 특화 fine-tuned 모델. 2-pass 분리 (1차 분리 → 반주에서 잔여 보컬 재추출 → 합산)
- `htdemucs_6s` — 6소스(vocals, bass, drums, guitar, piano, other) 분리. 악기 분리가 더 세밀

**설정값:**
- `shifts=5` — 시간축 이동 앙상블. 분리 오류를 평균으로 상쇄
- `overlap=0.25` — 청크 간 겹침. 경계 아티팩트 감소
- `float32` 출력 — 양자화 손실 방지

**2모델을 쓰는 이유:** 각 모델이 다른 구간에서 강점을 보임. ft는 안정적 커버, 6s는 특정 구간에서 더 깨끗한 분리. 병합 단계에서 score 비교로 최선을 선택.

### 01. WhisperX 음성 인식

**목적:** 보컬 WAV에서 문자/단어별 타임스탬프와 신뢰도(score) 추출

**핵심 설정:**
- `large-v3` 모델, 언어 자동 감지 (md 파일의 Style/가사 내용 기반)
- `vad_onset=0.1, vad_offset=0.05` — 보컬 분리 후이므로 낮은 VAD 허들
- `align` 모델로 word-level 타임스탬프 보정

**환각(hallucination) 필터:**
Whisper가 무음/간주 구간에서 "ご視聴ありがとうございました", "Thank you for watching" 등을 생성하는 문제 대응. segment 텍스트에 블랙리스트 문구가 포함되면 align 전에 제거.

**출력:** JSON 플랫리스트 — 각 문자/단어의 `{char, start, end, score}`

### 01-merge. 2모델 결과 병합

**원리:** ft와 6s의 플랫리스트를 NW(Needleman-Wunsch) 정렬로 단어 매칭 후, 같은 단어는 score가 높은 쪽 채택, 한쪽에서만 감지된 단어는 그대로 채택.

**시간 역전 해소:** 서로 다른 모델에서 채택한 결과가 시간순이 아닌 경우, 역전된 항목을 제거.

### 02. 가사 정렬 + SRT 생성

**목적:** 준비된 가사(md)를 WhisperX 타임스탬프에 정렬하여 줄 단위 SRT 생성

#### 핵심 로직 1: 언어별 분기

| 언어 | 토큰화 | 정렬 방식 |
|------|--------|-----------|
| 일본어 (ja) | 문자 단위 | 히라가나 연속 매칭 |
| 영어 (en) | 단어 단위 (공백) | NW 정렬 |
| 한국어 (ko) | 단어 단위 (공백) | NW 정렬 |

#### 핵심 로직 2: 히라가나 연속 매칭 (일본어 전용)

**문제:** 문자 단위 NW 정렬에서 `の`, `が` 같은 1문자 조사가 오인식 구간에서도 매칭되어 false anchor가 되는 문제.

**해결:**
1. 가사와 WhisperX 출력을 모두 히라가나로 변환 (pykakasi)
2. 히라가나 문자열끼리 NW 정렬
3. **연속 N글자(기본 3) 이상 일치**하는 구간만 anchor로 채택
4. 1글자 우연 일치가 anchor가 되는 것을 방지

```
가사:     となりのしーとかぜのゆびていせき
WhisperX: となりのせいかぜのゆいしみちにびん

"となりの" (4글자 연속) → anchor ✓
"の" (1글자) → anchor ✗ (3글자 미만)
```

#### 핵심 로직 3: anchor 기반 보간

anchor가 아닌 토큰의 타이밍을 결정하는 방식:

1. **다음 anchor 직전에 역산 배치** — 가사가 이어지므로 다음 보컬 시작 직전에 배치
2. **리듬 보존** — anchor 사이 토큰의 원래 타이밍이 순서 정상이면, 균등 분배 대신 상대 위치(리듬)를 보존하여 재매핑
3. **폴백** — 순서 역전이거나 범위 밖이면 균등 분배

#### 핵심 로직 4: 섹션 경계 제한

가사 md의 섹션(`[Verse 1]`, `[Chorus]` 등) 단위로 보간을 분리 수행. anchor 보간이 간주 구간을 넘어가지 않도록 방지.

#### 핵심 로직 5: 여운 보정 + 겹침 방지

- 각 행의 end가 `기대시간(문자수 × 평균토큰시간) × 1.5`보다 짧으면 늘림
- 다음 행의 start를 넘지 않도록 clamp

### WhisperX score의 의미와 한계

| score 구간 | 정답률 | 의미 |
|-----------|--------|------|
| 0.9~1.0 | 92% | 신뢰 가능하나 0.99에서도 오답 존재 |
| 0.7~0.9 | 87~95% | anchor로 사용 가능 |
| 0.5~0.7 | 77~82% | 참고만 |
| 0.5 미만 | ~72% | 불안정 |

**score는 "align이 잘 되었는가"이지, "전사가 맞는가"가 아님.** 오인식된 문자도 score 0.99가 나올 수 있음.

## 입력 파일 형식 (md)

```markdown
## Title
곡 제목

## Style
City Pop with smooth female vocal. 118 BPM...

## Lyrics
[Verse 1 - Cool breathy vocal]
三杯目のグラス 氷が鳴る
ネオンがにじんだ カウンター

[Chorus - Full arrangement]
ラストオーダー もう一杯
...
```

- `## Style`에 `Korean`, `Japanese`, `English` 키워드로 언어 감지
- `[섹션명]`으로 구조 분리 — anchor 보간의 경계로 사용
- 가사 행이 SRT의 1줄이 됨

## 자막 출력 형식

**일본어 곡 (ja):** 원문 + 한국어 + 영어
```
1
00:00:20,018 --> 00:00:25,403
三杯目のグラス 氷が鳴る
세 잔째 글라스 얼음이 울린다
Third glass, the ice clinks
```

**한국어 곡 (ko):** 원문 + 영어
```
1
00:00:23,856 --> 00:00:26,484
두 시의 횡단보도 위
On the crosswalk at 2 AM
```

**영어 곡 (en):** 원문 + 한국어
```
1
00:00:28,780 --> 00:00:32,899
Light still falls through fractured glass
빛은 여전히 갈라진 유리를 통해 떨어진다
```

## 의존성

```
torch
demucs
whisperx
soundfile
pykakasi
```

## 알려진 한계

- **WhisperX 타이밍 오류:** 리버브가 깊은 구간이나 빠른 보컬에서 타이밍이 실제와 다를 수 있음. 2모델 병합으로 완화하지만 완전 해결은 불가
- **환각:** Whisper가 무음 구간에서 "Thank you for watching" 등을 생성. 블랙리스트 필터로 대응하지만 새로운 패턴은 수동 추가 필요
- **번역:** TRANSLATIONS 딕셔너리에 수동 등록. 신규 곡 추가 시 번역도 함께 추가 필요
- **동일 가사 반복:** 같은 텍스트가 여러 번 나오면 (코러스 반복) NW 정렬이 혼동할 수 있음. 섹션 경계로 완화
