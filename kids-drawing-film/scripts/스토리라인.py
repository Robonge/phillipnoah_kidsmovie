# 아이 글을 컷으로 나눈 05_대본/스토리라인.json을 검사해 사람이 볼 표로 바꾸는 스크립트. 사용법: python 도구/스토리라인.py
import json, re, sys
from pathlib import Path

작품 = Path(__file__).resolve().parent.parent
다듬기 = lambda s: re.sub(r"[\s“”\"'‘’.,!?~…]", "", s)

def 검사():
    d = json.loads((작품 / "05_대본/스토리라인.json").read_text(encoding="utf-8")); 원문 = (작품 / "00_입력/스토리.txt").read_text(encoding="utf-8-sig"); 출처말 = {"아이": "아이 글", "섞음": "아이 글 + 🟠 AI가 보탬", "보탬": "🟠 AI가 보탬"}
    컷, 제안, 뺀글 = d["컷"], d.get("제안", []), d.get("뺀글", []); 문제, 확인 = [], []; 그림 = sorted(p.stem for p in (작품 / "00_입력/그림").glob("*.png")); 자리 = 0
    if [c["번호"] for c in 컷] != list(range(1, len(컷) + 1)): 문제.append("컷 번호가 1부터 이어지지 않음")
    if [c["그림"] for c in 컷] != sorted(c["그림"] for c in 컷): 확인.append("그림 순서가 01부터 차례가 아님. 사람이 정한 순서인지 확인")
    for g in 그림:
        k = sum(c["그림"] == g for c in 컷)
        if not 1 <= k <= 4: 문제.append(f"{g}번 그림을 쓰는 컷이 {k}개(1~4개여야 함)")
    남은 = 다듬기(re.sub(r"(?m)^\s*\d{1,2}\s*[:.]", "", 원문)); 전체 = 남은                        # 쓴 글을 차례로 지우고, 남은 글을 빠진 것으로 알린다
    def 지우기(x, 부터=0):
        nonlocal 남은
        k = 남은.find(x, 부터) if x else -1
        if k < 0 and x: k = 남은.find(x)
        if k >= 0: 남은 = 남은[:k] + "|" * len(x) + 남은[k + len(x):]
        return k
    for c in 컷:
        이름 = f"컷 {c['번호']}"
        if c["그림"] not in 그림: 문제.append(f"{이름}: {c['그림']}번 그림이 없음")
        if c["출처"] not in 출처말: 문제.append(f"{이름}: 출처는 '아이', '섞음', '보탬' 가운데 하나여야 함")
        if c["출처"] == "보탬" and not c.get("사용자승인"): 문제.append(f"{이름}: 아이 글에 없는 컷을 스스로 더하지 않는다. 빼거나 '추가컷'에 제안으로 옮긴다")
        if c["출처"] != "보탬":
            x = 다듬기(c.get("원문", "")); k = 지우기(x, 자리)
            if not x or x not in 전체: 문제.append(f"{이름}: '원문'이 아이 글에 없음. 아이 글을 그대로 옮기거나 컷을 뺀다")
            elif k < 0: 확인.append(f"{이름}: 앞 컷과 같은 원문을 씀")
            elif k < 자리: 확인.append(f"{이름}: 아이 글과 순서가 다름")
            else: 자리 = k
        if len(c["글"]) > 40: 확인.append(f"{이름}: 문장이 김({len(c['글'])}자)")
    for s in 제안:
        if s["컷"] not in {c["번호"] for c in 컷}: 문제.append(f"재미 제안의 컷 {s['컷']}이 없음")
        if not 1 <= len(s["안"]) <= 2: 문제.append(f"컷 {s['컷']}: 재미 제안은 1~2개")
    for x in 뺀글:
        if 지우기(다듬기(x["글"])) < 0: 문제.append(f"뺀글이 아이 글에 없거나 이미 컷에 쓰임: {x['글']}")
    문제 += [f"아이 글이 빠짐: {x}" for x in 남은.split("|") if x]
    문장수 = max(len([x for x in re.split(r"[.?!\n]+", 원문) if 다듬기(x)]), len(그림))
    if len(컷) > 문장수: 확인.append(f"컷이 {len(컷)}개로 아이 글의 문장({문장수}개)보다 많음. 합칠 수 있는 컷은 합친다")
    이름표, 번호쓴 = d.get("인물", {}), any("인물" in c for c in 컷)                                 # C1(인물), P1(소품). 여기서 정한 번호를 끝까지 쓴다
    if 번호쓴:
        for c in 컷:
            if 모름 := [x for x in c.get("인물", []) if x not in 이름표]: 문제.append(f"컷 {c['번호']}: 맨 위 '인물'에 없는 번호 {모름}")
            if "인물" not in c or not c.get("감정"): 문제.append(f"컷 {c['번호']}: '인물'이나 '감정'이 비어 있음")
        if 안쓴 := [x for x in 이름표 if not any(x in c.get("인물", []) for c in 컷)]: 확인.append(f"어느 컷에도 나오지 않는 번호 {안쓴}")
    else: 확인.append("컷에 인물 번호(C1, C2)와 감정이 없음. 여러 인물이 나오는 작품이면 적는다")
    추가컷 = d.get("추가컷", [])
    if len(추가컷) > 2: 문제.append(f"추가 컷 제안이 {len(추가컷)}개(많아야 2개)")
    줄 = ["# 컷별 스토리라인", "", f"그림 {len(그림)}장, 컷 {len(컷)}개. 🟠는 아이 글에 없어 AI가 보탠 내용이 있는 컷이다.", "", *(["인물: " + ", ".join(f"{k} {v}" for k, v in 이름표.items()), ""] if 번호쓴 else []), "| 그림 | 컷 | 스토리라인 |" + (" 나오는 인물 | 보이는 감정 |" if 번호쓴 else "") + " 어디서 왔나 |", "|---|---|---|---|" + ("---|---|" if 번호쓴 else "")]
    줄 += [f"| {c['그림']} | {c['번호']} | {c['글']} |" + (f" {', '.join(c.get('인물', []))} | {c.get('감정', '')} |" if 번호쓴 else "") + f" {출처말.get(c['출처'], '?')} |" for c in 컷]
    if 제안: 줄 += ["", "## 재미 제안 (고른 것만 넣는다)", "", *[f"- {s['컷']}번 컷: " + " / ".join(f"{m} {a}" for m, a in zip("㉮㉯", s["안"])) for s in 제안]]
    if 추가컷: 줄 += ["", "## 추가 컷 제안 (고르지 않으면 넣지 않는다)", "", *[f"- {x['앞컷']}번 컷 뒤: {x['글']} ({x['까닭']})" for x in 추가컷]]
    if 뺀글: 줄 += ["", "## 컷에 넣지 않은 아이 글", "", *[f"- {x['글']} ({x['까닭']})" for x in 뺀글]]
    (작품 / "05_대본/스토리라인.md").write_text("\n".join(줄) + "\n", encoding="utf-8")
    print(f"컷 {len(컷)}개, 보탠 컷 {sum(c['출처'] != '아이' for c in 컷)}개, 재미 제안 {len(제안)}곳 → 05_대본/스토리라인.md")
    for x in 문제: print("[고칠 것]", x)
    for x in 확인: print("[확인]", x)
    return 문제

if __name__ == "__main__": sys.exit(bool(검사()))
