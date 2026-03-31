"""
두 모델(ft, 6s)의 WhisperX 결과를 합쳐서 최적의 플랫리스트 생성.
같은 단어 → score 높은 쪽 채택, 한쪽에서만 감지 → 그대로 채택.
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
RESULT_DIR = os.path.join(SCRIPT_DIR, "..", "01_make_srt", "result")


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


def merge(ft_path, s6_path, out_path):
    with open(ft_path, "r", encoding="utf-8") as f:
        ft = json.load(f)
    with open(s6_path, "r", encoding="utf-8") as f:
        s6 = json.load(f)

    ft_tokens = [w["char"].lower() for w in ft]
    s6_tokens = [w["char"].lower() for w in s6]

    alignment = needleman_wunsch(ft_tokens, s6_tokens)

    # 1단계: 단어별 최선 후보 선택
    candidates = []
    stats = {"ft_win": 0, "s6_win": 0, "ft_only": 0, "s6_only": 0, "draw": 0}

    for fi, si in alignment:
        if fi is not None and si is not None:
            fw = ft[fi]
            sw = s6[si]
            fs = fw.get("score", 0) or 0
            ss = sw.get("score", 0) or 0

            if ft_tokens[fi] == s6_tokens[si]:
                if fs >= ss:
                    candidates.append(("ft", fw, sw))
                    stats["ft_win" if fs > ss + 0.05 else "draw"] += 1
                else:
                    candidates.append(("s6", sw, fw))
                    stats["s6_win"] += 1
            else:
                if fs >= ss:
                    candidates.append(("ft", fw, None))
                    stats["ft_win"] += 1
                else:
                    candidates.append(("s6", sw, None))
                    stats["s6_win"] += 1
        elif fi is not None:
            candidates.append(("ft", ft[fi], None))
            stats["ft_only"] += 1
        else:
            candidates.append(("s6", s6[si], None))
            stats["s6_only"] += 1

    # 2단계: 시간 역전 해소 — 역전 항목 제거
    merged = [c[1] for c in candidates]
    # 시간순이 아닌 항목을 제거
    cleaned = [merged[0]]
    for i in range(1, len(merged)):
        if merged[i]["start"] >= cleaned[-1]["start"]:
            cleaned.append(merged[i])
        # 역전이면 건너뜀 (오인식 가능성 높음)
    merged = cleaned

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(merged, f, ensure_ascii=False, indent=2)

    return merged, stats


# 합칠 파일 목록
pairs = []
for f in os.listdir(RESULT_DIR):
    if f.endswith("_6s.json"):
        name = f.replace("_6s.json", "")
        ft_path = os.path.join(RESULT_DIR, f"{name}.json")
        s6_path = os.path.join(RESULT_DIR, f)
        if os.path.exists(ft_path):
            pairs.append((name, ft_path, s6_path))

for name, ft_path, s6_path in sorted(pairs):
    out_path = os.path.join(RESULT_DIR, f"{name}_merged.json")
    merged, stats = merge(ft_path, s6_path, out_path)
    print(f"[{name}] {len(merged)}개 단어")
    print(f"  ft 채택: {stats['ft_win']}, 6s 채택: {stats['s6_win']}, "
          f"ft만: {stats['ft_only']}, 6s만: {stats['s6_only']}, 동점: {stats['draw']}")
    print(f"  -> {name}_merged.json\n")
