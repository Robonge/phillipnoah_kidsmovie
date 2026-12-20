# 컷 목록·대사·소리를 담은 05_대본/대본.json을 읽고 검사해 사람이 볼 표로 바꾸는 스크립트. 사용법: python 도구/대본.py
import json, re, subprocess, sys
from pathlib import Path

작품 = Path(__file__).resolve().parent.parent
대사시작, 대사사이 = .5, .35                                        # 컷이 시작되고 첫 대사까지, 대사와 대사 사이(초)

def 대본읽기():
    d = json.loads((작품 / "05_대본/대본.json").read_text(encoding="utf-8"))
    for c in d["컷"]:
        for i, 줄 in enumerate(c.get("대사", []), 1): 줄["파일"] = f"컷{c['번호']:02d}_{i}_{줄['누가']}"
    return d

def 컷영상(c, 방식=None):                                             # 컷에 쓸 영상. 대본.json의 그 컷에 "영상": "클링"이 있으면 클링 것, 없으면 아스트라 것
    방식 = 방식 or next(x for x in 대본읽기()["컷"] if x["번호"] == c).get("영상", "아스트라")
    return 작품 / "08_컷_영상" / ("클링" if 방식 == "클링" else "") / f"컷{c:02d}.mp4"

def 다듬기(s): return re.sub(r"[\s“”\"'‘’.,!?~…]", "", s)

def 어림길이(글): return len(다듬기(글)) * .17 + .3                    # 소리가 없을 때 글자 수로 어림한 길이(초)

def 소리파일(이름):                                                  # 아이 녹음 → 사람이 넣은 임시 목소리 → 무음 순서로 쓴다
    for 폴더 in ("녹음", "대사", "임시무음"):
        for p in sorted((작품 / "07_소리" / 폴더).glob(f"{이름}.*")): return p
    raise FileNotFoundError(f"{이름} 소리가 없음. python 도구/소리확인.py를 먼저 돌린다")

def 대사필터(p):                                                     # 앞뒤의 조용한 부분만 잘라 낸다. 목소리는 고치지 않는다
    자르기 = "silenceremove=start_periods=1:start_threshold=-40dB:start_silence=0.05"
    return ["-af", f"{자르기},areverse,{자르기},areverse"] if p.parent.name != "임시무음" else []

def 대사길이(이름):
    p = 소리파일(이름); r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), *대사필터(p), "-f", "s16le", "-ar", "24000", "-ac", "1", "-"], capture_output=True, check=True); return len(r.stdout) / 48000

def 검사():
    d = 대본읽기(); 글 = (작품 / "00_입력/스토리.txt").read_text(encoding="utf-8-sig"); 스토리 = 다듬기(글); 문제, 확인 = [], []; 원문 = re.findall(r"[“\"]([^”\"]+)[”\"]", 글)
    모든 = [줄 for c in d["컷"] for 줄 in c.get("대사", [])]; 글들 = [다듬기(줄["글"]) for 줄 in 모든]
    if [c["번호"] for c in d["컷"]] != list(range(1, len(d["컷"]) + 1)): 문제.append("컷 번호가 1부터 이어지지 않음")
    남은 = "".join(글들); 녹음함 = any((작품 / "07_소리/녹음").glob("컷*"))
    for q in sorted(원문, key=lambda q: -len(다듬기(q))):              # 긴 것부터 짝을 지어 지운다. 같은 말이 다른 대사 안에 들어 있어도 빠진 것을 찾는다
        if 다듬기(q) in 남은: 남은 = 남은.replace(다듬기(q), "|", 1)
        elif 녹음함: 확인.append(f"아이 글의 대사와 다름(녹음에 맞춘 것이면 그대로 둔다): {q}")
        else: 문제.append(f"아이가 쓴 대사가 빠짐: {q}")
    for c in d["컷"]:
        줄들 = c.get("대사", []); 이름 = f"컷 {c['번호']}"
        if len(줄들) > 2: 문제.append(f"{이름}: 대사가 {len(줄들)}줄(최대 2줄)")
        for 줄 in 줄들:
            if 줄["누가"] not in d["등장인물"]: 문제.append(f"{이름}: 등장인물에 없는 이름 {줄['누가']}")
            if len(줄["글"]) > 18 and 다듬기(줄["글"]) not in 스토리: 문제.append(f"{이름}: 새로 쓴 대사가 김({len(줄['글'])}자) {줄['글']}")
        try: 필요 = 대사시작 + sum(대사길이(줄["파일"]) for 줄 in 줄들) + 대사사이 * (len(줄들) - 1) + .4 if 줄들 else 0
        except FileNotFoundError: 필요 = 대사시작 + sum(어림길이(줄["글"]) for 줄 in 줄들) + .4            # 목소리를 만들기 전에는 글자 수로 어림한다
        if 필요 > c["길이"] + .05: 문제.append(f"{이름}: 길이 {c['길이']}초로는 짧음. 대사에 {필요:.1f}초 필요")
        if c.get("영상", "아스트라") not in ("아스트라", "클링"): 문제.append(f"{이름}: 영상은 아스트라나 클링이어야 함({c['영상']})")
        if not (작품 / f"00_입력/그림/{c['그림']}.png").exists(): 문제.append(f"{이름}: {c['그림']}번 그림이 없음")
    for 번 in {p.stem for p in (작품 / "00_입력/그림").glob("*.png")} - {c["그림"] for c in d["컷"]}: 문제.append(f"{번}번 그림을 쓰는 컷이 없음")
    if len(d["변환장면"]) != 3: 문제.append("원안→입체화 장면은 3개여야 함")
    번호들 = {c["번호"]: c for c in d["컷"]}
    for v in d["변환장면"]:
        if v["컷"] not in 번호들 or 번호들[v["컷"]]["그림"] != v["그림"]: 문제.append(f"변환 장면 {v['그림']}번이 컷 {v['컷']}의 그림과 다름")
    합 = sum(c["길이"] for c in d["컷"])
    if not 72 <= 합 <= 101: 문제.append(f"본편이 {합:.1f}초. 앞뒤 18.4초를 더해 1분 30초~2분이 되려면 72~101초여야 함")
    확인 += [f"컷 {c['번호']}: 길이 {c['길이']}초(보통 3~6초)" for c in d["컷"] if not 3 <= c["길이"] <= 6]
    확인 += [f"스토리에서 말처럼 보이는 문장이 대사에 없음: {q.strip()}" for q in re.findall(r"[^.?!“”\"\n:]+[?!]", re.sub(r"[“\"][^”\"]+[”\"]", " ", 글)) if 다듬기(q) not in "".join(글들)]
    p = 작품 / "05_대본/스토리라인.json"
    if p.exists():
        앞 = [(c["번호"], c["그림"]) for c in json.loads(p.read_text(encoding="utf-8"))["컷"]]; 뒤 = [(c["번호"], c["그림"]) for c in d["컷"]]
        if 앞 != 뒤: 확인.append(f"확정한 스토리라인({len(앞)}컷)과 컷 번호나 그림이 다름. 바꾼 까닭을 사람에게 알린다")
    줄 = [f"# {d['제목']}: 컷 목록과 대사", "", f"컷 {len(d['컷'])}개, 본편 {합:.1f}초, 대사 {len(모든)}줄. ★은 아이가 쓴 말이고 나머지는 설명문을 바꾸거나 더한 말이다. 🆕는 새 이미지가 필요한 컷이다.", "",
         "| 컷 | 그림 | 길이(초) | 화면과 움직임 | 표정 | 대사 | 효과음 |", "|---|---|---|---|---|---|---|"]
    for c in d["컷"]:
        말 = "<br>".join(f"{줄['누가']} \"{줄['글']}\"{'★' if 다듬기(줄['글']) in 스토리 else ''}" for 줄 in c.get("대사", [])) or "—"
        줄.append(f"| {c['번호']} | {c['그림']}{' 🆕' if c.get('새이미지') else ''} | {c['길이']} | {c['화면']} | {c.get('표정', '')} | {말} | {', '.join(dict.fromkeys(e['이름'] for e in c.get('효과음', [])))} |")
    if d.get("뺀글"): 줄 += ["", "## 화면에 넣지 않은 글", "", *[f"- {x['글']} ({x['까닭']})" for x in d["뺀글"]]]
    (작품 / "05_대본/컷과_대사.md").write_text("\n".join(줄) + "\n", encoding="utf-8")
    (작품 / "05_대본/녹음_목록.md").write_text("\n".join(["# 녹음 목록", "", "한 줄에 파일 하나. 파일 이름을 아래와 똑같이 붙여 `07_소리/녹음/`에 넣는다(확장자는 m4a, mp3, wav 모두 된다).", "", "| 파일 이름 | 누가 | 할 말 |", "|---|---|---|", *[f"| {줄['파일']} | {줄['누가']} | {줄['글']} |" for 줄 in 모든]]) + "\n", encoding="utf-8")
    print(f"컷 {len(d['컷'])}개, 본편 {합:.1f}초, 대사 {len(모든)}줄 → 05_대본/컷과_대사.md, 녹음_목록.md"); [print("[고칠 것]", x) for x in 문제]; [print("[확인]", x) for x in 확인]; return 문제

if __name__ == "__main__": sys.exit(bool(검사()))
