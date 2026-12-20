# 컷 목록·대사·소리를 담은 05_대본/대본.json을 읽고 검사해 사람이 볼 표로 바꾸는 스크립트. 사용법: python 도구/대본.py
import json, re, sys
from pathlib import Path

작품 = Path(__file__).resolve().parent.parent
대사시작, 대사사이 = .5, .35                                        # 컷이 시작되고 첫 대사까지, 대사와 대사 사이(초)

def 대본읽기(): return json.loads((작품 / "05_대본/대본.json").read_text(encoding="utf-8"))

def 컷영상(c, 방식=None):                                             # 컷에 쓸 영상. 대본.json의 그 컷에 "영상": "클링"이 있으면 클링 것, 없으면 아스트라 것
    방식 = 방식 or next(x for x in 대본읽기()["컷"] if x["번호"] == c).get("영상", "아스트라")
    return 작품 / "08_컷_영상" / ("클링" if 방식 == "클링" else "") / f"컷{c:02d}.mp4"

def 다듬기(s): return re.sub(r"[\s“”\"'‘’.,!?~…]", "", s)

def 어림길이(글): return len(다듬기(글)) * .17 + .3                    # 글자 수로 어림한 말 길이(초)

def 자료(p): p = 작품 / p; return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

def 파일시작(c): return float(자료("08_컷_영상/클링/할일.json").get(str(c), {}).get("파일시작", 0))      # 클링 영상의 몇 초부터 쓰는지

def 컷소리파일(c):                                                   # 클링이 그 컷과 함께 만든 소리(대사, 내레이션, 효과음). 아직 없으면 None
    p = 작품 / f"08_컷_영상/클링/컷{c:02d}.wav"; return p if p.exists() else None

def 말시각(c, 줄들):
    """줄마다 (시작, 끝) 초. '클링.py 듣기'가 찾은 시각이 있으면 그것을, 없거나 대사를 고쳤으면 글자 수로 어림한 값을 돌려준다."""
    a = 자료("07_소리/말시각.json").get(str(c), {})
    if 줄들 and 컷소리파일(c) and [x["글"] for x in a.get("줄", [])] == [x["글"] for x in 줄들]: k = 파일시작(c); return [(max(x["시작"] - k, 0), x["끝"] - k) for x in a["줄"]]
    s, 결과 = 대사시작, []
    for x in 줄들: e = s + 어림길이(x["글"]); 결과.append((s, e)); s = e + 대사사이
    return 결과

def 검사():
    d = 대본읽기(); 글 = (작품 / "00_입력/스토리.txt").read_text(encoding="utf-8-sig"); 스토리 = 다듬기(글); 문제, 확인 = [], []; 원문 = re.findall(r"[“\"]([^”\"]+)[”\"]", 글)
    모든 = [줄 for c in d["컷"] for 줄 in c.get("대사", [])]; 글들 = [다듬기(줄["글"]) for 줄 in 모든]
    if [c["번호"] for c in d["컷"]] != list(range(1, len(d["컷"]) + 1)): 문제.append("컷 번호가 1부터 이어지지 않음")
    문제 += [f"내레이션을 새로 지어내지 않는다(아이가 쓴 문장만): \"{줄['글']}\"" for 줄 in 모든 if 줄["누가"] == "내레이션" and 다듬기(줄["글"]) not in 스토리 and not 줄.get("사용자승인")]
    남은 = "".join(글들)
    for q in sorted(원문, key=lambda q: -len(다듬기(q))):              # 긴 것부터 짝을 지어 지운다. 같은 말이 다른 대사 안에 들어 있어도 빠진 것을 찾는다
        if 다듬기(q) in 남은: 남은 = 남은.replace(다듬기(q), "|", 1)
        else: 문제.append(f"아이가 쓴 대사가 빠짐: {q}")
    for c in d["컷"]:
        줄들 = c.get("대사", []); 이름 = f"컷 {c['번호']}"
        if len(줄들) > 2: 문제.append(f"{이름}: 대사와 내레이션이 {len(줄들)}줄(최대 2줄)")
        for 줄 in 줄들:
            if 줄["누가"] not in [*d["등장인물"], "내레이션"]: 문제.append(f"{이름}: 등장인물에 없는 이름 {줄['누가']}")
            if len(줄["글"]) > (30 if 줄["누가"] == "내레이션" else 18) and 다듬기(줄["글"]) not in 스토리: 문제.append(f"{이름}: 새로 쓴 대사가 김({len(줄['글'])}자) {줄['글']}")
        필요 = 말시각(c["번호"], 줄들)[-1][1] + .4 if 줄들 else 0
        if 필요 > c["길이"] + .05: 문제.append(f"{이름}: 길이 {c['길이']}초로는 짧음. 대사에 {필요:.1f}초 필요")
        if c.get("영상", "아스트라") not in ("아스트라", "클링"): 문제.append(f"{이름}: 영상은 아스트라나 클링이어야 함({c['영상']})")
        if not (작품 / f"00_입력/그림/{c['그림']}.png").exists(): 문제.append(f"{이름}: {c['그림']}번 그림이 없음")
    for 번 in {p.stem for p in (작품 / "00_입력/그림").glob("*.png")} - {c["그림"] for c in d["컷"]}: 문제.append(f"{번}번 그림을 쓰는 컷이 없음")
    p = 작품 / "02_주인공_기준/등장인물.json"
    if p.exists(): 고정 = [x["이름"] for x in json.loads(p.read_text(encoding="utf-8"))]; 문제 += [f"{x}의 얼굴을 고정한 기준 그림이 없음(③ 등장인물.json)" for x in d["등장인물"] if x not in 고정]
    if len(d["변환장면"]) != 3: 문제.append("원안→입체화 장면은 3개여야 함")
    문제 += [f"변환 장면 {v['그림']}번 그림이 없음" for v in d["변환장면"] if not (작품 / f"00_입력/그림/{v['그림']}.png").exists()]
    짝맞음 = lambda v: isinstance(v, dict) and v.get("우리말") and v.get("영어")
    문제 += [f"'목소리'에 {x}의 설명(우리말, 영어)이 없음" for x in dict.fromkeys(줄["누가"] for 줄 in 모든) if not 짝맞음(d.get("목소리", {}).get(x))]
    문제 += [f"컷 {c['번호']}: 효과음은 우리말과 영어를 함께 적어야 함" for c in d["컷"] if not all(짝맞음(v) for v in c.get("효과음", []))]
    문제 += [f"대사는 모두 한국어여야 함(외국어는 소리 나는 대로 한글로): {줄['누가']} \"{줄['글']}\"" for 줄 in 모든 if not re.search("[가-힣]", 줄["글"]) or re.search("[A-Za-zぁ-ヿ一-鿿]", 줄["글"])]
    합 = sum(c["길이"] for c in d["컷"])
    if 합 > 101: 문제.append(f"본편이 {합:.1f}초. 앞뒤 18.4초를 더해 2분이 넘지 않으려면 101초까지")
    if 합 < 72: 확인.append(f"본편이 {합:.1f}초로 짧음(72초부터 완성본이 1분 30초). 컷을 더하지 말고 컷 길이를 8초까지 늘린다. 그래도 짧으면 사람에게 알린다")
    확인 += [f"컷 {c['번호']}: 길이 {c['길이']}초(보통 3~8초)" for c in d["컷"] if not 3 <= c["길이"] <= 8]
    확인 += [f"컷 {c['번호']}: 길이 {c['길이']}초. 클링은 1초 단위로 만들므로 끝 그림에 맞추려면 정수로 적는다" for c in d["컷"] if c["길이"] != int(c["길이"])]
    확인 += [f"스토리에서 말처럼 보이는 문장이 대사에 없음: {q.strip()}" for q in re.findall(r"[^.?!“”\"\n:]+[?!]", re.sub(r"[“\"][^”\"]+[”\"]", " ", 글)) if 다듬기(q) not in "".join(글들)]
    p = 작품 / "05_대본/스토리라인.json"
    if p.exists():
        앞 = [(c["번호"], c["그림"]) for c in json.loads(p.read_text(encoding="utf-8"))["컷"]]; 뒤 = [(c["번호"], c["그림"]) for c in d["컷"]]
        if 앞 != 뒤: 문제.append(f"확정한 스토리라인({len(앞)}컷)과 컷 수나 그림이 다름. 스스로 컷을 더하거나 빼지 않는다. 꼭 바꿔야 하면 사람에게 먼저 묻고 스토리라인.json을 고친다")
    새 = [str(c["번호"]) for c in d["컷"] if c.get("새이미지")]
    if 새: 확인.append(f"새 그림을 만드는 컷 {len(새)}개({', '.join(새)}). 장면 그림을 확대해 쓸 수 없는지 보고, 남은 것은 까닭을 사람에게 말한다")
    줄 = [f"# {d['제목']}: 컷 목록과 대사", "", f"컷 {len(d['컷'])}개, 본편 {합:.1f}초, 대사와 내레이션 {len(모든)}줄. ★은 아이가 쓴 말이고 나머지는 설명문을 바꾸거나 더한 말이다. 🆕는 새 이미지가 필요한 컷이다.", "",
         "| 컷 | 그림 | 길이(초) | 화면과 움직임 | 표정 | 대사와 내레이션 | 효과음 |", "|---|---|---|---|---|---|---|"]
    for c in d["컷"]:
        말 = "<br>".join(f"{줄['누가']} \"{줄['글']}\"{'★' if 다듬기(줄['글']) in 스토리 else ''}" for 줄 in c.get("대사", [])) or "—"
        줄.append(f"| {c['번호']} | {c['그림']}{' 🆕' if c.get('새이미지') else ''} | {c['길이']} | {c['화면']} | {c.get('표정', '')} | {말} | {', '.join(v['우리말'] if 짝맞음(v) else str(v) for v in c.get('효과음', []))} |")
    줄 += ["", "## 목소리", "", *[f"- {k}: {v['우리말'] if 짝맞음(v) else v}" for k, v in d.get("목소리", {}).items()]]
    if d.get("뺀글"): 줄 += ["", "## 화면에 넣지 않은 글", "", *[f"- {x['글']} ({x['까닭']})" for x in d["뺀글"]]]
    (작품 / "05_대본/컷과_대사.md").write_text("\n".join(줄) + "\n", encoding="utf-8")
    print(f"컷 {len(d['컷'])}개, 본편 {합:.1f}초, 대사 {len(모든)}줄 → 05_대본/컷과_대사.md"); [print("[고칠 것]", x) for x in 문제]; [print("[확인]", x) for x in 확인]; return 문제

if __name__ == "__main__": sys.exit(bool(검사()))
