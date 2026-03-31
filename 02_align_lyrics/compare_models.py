import json, sys
sys.stdout.reconfigure(encoding='utf-8')

with open('g:/project/script_gen/01_make_srt/result/30_Drowned_Altar_v2.json', 'r') as f:
    ft = json.load(f)
with open('g:/project/script_gen/01_make_srt/result/30_Drowned_Altar_v2_6s.json', 'r') as f:
    s6 = json.load(f)

ft_words = [(w['char'].lower(), w['start'], w['end'], w.get('score',0) or 0) for w in ft]
s6_words = [(w['char'].lower(), w['start'], w['end'], w.get('score',0) or 0) for w in s6]

print(f"ft: {len(ft_words)}개 단어, 6s: {len(s6_words)}개 단어")
print()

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

ft_tokens = [w[0] for w in ft_words]
s6_tokens = [w[0] for w in s6_words]
alignment = nw(ft_tokens, s6_tokens)

header = f"  {'#':>4} {'ft_word':>12} {'ft_sc':>6} {'ft_t':>7} | {'6s_word':>12} {'6s_sc':>6} {'6s_t':>7} | {'win':>4} note"
print(header)
print("  " + "─" * 95)

ft_only = []
s6_only = []
ft_better = []
s6_better = []

for fi, si in alignment:
    if fi is not None and si is not None:
        fw = ft_words[fi]
        sw = s6_words[si]

        if fw[0] == sw[0]:
            time_diff = abs(fw[1] - sw[1])
            score_diff = fw[3] - sw[3]
            note = f"시간차 {time_diff:.1f}초!" if time_diff > 3 else ""

            if abs(score_diff) < 0.05:
                winner = "draw"
            elif score_diff > 0:
                winner = "ft"
                ft_better.append((fw[0], fw[3], sw[3], fw[1], sw[1]))
            else:
                winner = "6s"
                s6_better.append((fw[0], fw[3], sw[3], fw[1], sw[1]))

            if time_diff > 3 or abs(score_diff) > 0.15:
                print(f"  {fi:4d} {fw[0]:>12} {fw[3]:6.3f} {fw[1]:7.1f} | {sw[0]:>12} {sw[3]:6.3f} {sw[1]:7.1f} | {winner:>4} {note}")
        else:
            print(f"  {fi:4d} {fw[0]:>12} {fw[3]:6.3f} {fw[1]:7.1f} | {sw[0]:>12} {sw[3]:6.3f} {sw[1]:7.1f} | mis")
    elif fi is not None:
        fw = ft_words[fi]
        ft_only.append(fw)
        print(f"  {fi:4d} {fw[0]:>12} {fw[3]:6.3f} {fw[1]:7.1f} | {'---':>12} {'':>6} {'':>7} | ft만")
    else:
        sw = s6_words[si]
        s6_only.append(sw)
        print(f"  {'':>4} {'---':>12} {'':>6} {'':>7} | {sw[0]:>12} {sw[3]:6.3f} {sw[1]:7.1f} | 6s만")

print()
print("=== 요약 ===")
print(f"ft에서만 감지: {len(ft_only)}개 - {[w[0] for w in ft_only]}")
print(f"6s에서만 감지: {len(s6_only)}개 - {[w[0] for w in s6_only]}")
print(f"ft score 우세: {len(ft_better)}개")
print(f"6s score 우세: {len(s6_better)}개")
print()

if ft_better:
    print("ft가 우세한 단어 (score 차이 큰 순, 상위 10개):")
    for w, fs, ss, ft_t, s6_t in sorted(ft_better, key=lambda x: x[1]-x[2], reverse=True)[:10]:
        td = abs(ft_t - s6_t)
        flag = " <<<" if td > 3 else ""
        print(f"  {w:>15} ft={fs:.3f} 6s={ss:.3f} (차이+{fs-ss:.3f}) ft@{ft_t:.1f} 6s@{s6_t:.1f}{flag}")

print()
if s6_better:
    print("6s가 우세한 단어 (score 차이 큰 순, 상위 10개):")
    for w, fs, ss, ft_t, s6_t in sorted(s6_better, key=lambda x: x[2]-x[1], reverse=True)[:10]:
        td = abs(ft_t - s6_t)
        flag = " <<<" if td > 3 else ""
        print(f"  {w:>15} ft={fs:.3f} 6s={ss:.3f} (차이+{ss-fs:.3f}) ft@{ft_t:.1f} 6s@{s6_t:.1f}{flag}")
