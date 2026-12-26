# 스타일 시안의 씨앗을 뽑고 고른 후보 6개를 검사하는 스크립트(작업 폴더에서 실행). 후보군과 기준은 references/스타일후보.md에 있다
# python <스킬>/scripts/스타일뽑기.py            기본 5개, 색다름 5개, 파격 4개를 뽑는다. 돌릴 때마다 다르고, 다른 작품에서 낸 방식은 뒤로 미룬다
# python <스킬>/scripts/스타일뽑기.py 더색다르게  기본 2개, 색다름 5개, 파격 6개. 사용자가 더 색다른 것을 원할 때
# python <스킬>/scripts/스타일뽑기.py 무난하게    기본 8개와 색다름 3개(파격 없음). 사용자가 너무 튄다고 할 때
# python <스킬>/scripts/스타일뽑기.py 목록       후보군 전체를 단계별로 보여준다
# python <스킬>/scripts/스타일뽑기.py 검사       01_스타일시안/후보.json을 검사한다
import json, random, re, sys
from pathlib import Path

후보, 계열 = [], ""                  # (계열, 방식, 단계)
for 줄 in (Path(__file__).resolve().parent.parent / "references/스타일후보.md").read_text(encoding="utf-8").split("\n# 후보\n")[1].splitlines():
    if 줄.startswith("## "): 계열 = 줄[3:].strip()
    elif m := re.match(r"- (.+?)(?: \[(색다름|파격|요청)\])?$", 줄.strip()): 후보.append((계열, m[1], m[2] or "기본"))
# 시안끼리 조금씩 다르게 할 값. 모두 밝고 따뜻한 범위다. 이야기가 밤이면 빛은 그림을 따른다
깊이 = ["앞뒤가 있는 작은 촬영 세트", "도톰한 입체를 가까이에서 본 얕은 초점", "언덕과 하늘이 멀리 이어지는 풍경", "층층이 놓인 무대", "손에 잡힐 듯 둥근 완전한 입체", "낮은 자리에서 올려다본 넓은 하늘"]
빛 = ["맑은 낮의 밝고 부드러운 빛", "따뜻한 아침 햇살", "창가로 들어오는 고운 빛", "스튜디오의 고르고 밝은 빛", "해 지기 전의 따뜻한 금빛", "작은 무대를 비추는 포근한 조명"]
선 = ["아이의 선을 그대로 살린다", "선을 같은 재료로 만든다(실, 점토 줄 등)", "선이 도톰하게 솟거나 얕게 파인다", "선 없이 모양의 가장자리로 보여준다"]

폴더 = Path("01_스타일시안")
전에 = [(q.parent.parent.name, x.get("방식", "")) for q in Path.cwd().parent.glob("*/01_스타일시안/후보.json") if q.parent.parent != Path.cwd() for x in json.loads(q.read_text(encoding="utf-8"))]

def 뽑기(기본수, 색다름수, 파격수):
    r = random.SystemRandom(); 쓴 = {b for _, b in 전에}; n = 0
    for 단계, 수 in (("기본", 기본수), ("색다름", 색다름수), ("파격", 파격수)):
        print(f"[{단계}]"); 섞음 = [x for x in 후보 if x[2] == 단계]; r.shuffle(섞음); 섞음.sort(key=lambda x: x[1] in 쓴); 고름 = []
        while len(고름) < 수:                                        # 계열을 한 바퀴씩 돌며 고른다
            돌 = []
            for x in 섞음:
                if x not in 고름 and x[0] not in 돌 and len(고름) < 수: 고름.append(x); 돌.append(x[0])
            if not 돌: break
        for 계, 방식, _ in 고름: n += 1; print(f"  {n}. ({계}) {방식}\n     깊이: {r.choice(깊이)} / 빛: {r.choice(빛)} / 선: {r.choice(선)}")
    if 쓴: print("다른 작품에서 낸 방식:", ", ".join(sorted(쓴)))

def 검사():
    a = json.loads((폴더 / "후보.json").read_text(encoding="utf-8")); 문제 = []; 확인 = []; 계 = [x.get("계열", "") for x in a]; 단 = [x.get("단계", "") for x in a]
    if len(a) != 6: 문제.append(f"후보가 {len(a)}개(6개여야 함: 기본 둘, 색다름 둘, 파격 둘)")
    for x in a:
        문제 += [f"{x.get('이름', '?')}: '{k}'가 비어 있음" for k in ("이름", "계열", "단계", "방식", "깊이", "빛", "선", "까닭") if not x.get(k)]
        빠진 = [k for k in ("색", "낮밤", "얼굴", "이야기전체", "오리기", "공간") if not x.get("기준", {}).get(k)]
        if 빠진 and x.get("단계") != "요청": 문제.append(f"{x.get('이름', '?')}: 기준을 확인하지 않았거나 어김({', '.join(빠진)})")
    if len(set(계)) < len(계): 문제.append(f"같은 계열이 둘 이상: {', '.join(계)}")
    if 단.count("기본") < 2 and not any(x.get("사용자요청") for x in a): 문제.append(f"기본이 {단.count('기본')}개(적어도 둘은 기본이어야 함). 사용자가 원한 것이면 그 후보에 \"사용자요청\": true")
    if 단.count("파격") < 2: 확인.append(f"파격이 {단.count('파격')}개(둘을 넣는다. 사용자가 무난하게 해 달라고 했으면 그대로 둔다)")
    for x in a:
        if x.get("단계") == "요청" and not x.get("사용자요청"): 문제.append(f"{x['이름']}: 사용자가 말하지 않은 [요청] 단계")
        확인 += [f"{x['이름']}: '{작품}'에서도 낸 방식" for 작품, b in 전에 if x.get("방식") == b]
    for x in a: print(f"- {x.get('이름')} [{x.get('단계')} · {x.get('계열')}] {x.get('방식')}")
    for x in 문제: print("[고칠 것]", x)
    for x in dict.fromkeys(확인): print("[확인]", x)
    return bool(문제)

if __name__ == "__main__":
    명령 = sys.argv[1] if len(sys.argv) > 1 else ""
    if 명령 == "검사": sys.exit(검사())
    if 명령 == "목록":
        for 단계 in ("기본", "색다름", "파격", "요청"): L = [b.split(":")[0] for _, b, c in 후보 if c == 단계]; print(f"[{단계}] {len(L)}개: " + " / ".join(L))
    else: 뽑기(*{"더색다르게": (2, 5, 6), "무난하게": (8, 3, 0)}.get(명령, (5, 5, 4)))
