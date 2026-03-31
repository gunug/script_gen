import json, sys, re, os
sys.stdout.reconfigure(encoding='utf-8')

WHISPER_DIR = 'g:/project/script_gen/01_make_srt/result'
MP3_DIR = 'g:/project/script_gen/mp3'

SONG_LANG = {
    '20_Rearview': 'ja',
    '21_Last_Order': 'ja',
    '30_Drowned_Altar': 'en',
}

def clean(text):
    return text.replace(' ', '').replace('\u3000', '')

def tokenize(line, lang):
    if lang == 'en':
        return line.lower().split()
    else:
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

bins = [(0, 0.1), (0.1, 0.2), (0.2, 0.3), (0.3, 0.4), (0.4, 0.5),
        (0.5, 0.6), (0.6, 0.7), (0.7, 0.8), (0.8, 0.9), (0.9, 1.01)]
correct_by_bin = {b: 0 for b in bins}
wrong_by_bin = {b: 0 for b in bins}
total_by_bin = {b: 0 for b in bins}

# 오답 샘플 수집
wrong_samples = []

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

    for suffix in ['_v1_merged.json', '_v2_merged.json']:
        json_path = os.path.join(WHISPER_DIR, name + suffix)
        if not os.path.exists(json_path):
            continue
        with open(json_path, 'r', encoding='utf-8') as f:
            words = json.load(f)

        if lang == 'en':
            w_tokens = [w['char'].lower() for w in words]
        else:
            w_tokens = [w['char'] for w in words]
        w_scores = [w.get('score', 0) or 0 for w in words]

        alignment = nw(lyrics_tokens, w_tokens)

        for li, wi in alignment:
            if wi is None:
                continue
            score = w_scores[wi]
            for lo, hi in bins:
                if lo <= score < hi:
                    total_by_bin[(lo, hi)] += 1
                    if li is not None and lyrics_tokens[li] == w_tokens[wi]:
                        correct_by_bin[(lo, hi)] += 1
                    else:
                        wrong_by_bin[(lo, hi)] += 1
                        if score >= 0.7:
                            wrong_samples.append((
                                name + suffix.replace('.json',''),
                                lyrics_tokens[li] if li is not None else '(없음)',
                                w_tokens[wi],
                                score
                            ))
                    break

print("score 구간     총    정답    오답  정답률")
print("-" * 50)
for lo, hi in bins:
    t = total_by_bin[(lo, hi)]
    c = correct_by_bin[(lo, hi)]
    w = wrong_by_bin[(lo, hi)]
    rate = f"{c*100/t:.1f}%" if t > 0 else "N/A"
    bar = "█" * (c * 30 // max(t, 1))
    print(f"  {lo:.1f}~{hi:.1f}  {t:6d} {c:6d} {w:6d}  {rate:>6}  {bar}")

total = sum(total_by_bin.values())
total_correct = sum(correct_by_bin.values())
print(f"\n  전체    {total:6d} {total_correct:6d} {total-total_correct:6d}  {total_correct*100/total:.1f}%")

print(f"\n\n=== score ≥ 0.7인데 오답인 샘플 (상위 20개) ===")
wrong_samples.sort(key=lambda x: -x[3])
for song, expected, got, score in wrong_samples[:20]:
    print(f"  {score:.3f}  정답={expected}  인식={got}  [{song}]")
