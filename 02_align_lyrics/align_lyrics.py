import os
import re
import sys
import json
import pykakasi

sys.stdout.reconfigure(encoding="utf-8")

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
MP3_DIR = os.path.join(SCRIPT_DIR, "..", "mp3")
WHISPER_DIR = os.path.join(SCRIPT_DIR, "..", "01_make_srt", "result")

ANCHOR_THRESHOLD = 0.7  # 이 이상이면 anchor
MIN_CONSECUTIVE = 3     # 히라가나 연속 일치 최소 길이

# pykakasi 초기화
_kks = pykakasi.kakasi()

def to_hiragana_seq(chars):
    """문자 리스트를 히라가나 문자열 리스트로 변환. 각 원본 문자에 대응하는 히라가나와 인덱스 매핑 반환."""
    hira_chars = []   # (히라가나 문자, 원본 인덱스)
    for i, ch in enumerate(chars):
        result = _kks.convert(ch)
        hira = "".join(x["hira"] for x in result)
        for h in hira:
            hira_chars.append((h, i))
    return hira_chars

def detect_lang(md_path):
    """md 파일의 Style/Lyrics에서 언어를 자동 감지"""
    with open(md_path, "r", encoding="utf-8") as f:
        content = f.read()
    content_lower = content.lower()
    # Style에서 vocal 언어 감지
    if "korean" in content_lower or "한국" in content_lower:
        return "ko"
    if "japanese" in content_lower or "日本" in content_lower:
        return "ja"
    if "english" in content_lower:
        return "en"
    # Lyrics 내용으로 감지
    lyrics_start = content.find("## Lyrics")
    if lyrics_start >= 0:
        lyrics = content[lyrics_start:]
        # 한글 포함 여부
        if re.search(r"[가-힣]", lyrics):
            return "ko"
        # 일본어 문자 포함 여부
        if re.search(r"[\u3040-\u309F\u30A0-\u30FF\u4E00-\u9FFF]", lyrics):
            return "ja"
    return "en"

TRANSLATIONS = {
    "07_Midnight_Signal": {"en": {
        "두 시의 횡단보도 위": "On the crosswalk at 2 AM",
        "초록이 켜져도 발이 떨어지질 않아": "Even when green lights up, my feet won't move",
        "풀린 신발 끈이 젖은 아스팔트에 닿고": "Loose shoelaces touch the wet asphalt",
        "그림자만 먼저 건너가": "Only my shadow crosses first",
        "멈추라면 멈추고": "If told to stop, I stopped",
        "걸으라면 걸었을 뿐인데": "If told to walk, I just walked",
        "자정의 신호등 아래": "Under the midnight traffic light",
        "텅 빈 교차로의 한가운데": "In the middle of an empty intersection",
        "깜빡이는 노란불": "A blinking yellow light",
        "나만 서 있어 나만 서 있어": "Only I'm standing, only I'm standing",
        "주머니 속 꺼진 화면": "A dead screen in my pocket",
        "열두 글자 치다 지운 밤": "A night of typing twelve letters then erasing",
        "편의점 간판만 깨어 있어": "Only the convenience store sign is awake",
        "유리문 너머 빈 의자 세 개": "Three empty chairs beyond the glass door",
        "정해진 대로 살았고": "I lived as I was told",
        "어긋난 적 없다고 믿었을 뿐인데": "I just believed I never went astray",
        "초록이어도 빨강이어도": "Whether it's green or red",
        "걸어가는 건 나여야 하는데": "It should be me who walks",
        "자정의 신호등이 꺼져": "The midnight traffic light goes out",
        "텅 빈 교차로가 열려": "The empty intersection opens up",
        "깜빡이던 노란불도 없이": "Without even the blinking yellow",
        "나는 걸어가 처음으로 걸어가": "I walk, for the first time I walk",
    }},
    "20_Rearview": {"ko": {
        "午前三時の海岸線": "새벽 세 시의 해안선",
        "ガソリンの香りだけが乗客": "휘발유 향기만이 승객",
        "消えてくネオン 一つ 二つ": "사라져가는 네온 하나 둘",
        "バックミラーに もう誰もいない": "백미러에 이제 아무도 없다",
        "窓を開ければ 夜が乗り込む": "창을 열면 밤이 올라탄다",
        "隣のシート 風の指定席": "옆자리는 바람의 지정석",
        "片道切符のドライブ": "편도 티켓의 드라이브",
        "戻れないなら 自由と呼ぼう": "돌아갈 수 없다면 자유라 부르자",
        "ミラーから目を離したら": "거울에서 눈을 떼면",
        "昨日はもう 追いかけてこない": "어제는 이제 쫓아오지 않아",
        "ラジオから流れる 二人の歌": "라디오에서 흘러나오는 둘의 노래",
        "ダイヤルに触れた指が止まる": "다이얼에 닿은 손가락이 멈춘다",
        "笑ってた夏 写真の中": "웃고 있던 여름 사진 속",
        "変えないまま このまま走る": "바꾸지 않은 채 이대로 달린다",
        "涙じゃないよ 夜風のせいだよ": "눈물이 아니야 밤바람 탓이야",
        "ハンドル握る手 少し軽くなる": "핸들 잡은 손 조금 가벼워진다",
        "水平線が白く滲む": "수평선이 하얗게 번진다",
        "ミラーを見る気は もうないよ": "거울을 볼 마음은 이제 없어",
        "戻れないから ここが始まり": "돌아갈 수 없으니 여기가 시작",
        "朝が来ても もう振り返らない": "아침이 와도 이제 돌아보지 않아",
        "昨日は静かに 遠くなる": "어제는 조용히 멀어진다",
    }, "en": {
        "午前三時の海岸線": "The coastline at 3 AM",
        "ガソリンの香りだけが乗客": "Only the scent of gasoline rides along",
        "消えてくネオン 一つ 二つ": "Fading neon, one by one",
        "バックミラーに もう誰もいない": "No one left in the rearview mirror",
        "窓を開ければ 夜が乗り込む": "Open the window, the night climbs in",
        "隣のシート 風の指定席": "Next seat, reserved for the wind",
        "片道切符のドライブ": "A one-way ticket drive",
        "戻れないなら 自由と呼ぼう": "If I can't go back, call it freedom",
        "ミラーから目を離したら": "If I look away from the mirror",
        "昨日はもう 追いかけてこない": "Yesterday won't chase me anymore",
        "ラジオから流れる 二人の歌": "A song for two from the radio",
        "ダイヤルに触れた指が止まる": "Fingers on the dial, frozen still",
        "笑ってた夏 写真の中": "That laughing summer, in a photo",
        "変えないまま このまま走る": "Without changing, I keep driving",
        "涙じゃないよ 夜風のせいだよ": "Not tears, just the night breeze",
        "ハンドル握る手 少し軽くなる": "Hands on the wheel, a little lighter",
        "水平線が白く滲む": "The horizon blurs white",
        "ミラーを見る気は もうないよ": "No desire to check the mirror",
        "戻れないから ここが始まり": "Can't go back, so here begins",
        "朝が来ても もう振り返らない": "Even when morning comes, no looking back",
        "昨日は静かに 遠くなる": "Yesterday quietly fades away",
    }},
    "21_Last_Order": {"ko": {
        "三杯目のグラス 氷が鳴る": "세 잔째 글라스 얼음이 울린다",
        "ネオンがにじんだ カウンター": "네온이 번진 카운터",
        "隣のスツール 空いたまま": "옆 스툴은 빈 채로",
        "バーテンダーだけが 聞いている": "바텐더만이 듣고 있다",
        "氷の音だけが 相槌": "얼음 소리만이 맞장구",
        "待ってた人は 来ないと知ってる": "기다리던 사람은 오지 않는다는 걸 알고 있어",
        "ラストオーダー もう一杯": "라스트 오더 한 잔 더",
        "誰も来ないなら 私の夜": "아무도 오지 않는다면 나의 밤",
        "空いたスツールに 乾杯しよう": "빈 스툴에 건배하자",
        "一人の時間も 悪くない": "혼자만의 시간도 나쁘지 않아",
        "レコードが回る ジャズの夜": "레코드가 도는 재즈의 밤",
        "バーテンダーの手 グラス磨く": "바텐더의 손 글라스를 닦는다",
        "あの日の約束 忘れたふり": "그날의 약속 잊은 척",
        "カウンターの端 私の席": "카운터 끝 나의 자리",
        "グラスの底に 街が映る": "글라스 바닥에 거리가 비친다",
        "このまま朝まで いてもいいかな": "이대로 아침까지 있어도 될까",
        "ラストオーダー 聞かれて笑う": "라스트 오더 물어봐서 웃는다",
        "もう一杯 今度は自分に": "한 잔 더 이번엔 나에게",
        "誰も来なくても 私の夜": "아무도 오지 않아도 나의 밤",
        "この夜は静かに 私のもの": "이 밤은 조용히 나의 것",
    }, "en": {
        "三杯目のグラス 氷が鳴る": "Third glass, the ice clinks",
        "ネオンがにじんだ カウンター": "Neon-blurred counter",
        "隣のスツール 空いたまま": "Next stool, still empty",
        "バーテンダーだけが 聞いている": "Only the bartender listens",
        "氷の音だけが 相槌": "Only the ice nods back",
        "待ってた人は 来ないと知ってる": "I know the one I waited for won't come",
        "ラストオーダー もう一杯": "Last order, one more glass",
        "誰も来ないなら 私の夜": "If no one's coming, it's my night",
        "空いたスツールに 乾杯しよう": "Cheers to the empty stool",
        "一人の時間も 悪くない": "Time alone isn't so bad",
        "レコードが回る ジャズの夜": "The record spins, a jazz night",
        "バーテンダーの手 グラス磨く": "Bartender's hands polishing glass",
        "あの日の約束 忘れたふり": "That day's promise, pretending to forget",
        "カウンターの端 私の席": "End of the counter, my seat",
        "グラスの底に 街が映る": "City reflects in the bottom of the glass",
        "このまま朝まで いてもいいかな": "Could I stay like this till morning",
        "ラストオーダー 聞かれて笑う": "Asked for last order, I smile",
        "もう一杯 今度は自分に": "One more, this time for myself",
        "誰も来なくても 私の夜": "Even if no one comes, it's my night",
        "この夜は静かに 私のもの": "This night is quietly mine",
    }},
    "30_Drowned_Altar": {"ko": {
        "Light still falls through fractured glass": "빛은 여전히 갈라진 유리를 통해 떨어진다",
        "Bending colors no one asked": "아무도 원하지 않은 색을 구부리며",
        "The pews are floating, wood on stone": "좌석이 떠오른다, 돌 위의 나무",
        "I'm the only breathing bone": "숨 쉬는 뼈는 나뿐",
        "And the water climbs my ribs": "물이 내 갈비뼈를 타고 오른다",
        "Every inch a prayer I give": "한 치 한 치가 내가 바치는 기도",
        "Let the cathedral drown": "성당을 잠기게 하라",
        "Let the bells rot underground": "종을 땅속에서 썩게 하라",
        "I held my breath for holy ground": "나는 성스러운 땅을 위해 숨을 참았다",
        "Now my lungs are caving down": "이제 내 폐가 무너져 내린다",
        "Organ pipes are bleeding air": "오르간 파이프가 공기를 흘린다",
        "Rust is crawling up the stairs": "녹이 계단을 기어오른다",
        "The ceiling fresco turns to mud": "천장 프레스코가 진흙으로 변한다",
        "Devotion chokes on rising flood": "헌신이 차오르는 홍수에 질식한다",
        "And the waterline has teeth": "수위선에 이빨이 있다",
        "Chewing through what I believed": "내가 믿었던 것을 씹어 삼키며",
        "Forty feet below the bells": "종 아래 40피트",
        "Nothing rang but my own pulse": "울린 건 내 맥박뿐",
        "Staying isn't faith — it's weight": "머무는 건 믿음이 아니라 무게다",
        "Sinking dressed in someone's saint": "누군가의 성인 옷을 입고 가라앉는다",
        "Let these walls become the sound": "이 벽들이 소리가 되게 하라",
        "I broke the surface, swallowed sky": "수면을 깨고 하늘을 삼켰다",
        "The altar sleeps — and so do I": "제단이 잠든다 — 나도 그렇다",
    }},
}


def parse_sections(md_path):
    """md 파일에서 섹션별 가사 추출. 반환: [(section_name, [lines]), ...]"""
    sections = []
    current_section = None
    current_lines = []
    in_lyrics = False
    with open(md_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.rstrip()
            if line.startswith("## Lyrics"):
                in_lyrics = True
                continue
            if not in_lyrics:
                continue
            if line.startswith("##"):
                break
            m = re.match(r"^\[(.+)\]$", line.strip())
            if m:
                if current_section and current_lines:
                    sections.append((current_section, current_lines))
                current_section = m.group(1)
                current_lines = []
                continue
            if line.strip() == "":
                continue
            if current_section:
                current_lines.append(line.strip())
    if current_section and current_lines:
        sections.append((current_section, current_lines))
    return sections


def clean(text):
    return text.replace(" ", "").replace("　", "")


def tokenize(line, lang):
    """언어에 따라 토큰화. en/ko=word 단위, ja=char 단위"""
    if lang in ("en", "ko"):
        return line.lower().split()
    else:
        return list(clean(line))


def format_srt_time(seconds):
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds - int(seconds)) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def needleman_wunsch(seq1, seq2, match=2, mismatch=-1, gap=-1):
    n, m = len(seq1), len(seq2)
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        dp[i][0] = i * gap
    for j in range(m + 1):
        dp[0][j] = j * gap
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            s = match if seq1[i - 1] == seq2[j - 1] else mismatch
            dp[i][j] = max(dp[i - 1][j - 1] + s, dp[i - 1][j] + gap, dp[i][j - 1] + gap)
    alignment = []
    i, j = n, m
    while i > 0 or j > 0:
        if i > 0 and j > 0:
            s = match if seq1[i - 1] == seq2[j - 1] else mismatch
            if dp[i][j] == dp[i - 1][j - 1] + s:
                alignment.append((i - 1, j - 1))
                i -= 1
                j -= 1
                continue
        if i > 0 and dp[i][j] == dp[i - 1][j] + gap:
            alignment.append((i - 1, None))
            i -= 1
        else:
            alignment.append((None, j - 1))
            j -= 1
    alignment.reverse()
    return alignment


def find_anchors_by_hiragana(lyrics_tokens, whisper_words, min_consec=MIN_CONSECUTIVE):
    """
    히라가나 변환 후 연속 N글자 이상 일치하는 구간을 anchor로 설정.
    반환: {lyrics_idx: (start, end, score)} — anchor로 확정된 가사 토큰 인덱스
    """
    # 가사 히라가나 변환: [(hira_char, lyrics_token_idx), ...]
    lyrics_hira = to_hiragana_seq(lyrics_tokens)
    lyrics_hira_str = "".join(h for h, _ in lyrics_hira)

    # WhisperX 히라가나 변환: [(hira_char, whisper_word_idx), ...]
    w_chars = [w["char"] for w in whisper_words]
    w_hira = to_hiragana_seq(w_chars)
    w_hira_str = "".join(h for h, _ in w_hira)

    # NW 정렬 (히라가나 문자열끼리)
    alignment = needleman_wunsch(lyrics_hira_str, w_hira_str)

    # 연속 일치 구간 찾기
    runs = []  # [(start_in_alignment, length)]
    current_start = None
    current_len = 0

    for idx, (li, wi) in enumerate(alignment):
        if li is not None and wi is not None and lyrics_hira_str[li] == w_hira_str[wi]:
            if current_start is None:
                current_start = idx
                current_len = 1
            else:
                current_len += 1
        else:
            if current_start is not None and current_len >= min_consec:
                runs.append((current_start, current_len))
            current_start = None
            current_len = 0
    if current_start is not None and current_len >= min_consec:
        runs.append((current_start, current_len))

    # 연속 일치 구간의 원본 토큰 인덱스 → 타임스탬프 매핑
    anchors = {}  # lyrics_token_idx → (start, end, score)

    for run_start, run_len in runs:
        for k in range(run_start, run_start + run_len):
            li, wi = alignment[k]
            if li is None or wi is None:
                continue
            # 히라가나 인덱스 → 원본 토큰 인덱스
            _, lyrics_tok_idx = lyrics_hira[li]
            _, whisper_tok_idx = w_hira[wi]

            w = whisper_words[whisper_tok_idx]
            score = w.get("score", 0) or 0

            # 같은 lyrics 토큰에 여러 히라가나가 매핑될 수 있음 → 가장 넓은 범위
            if lyrics_tok_idx not in anchors:
                anchors[lyrics_tok_idx] = (w["start"], w["end"], score)
            else:
                prev_s, prev_e, prev_sc = anchors[lyrics_tok_idx]
                anchors[lyrics_tok_idx] = (
                    min(prev_s, w["start"]),
                    max(prev_e, w["end"]),
                    max(prev_sc, score),
                )

    return anchors


def interpolate_by_anchors(char_times, threshold, tokens=None, lang=None):
    """
    anchor(score >= threshold) 기준으로 저score 토큰의 타이밍을 보간.
    - 일본어 1문자 조사는 anchor에서 제외 (false anchor 방지)
    - 원래 타임스탬프가 순서 정상 + anchor 범위 내 → 상대 위치(리듬) 보존
    - 순서 역전 또는 범위 밖 → 다음 anchor 직전에서 역산 균등 분배
    """
    n = len(char_times)
    result = [(ct[0], ct[1]) for ct in char_times]

    def is_anchor(i):
        if char_times[i][2] < threshold or char_times[i][0] is None:
            return False
        return True

    anchors = [i for i in range(n) if is_anchor(i)]

    if not anchors:
        return result

    anchor_durs = [char_times[i][1] - char_times[i][0] for i in anchors]
    avg_dur = sum(anchor_durs) / len(anchor_durs) if anchor_durs else 0.5

    all_points = [-1] + anchors + [n]

    for p in range(len(all_points) - 1):
        left_idx = all_points[p]
        right_idx = all_points[p + 1]

        segment_indices = list(range(left_idx + 1, right_idx))
        if not segment_indices:
            continue

        count = len(segment_indices)

        # anchor 구간의 시작/끝 시간
        if right_idx < n:
            seg_end = char_times[right_idx][0]
            seg_start = seg_end - count * avg_dur
            if left_idx >= 0:
                seg_start = max(seg_start, char_times[left_idx][1])
        elif left_idx >= 0:
            seg_start = char_times[left_idx][1]
            seg_end = seg_start + count * avg_dur
        else:
            continue

        seg_dur = seg_end - seg_start

        # 원래 타임스탬프가 있는 토큰들의 순서/범위 확인
        orig_starts = []
        for idx in segment_indices:
            s = char_times[idx][0]
            orig_starts.append(s)

        has_timestamps = all(s is not None for s in orig_starts)
        if has_timestamps and count > 1:
            monotonic = all(orig_starts[i] <= orig_starts[i + 1] for i in range(count - 1))
            in_range = orig_starts[0] >= seg_start - 0.5 and orig_starts[-1] <= seg_end + 0.5
        else:
            monotonic = False
            in_range = False

        if has_timestamps and monotonic and in_range and count > 1:
            # 상대 위치(리듬) 보존
            orig_min = orig_starts[0]
            orig_max = char_times[segment_indices[-1]][1]
            orig_span = orig_max - orig_min
            if orig_span > 0:
                for j, idx in enumerate(segment_indices):
                    os = char_times[idx][0]
                    oe = char_times[idx][1]
                    # 원래 구간 내 상대 위치 → 새 구간에 매핑
                    rel_start = (os - orig_min) / orig_span
                    rel_end = (oe - orig_min) / orig_span
                    c_start = seg_start + rel_start * seg_dur
                    c_end = seg_start + rel_end * seg_dur
                    result[idx] = (c_start, c_end)
            else:
                # span이 0이면 균등 분배
                for j, idx in enumerate(segment_indices):
                    c_start = seg_start + seg_dur * j / count
                    c_end = seg_start + seg_dur * (j + 1) / count
                    result[idx] = (c_start, c_end)
        else:
            # 균등 분배 (폴백)
            for j, idx in enumerate(segment_indices):
                c_start = seg_start + seg_dur * j / count
                c_end = seg_start + seg_dur * (j + 1) / count
                result[idx] = (c_start, c_end)

    return result


# md 파일 검색
md_files = [f for f in os.listdir(MP3_DIR) if f.endswith(".md")]
print(f"가사 파일 {len(md_files)}개 발견\n")

for md_file in md_files:
    md_path = os.path.join(MP3_DIR, md_file)
    name = os.path.splitext(md_file)[0]

    sections = parse_sections(md_path)
    if not sections:
        continue

    lyrics_lines = []
    for _, lines in sections:
        lyrics_lines.extend(lines)

    lang = detect_lang(md_path)

    # 각 행이 속한 섹션의 토큰 범위 계산
    section_token_ranges = []
    offset = 0
    for _, lines in sections:
        sec_len = sum(len(tokenize(l, lang)) for l in lines)
        section_token_ranges.append((offset, offset + sec_len))
        offset += sec_len

    print(f"[{md_file}] {len(sections)}개 섹션, {len(lyrics_lines)}행, lang={lang}")
    trans = TRANSLATIONS.get(name, {})

    # merged 우선, 없으면 기본 json
    json_files = sorted(
        f for f in os.listdir(WHISPER_DIR)
        if f.startswith(name + "_v") and f.endswith("_merged.json")
    )
    if not json_files:
        json_files = sorted(
            f for f in os.listdir(WHISPER_DIR)
            if f.startswith(name + "_v") and f.endswith(".json") and "_6s" not in f and "_merged" not in f
        )

    for json_file in json_files:
        json_path = os.path.join(WHISPER_DIR, json_file)
        srt_name = os.path.splitext(json_file)[0].replace("_merged", "")

        with open(json_path, "r", encoding="utf-8") as f:
            whisper_words = json.load(f)

        w_tokens = [w["char"].lower() for w in whisper_words]
        w_starts = [w["start"] for w in whisper_words]
        w_ends = [w["end"] for w in whisper_words]
        w_scores = [w.get("score", 1.0) or 1.0 for w in whisper_words]

        # 언어별 토큰화
        lyrics_tokens = []
        for line in lyrics_lines:
            lyrics_tokens.extend(tokenize(line, lang))
        whisper_tokens = w_tokens

        print(f"\n  [{json_file}] 가사 {len(lyrics_tokens)}토큰 ↔ WhisperX {len(whisper_tokens)}토큰")

        if lang == "ja":
            # 히라가나 연속 매칭으로 anchor 찾기
            hira_anchors = find_anchors_by_hiragana(lyrics_tokens, whisper_words)

            token_times = []
            for i in range(len(lyrics_tokens)):
                if i in hira_anchors:
                    s, e, sc = hira_anchors[i]
                    token_times.append((s, e, sc))
                else:
                    token_times.append((None, None, 0.0))

            anchor_count = len(hira_anchors)
            low_count = len(lyrics_tokens) - anchor_count
            print(f"    히라가나 연속매칭 anchor: {anchor_count}개 (≥{MIN_CONSECUTIVE}글자), 보간대상: {low_count}개")
        else:
            # 영어: 기존 NW 토큰 정렬
            alignment = needleman_wunsch(lyrics_tokens, whisper_tokens)

            token_times = []
            ts_map = {}
            score_map = {}
            match_count = 0
            for li, wi in alignment:
                if li is not None and wi is not None:
                    ts_map[li] = (w_starts[wi], w_ends[wi])
                    score_map[li] = w_scores[wi]
                    if lyrics_tokens[li] == whisper_tokens[wi]:
                        match_count += 1

            for i in range(len(lyrics_tokens)):
                if i in ts_map:
                    s, e = ts_map[i]
                    sc = score_map[i]
                    token_times.append((s, e, sc))
                else:
                    token_times.append((None, None, 0.0))

            print(f"    정렬: {match_count}/{len(lyrics_tokens)} 일치 ({match_count*100//len(lyrics_tokens)}%)")

            anchor_count = sum(1 for i in range(len(token_times))
                              if token_times[i][2] >= ANCHOR_THRESHOLD and token_times[i][0] is not None)
            low_count = len(token_times) - anchor_count
            print(f"    anchor(≥{ANCHOR_THRESHOLD}): {anchor_count}개, 보간대상: {low_count}개")

        # anchor 기반 보간 (섹션별로 분리하여 수행)
        interpolated = list(token_times)
        for sec_start, sec_end in section_token_ranges:
            sec_slice = token_times[sec_start:sec_end]
            sec_tokens = lyrics_tokens[sec_start:sec_end]
            if not sec_slice:
                continue
            # 히라가나 anchor는 이미 검증됨 → threshold=0으로 전부 anchor 취급
            thresh = 0.01 if lang == "ja" else ANCHOR_THRESHOLD
            sec_interpolated = interpolate_by_anchors(sec_slice, thresh, tokens=sec_tokens, lang=lang)
            for j, (s, e) in enumerate(sec_interpolated):
                interpolated[sec_start + j] = (s, e, token_times[sec_start + j][2])

        # 행별 start/end 산출
        srt_entries = []
        token_offset = 0
        for line in lyrics_lines:
            line_tokens = tokenize(line, lang)
            line_len = len(line_tokens)
            line_starts = [interpolated[k][0] for k in range(token_offset, token_offset + line_len) if interpolated[k][0] is not None]
            line_ends = [interpolated[k][1] for k in range(token_offset, token_offset + line_len) if interpolated[k][1] is not None]

            start = min(line_starts) if line_starts else None
            end = max(line_ends) if line_ends else None

            # 행 내 anchor 비율
            line_scores = [token_times[k][2] for k in range(token_offset, token_offset + line_len) if token_times[k][0] is not None]
            avg_score = sum(line_scores) / len(line_scores) if line_scores else 0.0
            anchor_ratio = sum(1 for k in range(token_offset, token_offset + line_len)
                              if token_times[k][0] is not None) / line_len if line_len > 0 else 0

            srt_entries.append([start, end, line, avg_score, anchor_ratio])
            token_offset += line_len

        # 여운 보정: 각 행의 end가 기대시간보다 짧으면 1.5배까지 늘림
        valid_durs = [(e - s) for s, e, _, _, _ in srt_entries if s is not None and e is not None and e > s]
        avg_char_dur = sum(valid_durs) / sum(
            len(tokenize(e[2], lang)) for e in srt_entries if e[0] is not None
        ) if valid_durs else 0.4
        for i in range(len(srt_entries)):
            start, end, text, sc, ar = srt_entries[i]
            if start is None:
                continue
            char_count = len(tokenize(text, lang))
            expected = char_count * avg_char_dur
            max_end = start + expected * 1.5
            if end < max_end:
                srt_entries[i][1] = max_end

        # 겹침 방지
        for i in range(len(srt_entries) - 1):
            if srt_entries[i][0] is None or srt_entries[i + 1][0] is None:
                continue
            if srt_entries[i][1] > srt_entries[i + 1][0]:
                srt_entries[i][1] = srt_entries[i + 1][0]

        # 결과 출력
        print(f"    {'#':>4} {'score':>5} {'anc%':>5} {'start':>8} {'end':>8} {'dur':>5}  가사")
        print(f"    {'─'*75}")
        for i, (start, end, text, score, anc_r) in enumerate(srt_entries):
            if start is None:
                continue
            dur = end - start
            print(f"    {i+1:4d} {score:5.2f} {anc_r*100:4.0f}% {start:8.1f} {end:8.1f} {dur:5.1f}  {text}")

        # SRT 출력 (원문 + 번역들)
        output_path = os.path.join(MP3_DIR, f"{srt_name}.srt")
        with open(output_path, "w", encoding="utf-8") as f:
            idx = 1
            for start, end, text, _, _ in srt_entries:
                if start is None:
                    continue
                lines = [text]
                # 번역 순서: ko → en (원문 언어 제외)
                for tr_lang in ["ko", "en"]:
                    if tr_lang == lang:
                        continue
                    tr_dict = trans.get(tr_lang, {})
                    tr = tr_dict.get(text, "")
                    if tr:
                        lines.append(tr)
                subtitle = "\n".join(lines)
                f.write(f"{idx}\n{format_srt_time(start)} --> {format_srt_time(end)}\n{subtitle}\n\n")
                idx += 1

        print(f"\n    출력: mp3/{srt_name}.srt\n")

print("모든 가사 정렬 완료")
