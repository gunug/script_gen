import json, sys, re, os
import pykakasi

sys.stdout.reconfigure(encoding='utf-8')

WHISPER_DIR = 'g:/project/script_gen/01_make_srt/result'
MP3_DIR = 'g:/project/script_gen/mp3'

SONG_LANG = {
    '20_Rearview': 'ja',
    '21_Last_Order': 'ja',
}

kks = pykakasi.kakasi()

def to_hiragana(char):
    """문자를 히라가나로 변환"""
    result = kks.convert(char)
    if result:
        return result[0]['hira']
    return char

def clean(text):
    return text.replace(' ', '').replace('\u3000', '')

def tokenize(line, lang):
    return list(clean(line))

def parse_lyrics(md_path):
    lines = []
    in_lyrics = False
    with open(md_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.rstrip()
            if line.startswith('## Lyrics'):
                in_lyrics = True
                continue
            if not in_lyrics:
                continue
            if line.startswith('##'):
                break
            if re.match(r'^\[.*\]$', line.strip()):
                continue
            if line.strip() == '':
                continue
            lines.append(line.strip())
    return lines

def nw(seq1, seq2):
    n, m = len(seq1), len(seq2)
    dp = [[0]*(m+1) for _ in range(n+1)]
    for i in range(n+1): dp[i][0] = i * -1
    for j in range(m+1): dp[0][j] = j * -1
    for i in range(1, n+1):
        for j in range(1, m+1):
            s = 2 if seq1[i-1] == seq2[j-1] else -1
            dp[i][j] = max(dp[i-1][j-1]+s, dp[i-1][j]-1, dp[i][j-1]-1)
    alignment = []
    i, j = n, m
    while i > 0 or j > 0:
        if i > 0 and j > 0:
            s = 2 if seq1[i-1] == seq2[j-1] else -1
            if dp[i][j] == dp[i-1][j-1] + s:
                alignment.append((i-1, j-1))
                i -= 1; j -= 1; continue
        if i > 0 and dp[i][j] == dp[i-1][j] - 1:
            alignment.append((i-1, None))
            i -= 1
        else:
            alignment.append((None, j-1))
            j -= 1
    alignment.reverse()
    return alignment

bins = [(0.7, 0.8), (0.8, 0.9), (0.9, 1.01)]

# 원본 비교
orig_correct = {b: 0 for b in bins}
orig_wrong = {b: 0 for b in bins}
orig_total = {b: 0 for b in bins}

# 히라가나 비교
hira_correct = {b: 0 for b in bins}
hira_wrong = {b: 0 for b in bins}
hira_total = {b: 0 for b in bins}

# 개선 샘플
improved_samples = []
still_wrong_samples = []

for md_file in os.listdir(MP3_DIR):
    if not md_file.endswith('.md'):
        continue
    name = os.path.splitext(md_file)[0]
    lang = SONG_LANG.get(name)
    if lang is None:
        continue

    lyrics_lines = parse_lyrics(os.path.join(MP3_DIR, md_file))
    lyrics_tokens = []
    for line in lyrics_lines:
        lyrics_tokens.extend(tokenize(line, lang))

    # 히라가나 변환
    lyrics_hira = [to_hiragana(t) for t in lyrics_tokens]

    for suffix in ['_v1_merged.json', '_v2_merged.json']:
        json_path = os.path.join(WHISPER_DIR, name + suffix)
        if not os.path.exists(json_path):
            continue
        with open(json_path, 'r', encoding='utf-8') as f:
            words = json.load(f)

        w_tokens = [w['char'] for w in words]
        w_scores = [w.get('score', 0) or 0 for w in words]
        w_hira = [to_hiragana(t) for t in w_tokens]

        alignment = nw(lyrics_tokens, w_tokens)

        for li, wi in alignment:
            if wi is None:
                continue
            score = w_scores[wi]

            for lo, hi in bins:
                if lo <= score < hi:
                    orig_total[(lo, hi)] += 1
                    hira_total[(lo, hi)] += 1

                    orig_match = (li is not None and lyrics_tokens[li] == w_tokens[wi])
                    hira_match = (li is not None and lyrics_hira[li] == w_hira[wi])

                    if orig_match:
                        orig_correct[(lo, hi)] += 1
                    else:
                        orig_wrong[(lo, hi)] += 1

                    if hira_match:
                        hira_correct[(lo, hi)] += 1
                    else:
                        hira_wrong[(lo, hi)] += 1

                    # 개선된 케이스
                    if not orig_match and hira_match and li is not None:
                        improved_samples.append((
                            name + suffix.replace('.json',''),
                            lyrics_tokens[li], w_tokens[wi],
                            lyrics_hira[li], w_hira[wi],
                            score
                        ))
                    # 히라가나로도 안 되는 케이스
                    if not orig_match and not hira_match and li is not None and score >= 0.7:
                        still_wrong_samples.append((
                            name + suffix.replace('.json',''),
                            lyrics_tokens[li], w_tokens[wi],
                            lyrics_hira[li], w_hira[wi],
                            score
                        ))
                    break

print("=== 0.7~1.0 구간 원본 vs 히라가나 비교 ===")
print()
print("  score 구간     총    원본정답  원본률    히라정답  히라률    개선")
print("  " + "-" * 70)
for lo, hi in bins:
    t = orig_total[(lo, hi)]
    oc = orig_correct[(lo, hi)]
    hc = hira_correct[(lo, hi)]
    o_rate = f"{oc*100/t:.1f}%" if t > 0 else "N/A"
    h_rate = f"{hc*100/t:.1f}%" if t > 0 else "N/A"
    diff = hc - oc
    print(f"  {lo:.1f}~{hi:.1f}  {t:6d}   {oc:6d}  {o_rate:>6}    {hc:6d}  {h_rate:>6}   +{diff}")

t_all = sum(orig_total.values())
oc_all = sum(orig_correct.values())
hc_all = sum(hira_correct.values())
print(f"  전체    {t_all:6d}   {oc_all:6d}  {oc_all*100/t_all:.1f}%    {hc_all:6d}  {hc_all*100/t_all:.1f}%   +{hc_all-oc_all}")

print(f"\n\n=== 히라가나 변환으로 개선된 샘플 ({len(improved_samples)}개) ===")
for song, orig_l, orig_w, hira_l, hira_w, score in sorted(improved_samples, key=lambda x: -x[5]):
    print(f"  {score:.3f}  {orig_l}→{orig_w} (원본 불일치) → {hira_l}={hira_w} (히라가나 일치)  [{song}]")

print(f"\n\n=== 히라가나로도 해결 안 되는 오답 (상위 15개) ===")
still_wrong_samples.sort(key=lambda x: -x[5])
for song, orig_l, orig_w, hira_l, hira_w, score in still_wrong_samples[:15]:
    print(f"  {score:.3f}  {orig_l}({hira_l}) vs {orig_w}({hira_w})  [{song}]")
