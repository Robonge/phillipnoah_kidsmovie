# 스타일 시안의 씨앗을 무작위로 뽑고 고른 후보 4개가 서로 충분히 다른지 검사하는 스크립트(작업 폴더에서 실행)
# python <스킬>/scripts/스타일뽑기.py          계열이 모두 다른 씨앗 10개를 뽑는다. 돌릴 때마다 다르고, 다른 작품에서 쓴 방식은 뺀다
# python <스킬>/scripts/스타일뽑기.py 목록     후보군 전체를 계열별로 보여준다
# python <스킬>/scripts/스타일뽑기.py 검사     01_스타일시안/후보.json을 검사한다
import json, random, sys
from pathlib import Path

방식 = {}                          # 계열: [입체로 만드는 방법]. 후보군은 references/스타일후보.md에 있다
for 줄 in (Path(__file__).resolve().parent.parent / "references/스타일후보.md").read_text(encoding="utf-8").splitlines():
    if 줄.startswith("## "): 계열이름 = 줄[3:].strip(); 방식[계열이름] = []
    elif 줄.startswith("- ") and 방식: 방식[계열이름].append(줄[2:].strip())
깊이 = ["깊은 공간: 앞뒤 거리가 멀고 뒤가 흐리다", "완전한 입체: 옆면과 뒷면이 느껴지게 둥글다", "공중에 층층이 떠 있다", "아주 얕은 부조", "미니어처를 가까이에서 본 얕은 초점", "거대한 크기감"]
빛 = ["해 질 녘 역광과 긴 그림자", "한쪽에서 비추는 무대 조명", "안개 낀 아침의 부드러운 빛", "쨍한 한낮과 또렷한 그림자", "안에서 스스로 빛난다", "색깔 있는 두 조명이 만난다", "구름 낀 날의 고른 빛", "표면에 무지갯빛 반사"]
선 = ["아이의 선을 그대로 그려 넣는다", "선이 파인 홈이 된다", "선이 빛나는 줄이 된다", "선이 실이나 철사가 된다", "선을 없애고 모양의 가장자리로만 보여준다", "선이 도톰하게 솟는다"]

폴더 = Path("01_스타일시안"); 이름들 = lambda p: [(x.get("계열", ""), x.get("방식", "")) for x in json.loads(p.read_text(encoding="utf-8"))]
전에 = [(q.parent.parent.name, *x) for q in Path.cwd().parent.glob("*/01_스타일시안/후보.json") if q.parent.parent != Path.cwd() for x in 이름들(q)]

def 뽑기():
    쓴 = {b for _, _, b in 전에}; r = random.SystemRandom(); 남은 = {k: [x for x in v if x not in 쓴] or v for k, v in 방식.items()}
    d, l, s = (r.sample(x, len(x)) for x in (깊이, 빛, 선))
    for i, k in enumerate(r.sample(list(남은), 10)): print(f"{i + 1}. [{k}] {r.choice(남은[k])}\n   깊이: {d[i % len(d)]} / 빛: {l[i % len(l)]} / 선: {s[i % len(s)]}")
    if 전에: print("\n다른 작품에서 낸 후보(겹치지 않게 한다):", ", ".join(sorted(쓴)))

def 검사():
    a = json.loads((폴더 / "후보.json").read_text(encoding="utf-8")); 문제 = []; 계열 = [x.get("계열", "") for x in a]
    if len(a) != 4: 문제.append(f"후보가 {len(a)}개(4개여야 함)")
    for x in a: 문제 += [f"{x.get('이름', '?')}: '{k}'가 비어 있음" for k in ("이름", "계열", "방식", "깊이", "빛", "선", "까닭", "오리기") if not x.get(k)]
    if len(set(계열)) < len(계열): 문제.append(f"같은 계열이 둘 이상: {', '.join(계열)}")
    if not any(x.get("새로지음") for x in a): 문제.append("이야기에서 새로 지어낸 방식(\"새로지음\": true)이 하나도 없음")
    for k in ("깊이", "빛", "선"):
        if len({x.get(k) for x in a}) < 3: 문제.append(f"{k}이 서로 비슷함(적어도 3가지여야 함)")
    for 작품, _, b in 전에: 문제 += [f"{x['이름']}: '{작품}'에서 이미 낸 방식" for x in a if x.get("방식") == b]
    for x in a: print(f"- {x.get('이름')} [{x.get('계열')}] {x.get('방식')} · 오리기 {x.get('오리기')}")
    for x in 문제: print("[고칠 것]", x)
    return bool(문제)

if __name__ == "__main__":
    if sys.argv[1:] == ["검사"]: sys.exit(검사())
    if sys.argv[1:] == ["목록"]: [print(f"[{k}]", " / ".join(x.split(":")[0] for x in v)) for k, v in 방식.items()]; print(f"계열 {len(방식)}개, 후보 {sum(map(len, 방식.values()))}개")
    else: 뽑기()
