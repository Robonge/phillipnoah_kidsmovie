# 컷마다 화면 기법 10가지 가운데 쓸 만한 것을 찾고, 정한 것을 검사해 표로 만들고, 배경 속도 흐림을 넣는 스크립트(크레딧 0)
# 사용법(작업 폴더에서): python 도구/화면기법.py 찾기 | 검사   규칙과 05_대본/화면기법.json 양식은 스킬의 references/화면기법.md
import json, os, re, subprocess, sys
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import 미리보기

작품 = Path(__file__).resolve().parent.parent
기법들 = {"모양": "실제 모양으로 세우기", "반복": "여럿을 되풀이해 세우기", "시간빛": "시간대와 빛", "질감": "표면 질감", "재질": "재질의 광택", "불빛": "불빛과 번짐", "빛줄기": "빛줄기", "반사": "바닥 반사", "입자": "먼지·비·눈", "흐림": "배경 속도 흐림"}
때 = {"모양": "프리비즈", "반복": "프리비즈", "시간빛": "시작 그림", "질감": "시작 그림", "재질": "시작 그림", "불빛": "시작 그림", "빛줄기": "시작 그림", "반사": "시작 그림", "입자": "영상 글", "흐림": "영상을 고른 뒤"}
근거필요 = ("시간빛", "불빛", "빛줄기", "반사", "입자")                      # 아이 이야기에 없는 밤, 비, 불빛을 지어내지 않게 한다
말찾기 = {"시간빛": r"밤(?!나무|송이|톨)|저녁|새벽|아침|노을|해가 지|해질|다음 ?날|며칠|집에 가는|슬펐|속상", "불빛": r"밤(?!나무|송이|톨)|어두|어둠|캄캄|깜깜|등불|촛불|전등|불빛|반딧불|달빛|별빛|별이|동굴",
        "빛줄기": r"어두|어둠|캄캄|깜깜|손전등|등대|햇살|안개|동굴", "반사": r"비가 (?:오|내|왔)|빗물|빗방울|웅덩이|호수|연못|바닷|바다|얼음", "입자": r"비가 (?:오|내|왔)|빗방울|눈이 (?:오|내|왔)|눈사람|먼지|모래|연기|꽈당|넘어[지졌]|미끄러[지졌]|낙엽|꽃잎|쌩|씽"}

def 자료(p, 빈): p = 작품 / p; return json.loads(p.read_text(encoding="utf-8")) if p.exists() else 빈
다듬기 = lambda s: re.sub(r"[\s“”\"'‘’.,!?~…]", "", s)

def 따라가기(d, c):
    """카메라가 옆에서 인물을 따라가는 컷이면 (인물, 배경이 1초에 화면 너비의 몇 배 지나가는지). 아니면 None. 배경은 빨리 지나가고 인물은 화면에 머물러야 흐림을 넣어도 인물이 또렷하다"""
    def 화면(P, t):
        자리, 봄, 화각 = 미리보기.카메라(c, t); 앞 = 봄 - 자리; 앞 /= np.linalg.norm(앞); 오 = np.cross(앞, [0, 0, 1]); 오 /= np.linalg.norm(오); v = np.array(P, float) - 자리; f = .5 / np.tan(np.radians(화각) / 2)
        return f * np.array([v @ 오, v @ np.cross(오, 앞)]) / max(v @ 앞, .05)
    T = np.arange(0, c["길이"] - .05, .1); 결과 = []
    for k in d["인물"]:
        if k not in c["길"] or k in c.get("숨김", []): continue
        땅, 몸, 옆 = [], [], []
        for t in T:
            a, b = 미리보기.상태(c, k, t)[0], 미리보기.상태(c, k, min(t + .1, c["길이"]))[0]; 처음 = 화면(a, t)
            if abs(처음[0]) > .5: continue
            땅.append((화면(a, t + .1) - 처음) / .1); 몸.append(np.linalg.norm(화면(b, t + .1) - 처음) / .1)
            v = (미리보기.카메라(c, t + .1)[0] - 미리보기.카메라(c, t)[0]); 자리, 봄, _ = 미리보기.카메라(c, t); 앞 = (봄 - 자리) / np.linalg.norm(봄 - 자리); 옆.append(abs(v @ 앞) / np.linalg.norm(v) if np.linalg.norm(v) > 1e-6 else 1)
        if len(땅) > len(T) * .6: 결과.append((k, float(np.median(np.linalg.norm(땅, axis=1))), float(np.median(몸)), float(np.median(옆))))
    맞음 = [(k, 땅) for k, 땅, 몸, 옆 in 결과 if 땅 > .1 and 옆 < .35]
    return max(맞음, key=lambda x: x[1]) if 맞음 and len(맞음) == len(결과) and all(몸 < 땅 * .35 for _, 땅, 몸, _ in 결과) else None      # 한 명이라도 화면을 가로지르면 그 인물이 뭉개진다

def 되풀이(d, 컷들):
    """같은 이름으로 12개 넘게 떨어뜨려 세운 덩어리 상자 {(장소, 이름): (개수, 보이는 컷)}. 관중, 나무, 집처럼 상자로 두면 결과에도 상자가 남기 쉽다"""
    결과 = {}
    for 곳, p in d["장소"].items():
        묶음 = {}
        for o in p["물건"]:
            w, dd, h = o["크기"]
            if o.get("이름") and min(w, dd, h) >= .3 and max(w, dd, h) < 6: 묶음.setdefault(o["이름"], []).append(o)
        for 이름, os_ in 묶음.items():
            수 = sum(o.get("개수", 1) for o in os_)
            if 수 < 12 or any(o.get("개수", 1) > 1 and o.get("간격", 0) < o["크기"][0] * 1.05 for o in os_): continue
            자리 = sorted(o["자리"][0] for o in os_)
            if all(o.get("개수", 1) == 1 for o in os_) and np.median(np.diff(자리)) < np.median([o["크기"][0] for o in os_]): continue      # 이어 붙여 만든 비탈이나 담
            보임 = [c["번호"] for c in 컷들 if c["장소"] == 곳 and 이름 not in 미리보기.안보이는물건(d, c)[0]]
            if 보임: 결과[(곳, 이름)] = (수, 보임)
    return 결과

def 후보찾기():
    d, s = 미리보기.읽기(); 컷들 = 미리보기.풀기(d); 후보 = {c["번호"]: {} for c in 컷들}
    for (곳, 이름), (수, 보임) in 되풀이(d, 컷들).items():
        for n in 보임: 후보[n]["반복"] = f"{곳}의 '{이름}' {수}개가 상자로 서 있음"
    for c in 컷들:
        n = c["번호"]; 글 = " ".join(str(s[n].get(k, "")) for k in ("원문", "글"))
        for 기법, 식 in 말찾기.items():
            if m := re.search(식, 글): 후보[n][기법] = f"글에 '{m[0]}'"
        if 따라 := 따라가기(d, c): 후보[n]["흐림"] = f"카메라가 옆에서 인물을 따라가고 배경이 1초에 화면의 {따라[1]:.0%}씩 지나감"
    return 후보

def 정한것(): return 자료("05_대본/화면기법.json", {"기법": {}, "컷": {}, "안쓰는후보": {}})
def 쓰는것(c): return 정한것().get("컷", {}).get(str(c), [])
def 쓰는가(c, 기법): return next((x for x in 쓰는것(c) if x.get("기법") == 기법), None)
def 영상글(c): return "".join(f" {x['영어'].strip()}" for x in 쓰는것(c) if 때.get(x.get("기법")) == "영상 글" and x.get("영어"))      # 영상 모델에 보내는 글 뒤에 붙는다

def 검사():
    정 = 정한것(); 후보 = 후보찾기(); 컷 = 정.get("컷", {}); 뺀 = 정.get("안쓰는후보", {}); 판정 = 정.get("기법", {}); 고칠, 볼 = [], []
    이야기 = 다듬기((작품 / "00_입력/스토리.txt").read_text(encoding="utf-8-sig")); 그림 = {p.stem for p in (작품 / "00_입력/그림").glob("*.png")}; 쓴기법 = {x.get("기법") for xs in 컷.values() for x in xs}
    for g in 기법들:
        x = 판정.get(g, {})
        if x.get("판정") not in ("쓴다", "안 쓴다") or not x.get("까닭"): 고칠.append(f"기법 '{g}'({기법들[g]})의 판정(쓴다, 안 쓴다)이나 까닭이 없음")
        elif (x["판정"] == "쓴다") != (g in 쓴기법): 고칠.append(f"기법 '{g}'의 판정은 '{x['판정']}'인데 컷에는 {'쓰지 않음' if x['판정'] == '쓴다' else '썼음'}")
    for g in [*판정, *쓴기법]:
        if g not in 기법들: 고칠.append(f"모르는 기법 이름: {g}")
    for n in [*컷, *뺀]:
        if int(n) not in 후보: 고칠.append(f"컷 {n}: 없는 컷")
    for n, xs in 컷.items():
        if len({x.get("기법") for x in xs if x.get("기법") not in ("모양", "반복")}) > 2: 고칠.append(f"컷 {n}: 기법이 셋 이상. 가장 필요한 둘만 남긴다")      # 프리비즈에서 끝나는 모양·반복은 세지 않는다
        for x in xs:
            g = x.get("기법")
            if not x.get("까닭"): 고칠.append(f"컷 {n} {g}: 까닭이 없음")
            if g in 근거필요:
                글, 장 = 다듬기(x.get("원문", "")), str(x.get("그림", ""))
                if not (글 and 글 in 이야기) and 장 not in 그림: 고칠.append(f"컷 {n} {g}: 아이 글의 문장('원문')이나 그림 번호('그림')로 근거를 적는다. 없으면 빼고, 넣고 싶으면 재미 제안으로 묻는다")
            if 때.get(g) in ("시작 그림", "영상 글") and not x.get("영어"): 고칠.append(f"컷 {n} {g}: 그림이나 영상에 보낼 '영어' 한 문장이 없음")
            elif x.get("영어") and len(x["영어"].split()) > 20: 고칠.append(f"컷 {n} {g}: '영어'가 {len(x['영어'].split())}단어(20단어 안으로)")
            if g == "흐림" and "흐림" not in 후보.get(int(n), {}): 고칠.append(f"컷 {n} 흐림: 옆에서 따라가는 컷이 아님. 인물까지 뭉개지므로 뺀다")
    for n, xs in 후보.items():
        for g, 말 in xs.items():
            if not any(x.get("기법") in ((g, "모양") if g == "반복" else (g,)) for x in 컷.get(str(n), [])) and not 뺀.get(str(n), {}).get(g): 고칠.append(f"컷 {n} {g} 후보({말})를 쓸지 정하지 않음. '컷'에 넣거나 '안쓰는후보'에 까닭을 적는다")
    줄 = ["# 화면 기법", "", "| 컷 | 기법 | 까닭 | 넣는 때 |", "|---|---|---|---|"] + [f"| {n} | {기법들.get(x.get('기법'), x.get('기법'))} | {x.get('까닭', '')} | {때.get(x.get('기법'), '')} |" for n, xs in sorted(컷.items(), key=lambda q: int(q[0])) for x in xs]
    줄 += ["", "## 기법마다 판정", "", "| 기법 | 판정 | 까닭 |", "|---|---|---|"] + [f"| {말} | {판정.get(g, {}).get('판정', '?')} | {판정.get(g, {}).get('까닭', '')} |" for g, 말 in 기법들.items()]
    (작품 / "05_대본/화면기법.md").write_text("\n".join(줄) + "\n", encoding="utf-8")
    print(f"기법을 쓰는 컷 {len([1 for xs in 컷.values() if xs])}/{len(후보)}개 → 05_대본/화면기법.md"); [print("[고칠 것]", x) for x in 고칠]; return 고칠

def 흐리기(p, 번호, 시작=0, 세기=1.6):
    """배경이 움직인 만큼 옆으로 번지게 한다. 프리비즈에서 인물이 있는 자리 둘레는 배경처럼 흐르는 곳만 번지게 해 얼굴을 지킨다. 파일을 바꿔 쓴다"""
    import cv2
    d, _ = 미리보기.읽기(); 컷 = next(x for x in 미리보기.풀기(d) if x["번호"] == 번호)
    c = cv2.VideoCapture(str(p)); 장 = []; fps = c.get(cv2.CAP_PROP_FPS)
    while (r := c.read())[0]: 장.append(r[1])
    c.release(); H, W = 장[0].shape[:2]; yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); 작 = [cv2.resize(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), (W // 2, H // 2), interpolation=cv2.INTER_AREA) for f in 장]; 새 = p.with_name(p.stem + "_흐림.mp4")
    q = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-an", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:v", "libx264", "-crf", "16", "-preset", "fast", str(새)], stdin=subprocess.PIPE)
    def 하나(i):
        f, a = 장[i], min(i, len(장) - 2); 흐 = cv2.GaussianBlur(cv2.medianBlur(cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM).calc(작[a], 작[a + 1], None), 5), (0, 0), 1); 누 = (미리보기.그리기(d, 컷, min(시작 + i / fps, 컷["길이"]), 320, 180)[1] > 0).astype(np.uint8)
        if 누.any():
            둘레 = cv2.resize(cv2.dilate(누, np.ones((17, 17), np.uint8)), (W // 2, H // 2), interpolation=cv2.INTER_NEAREST) > 0; 밖 = np.where(둘레[..., None], np.nan, 흐); 전체 = np.nanmedian(밖[H // 4:], axis=(0, 1)) if not 둘레[H // 4:].all() else np.zeros(2)
            줄 = np.array([np.nanmedian(밖[y], axis=0) if (~둘레[y]).sum() > 40 else 전체 for y in range(H // 2)], np.float32); 줄 = cv2.GaussianBlur(줄, (1, 31), 0)[:, None]      # 먼 배경은 느리게, 가까운 배경은 빠르게 흐르므로 같은 높이의 배경과 견준다
            닮음 = (흐 * 줄).sum(2) / np.maximum((줄 ** 2).sum(2), max(.09 * float(전체 @ 전체), 1e-3)); 몫 = np.where(둘레, np.clip((닮음 - .5) / .25, 0, 1), 1).astype(np.float32); 흐 = 흐 * cv2.GaussianBlur(몫, (0, 0), 2)[..., None]      # 1이면 배경과 같이 흐르고 0이면 화면에 머문다
        흐 = cv2.resize(흐.astype(np.float32), (W, H)) * 2 * 세기; 합 = np.zeros(f.shape, np.float32)
        for k in np.linspace(-.5, .5, 13, dtype=np.float32): 합 += cv2.remap(f, xx + 흐[..., 0] * k, yy + 흐[..., 1] * k, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        return (합 / 13 + .5).astype(np.uint8).tobytes()
    with ThreadPoolExecutor(4) as ex:
        for i in range(0, len(장), 12): [q.stdin.write(x) for x in ex.map(하나, range(i, min(i + 12, len(장))))]
    q.stdin.close()
    if q.wait(): raise RuntimeError("흐림 저장 실패")
    os.replace(새, p)

if __name__ == "__main__":
    명령 = (sys.argv[1:] or [""])[0]
    if 명령 == "찾기":
        for n, xs in 후보찾기().items(): print(f"컷 {n}: " + (" / ".join(f"{g}({말})" for g, 말 in xs.items()) or "없음"))
    elif 명령 == "검사": sys.exit(bool(검사()))
    else: sys.exit("쓰는 법은 이 파일 첫머리를 본다")
