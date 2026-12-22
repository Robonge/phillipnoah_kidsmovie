# 클링으로 만든 컷을 주고받고 컷 길이에 맞추는 스크립트(작업 폴더에서 실행). 클링을 부르는 일은 Codex가 커넥터로 한다
# 모델: 할일의 "모델"이 "4.0"(기본. 시작 그림 + 프리비즈 영상 + 인물 그림)이나 "4.5"(시작 그림만, 있으면 끝 그림도)
# python 도구/클링.py 프롬프트 [컷...]                할일.json의 영어에 이동·소리 글을 붙여 보낼 글을 만들고 검사한다. 사용자가 보자고 할 때 쓸 우리말 확인판 프롬프트_확인_N.jpg도 그린다
# python 도구/클링.py 승인 컷...                     사용자가 시작 그림과 크레딧을 좋다고 한 컷을 적는다. 그 뒤 시작 그림이나 길이가 바뀌면 보내지 않는다
# python 도구/클링.py 보내기 컷...                   승인한 컷만 올릴 파일의 순서와 클링에 보낼 값을 보여준다
# python 도구/클링.py 올리기 파일 주소 표 [컷]         file_upload가 준 uploadUrl과 ticket으로 그림이나 프리비즈를 올리고 답을 보여준다. 인물 기준 그림처럼 이름에 컷 번호가 없으면 컷을 적는다
# python 도구/클링.py 받기 초안 4=주소 5=주소          받은 영상을 원본/후보/컷04_1.mp4 … 로 둔다. 같은 컷을 다시 뽑으면 컷04_2.mp4가 된다
# python 도구/클링.py 후보듣기 [컷...]                후보마다 대본대로 말했는지 받아쓴다(기록은 남기지 않는다)
# python 도구/클링.py 후보영상 [컷...]                컷마다 후보를 차례로 이은 후보_비교.mp4를 만든다(다시 뽑은 컷을 견줄 때)
# python 도구/클링.py 고르기 4=2 5=1                 쓰기로 한 후보를 그 컷의 영상으로 쓴다
# python 도구/클링.py 받기 확정 4=주소                4.5의 1080p 확정본을 받아 컷 길이에 맞춘다
# python 도구/클링.py 맞추기 [컷...]                  대본의 길이나 할일.json의 파일시작을 바꾼 뒤 받은 영상에서 다시 자른다
# python 도구/클링.py 듣기 [컷...]                    받은 영상을 받아써서 대본과 맞는지 보고, 말이 나오는 시각을 07_소리/말시각.json에 적는다
import difflib, hashlib, io, json, math, os, re, shutil, subprocess, sys, tempfile
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from 대본 import 대본읽기, 작품, 다듬기, 파일시작

폴더 = 작품 / "08_컷_영상/클링"; 원본 = 폴더 / "원본"
대본 = 대본읽기(); 컷표 = {c["번호"]: c for c in 대본["컷"]}
받아쓰기모델 = Path(os.environ.get("WHISPER_MODEL") or Path.home() / ".cache/whisper/ggml-large-v3-turbo-q5_0.bin")
def 실행(*a, cwd=None): return subprocess.run([str(x) for x in a], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=cwd)
def 자료(p, 빈): p = 작품 / p; return json.loads(p.read_text(encoding="utf-8")) if p.exists() else 빈

def 막힘(c, x):                       # 보낼 준비가 안 된 까닭. 없으면 빈 글
    if not x.get("프롬프트") or x["프롬프트"] != 보낼글(c, x): return f"보낼 글이 없거나 글을 고친 뒤 다시 만들지 않았다. python 도구/클링.py 프롬프트 {c}"
    return "" if x.get("승인") == 승인값(c, x) else "사용자가 이 시작 그림과 크레딧을 아직 확인하지 않았다. 시작 그림 검수 → 승인 순서로 한다"

def 올리기(파일, 주소, 표, 컷=None):           # 파일 이름은 보내지 않는다
    번 = 컷 or next(iter(re.findall(r"^컷(\d+)(?=[_.])", Path(파일).name)), None); 말 = 막힘(int(번), 할일읽기().get(str(int(번)), {})) if 번 else "컷 번호를 함께 적는다"
    if 말: print(f"[막힘] {Path(파일).name}: {말}"); return 1
    이름, 종류 = ("guide.mp4", "video/mp4") if Path(파일).suffix.lower() == ".mp4" else ("frame.png", "image/png")
    r = 실행("curl", "-sS", "--fail-with-body", "-m", 120, "--form-string", f"ticket={표}", "-F", f"file=@{파일};filename={이름};type={종류}", 주소); print(r.stdout or r.stderr); return r.returncode

def 보내기(번호):                     # 커넥터에 넣을 값. <파일> 자리에는 올린 뒤 받은 주소를 넣는다
    d, 나쁨 = 할일읽기(), 0
    for c in 번호:
        x = d.get(str(c), {}); 말 = 막힘(c, x)
        if 말: print(f"[막힘] 컷 {c}: {말}"); 나쁨 = 1; continue
        칸 = lambda p: f"<{p.relative_to(작품).as_posix()}>"
        if 사영(x): 값 = {"tool": "omni_ref_video", "model": "kling-video-v4_0", "resolution": "1080p", "inputs": {**{f"image_{i}": 칸(p) for i, (p, _) in enumerate(그림차례(c, x), 1)}, "video_1": 칸(프리비즈(c))}}
        else: 값 = {"tool": "image_to_video", "model": "kling-video-v4_5_preview", "resolution": "480p", "inputs": {"first_image": 칸(시작그림(c)), **({"tail_image": 칸(끝그림(c))} if 끝그림(c).exists() else {})}}
        print(f"--- 컷 {c}\n{json.dumps(값 | {'duration': x['초'], 'aspect_ratio': '16:9', 'imageCount': x.get('번수', 1), 'prompt': x['프롬프트']}, ensure_ascii=False, indent=1)}")
    return 나쁨

def 소리글(c):                       # 길면 영상 품질이 떨어지므로 짧게 쓴다. 목소리 설명은 모든 컷에 똑같은 글로 들어가야 목소리가 덜 달라진다
    줄들, 목소리 = 컷표[c].get("대사", []), 대본.get("목소리", {}); 글 = ["All speech in Korean, exactly these words:"] if 줄들 else ["No speech."]
    for 줄 in 줄들: 글.append(f"{'Off-screen narrator' if 줄['누가'] == '내레이션' else 'Off-screen voice, speaker not visible' if 줄.get('화면밖') else 줄['누가']} ({목소리.get(줄['누가'], {}).get('영어', '')}): \"{줄['글']}\"")
    if 컷표[c].get("효과음"): 글.append(f"Sounds: {', '.join(v['영어'] for v in 컷표[c]['효과음'])}.")
    return "\n".join(글 + ["No music, no subtitles."])

할일파일 = 폴더 / "할일.json"
def 할일읽기(): return json.loads(할일파일.read_text(encoding="utf-8")) if 할일파일.exists() else {}
def 할일쓰기(d): 폴더.mkdir(parents=True, exist_ok=True); 할일파일.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
def 사영(x): return str(x.get("모델", "4.0")) == "4.0"        # 4.0만 프리비즈 영상을 받는다. 4.5는 시작 그림과 글로만 움직인다
def 시작그림(c): return 작품 / f"08_컷_영상/시작그림/컷{c:02d}_첫.png"
def 끝그림(c): return 작품 / f"08_컷_영상/시작그림/컷{c:02d}_끝.png"             # 4.5에서만, 그려 두었을 때만 쓴다
def 프리비즈(c): return 작품 / f"08_컷_영상/프리비즈/컷{c:02d}.mp4"          # python 도구/미리보기.py 클링 N 으로 만든다(1280×720, 글자 없음)
def 장소그림(x): return 작품 / x["장소그림"] if x.get("장소그림") else None      # 시작 그림에 장소가 보이므로 보통은 넣지 않는다. 카메라가 움직여 새로 드러나는 곳이 있을 때만 그곳만 담은 그림을 적는다
def 인물그림(x):                     # [(파일, 영어 이름, 우리말 이름)]
    표 = {a["이름"]: a for a in 자료("02_주인공_기준/등장인물.json", [])}
    return [(작품 / "02_주인공_기준" / 표[n]["기준"], 표[n].get("영어", ""), n) if n in 표 else (None, "", n) for n in x.get("인물", [])]
def 그림차례(c, x):                   # 4.0에 줄 그림 [(파일, 무엇인지)]. 이 순서가 @Image1, 2, 3이다. 인물 → 장소(있으면) → 시작 그림
    묶음 = {}; [묶음.setdefault(p, []).append(영) for p, 영, _ in 인물그림(x)]            # 한 시트에 여럿이 있으면 그림 하나로 센다
    return [(p, f"shows {' and '.join(영들)}") for p, 영들 in 묶음.items()] + ([(장소그림(x), f"shows {x.get('장소설명', 'the place')}")] if 장소그림(x) else []) + ([(시작그림(c), "is the first frame")] if 시작그림(c).exists() else [])
def 몸짓필요(c):                     # 프리비즈에서 상자의 높이·띄움이 바뀌거나 안겨 가는 인물(앉기, 뛰기, 미끄럼, 쪼그리기, 안기기). 상자는 이런 몸짓을 못 보여주므로 글로 적어야 한다
    p = 작품 / "05_대본/미리보기.json"
    if not p.exists(): return []
    d = json.loads(p.read_text(encoding="utf-8")); k = next((q for q in d["컷"] if q["번호"] == c), {}); 이름 = []; 뜸 = {a["번호"] for a in 자료("02_주인공_기준/등장인물.json", []) if a.get("이동") in ("날개", "헤엄", "떠다님")}      # 늘 떠 있는 인물은 띄움이 몸짓이 아니다
    for n, 점 in k.get("움직임", {}).items():
        if n in d.get("인물", {}) and any(q.get("띄움", 0) and n not in 뜸 or q.get("따라") or q.get("높이", 1) != 1 for q in 점): 이름.append(d["인물"][n]["이름"])
    return 이름
걸음 = [(.3, "걷기", "walks"), (1.0, "빠른 걸음", "walks briskly"), (1.8, "달리기", "runs")]     # 키에 견준 초속(키/초) 문턱. 미리보기.py 검사와 같은 값
발 = {"두 발": " on two legs", "네 발": " on four paws"}
느긋 = re.compile("느긋|천천히|살금|어슬렁|터벅|산책|조심조심")
def 이동(c):                         # 프리비즈 이동 구간마다 이동 방식을 자동으로 정한다 [(이름, 종류, 영어, 키당 빠르기)]. 인물의 기본 방식은 등장인물.json '이동'(두 발, 네 발, 날개, 헤엄)
    p, q = 작품 / "05_대본/미리보기.json", 작품 / "02_주인공_기준/등장인물.json"
    if not p.exists(): return []
    d = json.loads(p.read_text(encoding="utf-8")); k = next((x for x in d["컷"] if x["번호"] == c), {}); 표 = {a["번호"]: a for a in json.loads(q.read_text(encoding="utf-8"))} if q.exists() else {}; 결과 = []
    for n, 점 in k.get("움직임", {}).items():
        if n not in d.get("인물", {}): continue
        영, 기본 = 표.get(n, {}).get("영어", d["인물"][n]["이름"]), 표.get(n, {}).get("이동", "두 발"); 구간 = []
        for a, b in zip(점, 점[1:]):
            if a.get("따라") or b.get("따라") or "자리" not in a or "자리" not in b or b["t"] <= a["t"]: continue      # 안겨 가는 인물은 안은 인물의 걸음을 따른다
            v = math.dist(a["자리"], b["자리"]) / (b["t"] - a["t"]) / d["인물"][n].get("키", 1)
            if v < 걸음[0][0]: continue
            if 기본 == "날개": 종, 말 = "날기", "flies, flapping its wings"
            elif 기본 == "헤엄": 종, 말 = "헤엄", "swims"
            elif 기본 == "떠다님": 종, 말 = "떠다니기", "floats softly through the air"
            elif max(a.get("띄움", 0), b.get("띄움", 0)) or min(a.get("높이", 1), b.get("높이", 1)) < 1: continue    # 높이가 바뀌는 몸짓(오르기, 웅크려 가기)은 '몸짓' 칸이 맡는다
            else: 종, 말 = next((종, 말 + 발.get(기본, "") + " with real steps") for 문턱, 종, 말 in reversed(걸음) if v >= 문턱)
            if 구간 and 구간[-1][1] == 종 and a["t"] - 구간[-1][4] < .5: 구간[-1][3] = max(구간[-1][3], v); 구간[-1][4] = b["t"]
            else: 구간.append([d["인물"][n]["이름"], 종, 말, v, b["t"], a["t"]])
        구간 = [q for q in 구간 if q[4] - q[5] >= .4] or 구간      # 아주 짧은 구간은 뺀다
        결과 += [(이, 종, f"{영} {말} ({s:g}-{e:g}s)", v) for 이, 종, 말, v, e, s in 구간]
    return 결과
def 몸짓글(c):                       # 스토리라인에 컷마다 적은 몸짓(부위·범위·속도 한 줄)
    p = 작품 / "05_대본/스토리라인.json"
    return next((q.get("몸짓", "") for q in json.loads(p.read_text(encoding="utf-8"))["컷"] if q["번호"] == c), "") if p.exists() else ""
몸짓규칙 = "Every character moves in its own natural way, feet really stepping when walking or running, wings flapping when flying, never gliding. Perform body motions as written below. Movements are continuous and natural, not stiff."
def 앞글(c, x):                       # 프리비즈는 카메라, 자리, 시간만 맡는다. 몸짓과 이동 방식은 글로 적는다
    if 사영(x):
        처음 = "Open exactly on the first frame image and keep its look, camera and place. " if 시작그림(c).exists() else "Redraw everything to look like the images. "
        글 = " ".join(f"@Image{i} {말}." for i, (_, 말) in enumerate(그림차례(c, x), 1)) + f" {처음}@Video1 is a plain block animation: follow it only for the camera, where each character goes and when. The blocks are stand-ins, never copy their shape. {몸짓규칙}"
    else: 글 = f"Open exactly on the first image and keep its look, camera and place. {몸짓규칙}"
    return 글 + (f" How they move: {'; '.join(q[2] for q in 이동(c))}." if 이동(c) else "")
def 보낼글(c, x): return f"{앞글(c, x)}\nOne continuous shot. {x['영어'].strip()}\n{소리글(c)}"
겉모습 = re.compile(r"\b(red|orange|yellow|green|blue|purple|pink|white|black|brown|gr[ae]y|golden|fluffy|furry|wearing|dress(?:ed)?|skirt|shirt|jacket|pants|shoes|hat|cap|scarf|ribbon)\b", re.I)
def 승인값(c, x):                    # 사용자는 시작 그림과 크레딧을 확인한다. 그림, 모델, 길이, 번수가 바뀌면 다시 확인받는다
    return ["4.0" if 사영(x) else "4.5", x["초"], x.get("번수", 1)] + [hashlib.sha1(p.read_bytes()).hexdigest()[:10] for p in ([시작그림(c)] if 사영(x) else [시작그림(c), 끝그림(c)]) if p.exists()]
def 우리말글(c):                     # 사람이 볼 소리 설명
    줄들, 목소리 = 컷표[c].get("대사", []), 대본.get("목소리", {}); 글 = [f"{줄['누가']}{', 화면 밖' if 줄.get('화면밖') else ''} ({목소리.get(줄['누가'], {}).get('우리말', '')}): \"{줄['글']}\"" for 줄 in 줄들] or ["대사 없음"]
    return "\n".join(글 + ([f"효과음: {', '.join(v['우리말'] for v in 컷표[c]['효과음'])}"] if 컷표[c].get("효과음") else ["효과음 없음"]))

def 검사(c, x):                       # ([고칠 것], [확인])
    고칠 = [f"{k} 없음" for k in ("우리말", "영어", "초") if not x.get(k)]; 볼 = []; L = 컷표[c]["길이"]
    if str(x.get("모델", "4.0")) not in ("4.0", "4.5"): 고칠.append("모델은 4.0이나 4.5만 쓴다")
    if 고칠: return 고칠, 볼
    if x["초"] < 3: 고칠.append("클링은 3초부터다. 대본의 길이를 3초 이상으로")
    if 사영(x):
        if not x.get("인물"): 고칠.append("'인물'이 비어 있음")
        고칠 += [f"등장인물.json에 {n}의 기준 그림이나 '영어' 이름이 없음" for p, 영, n in 인물그림(x) if not p or not p.exists() or not 영]
        if not 프리비즈(c).exists(): 고칠.append(f"글자 없는 프리비즈가 없음(python 도구/미리보기.py 클링 {c})")
        if x["초"] != L: 고칠.append(f"초({x['초']})와 대본의 길이({L})가 같아야 함(프리비즈 길이를 따른다)")
        if not 시작그림(c).exists() and not 장소그림(x): 고칠.append("시작 그림이 없음. 시작 그림을 그리지 못한 컷이면 '장소그림'을 적는다")
    else:
        if not 시작그림(c).exists(): 고칠.append("시작 그림이 없음")
        if 끝그림(c).exists() and x["초"] != L or x["초"] < L: 고칠.append(f"초({x['초']})가 대본의 길이({L})와 맞지 않음. 끝 그림이 있으면 같게, 없으면 같거나 길게")
        볼.append("4.5는 프리비즈 영상을 받지 않는다. 누가 어디로 가는지 영어에 적었는지 본다")
    if 장소그림(x): 고칠 += [] if 장소그림(x).exists() else [f"장소 그림이 없음({x['장소그림']})"]; 볼.append(f"장소 그림 {장소그림(x).name}에 그 컷 화면에 나오는 것만 있는지 연다")
    if 말 := sorted({m.lower() for m in 겉모습.findall(x["영어"])}): 볼.append(f"생김새를 적은 것 같음({', '.join(말)}). 캐릭터의 색, 옷, 외형이면 뺀다")
    if 몸짓글(c): 볼.append(f"몸짓 '{몸짓글(c)}'이 영어에 들어갔는지 본다")
    elif 누 := 몸짓필요(c): 고칠.append(f"프리비즈에서 {', '.join(누)}의 높이·띄움이 바뀌거나 안겨 간다(앉기, 뛰기, 미끄럼 등). 스토리라인에 '몸짓'을 적고 영어에도 넣는다")
    빠른 = [q for q in 이동(c) if q[1] in ("빠른 걸음", "달리기")]; 이야기 = next((" ".join(str(s.get(k, "")) for k in ("감정", "글", "몸짓")) for s in 자료("05_대본/스토리라인.json", {"컷": []})["컷"] if s["번호"] == c), "")
    if 빠른 and 느긋.search(이야기 + x["우리말"]): 고칠.append(f"이야기는 느긋한데 프리비즈에서 {', '.join(f'{q[0]}가 {q[1]}(키당 {q[3]:.1f})' for q in 빠른)}. 프리비즈 시간을 늘리거나 거리를 줄인다")
    if 이동(c): 볼.append(f"이동 {' / '.join(f'{q[0]} {q[1]}' for q in 이동(c))}")
    if len(x["영어"].split()) > 30: 고칠.append(f"영어가 {len(x['영어'].split())}단어(30단어 안으로 줄인다)")
    return 고칠, 볼

def 첫화면(c, x):                     # 확인판에 넣을 그림. 시작 그림이 없으면 프리비즈 첫 화면
    if 시작그림(c).exists(): return Image.open(시작그림(c))
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(프리비즈(c)), "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True)
    return Image.open(io.BytesIO(r.stdout))

def 프롬프트(번호):                   # 보낼 영어 글을 만들어 적고, 같은 뜻의 우리말을 첫 화면 그림과 함께 그린다
    d, 카드들, 나쁨 = 할일읽기(), [], 0; 폭, 굵은, 본, 작은 = 1080, *[ImageFont.truetype(f, s) for f, s in (("malgunbd.ttf", 34), ("malgun.ttf", 30), ("malgun.ttf", 23))]
    def 나눔(글, f, w):
        줄들 = []
        for 문단 in 글.split("\n"):
            줄 = ""
            for 말 in 문단.split(" "):
                if 줄 and f.getlength(줄 + " " + 말) > w: 줄들.append(줄); 줄 = 말
                else: 줄 = f"{줄} {말}".strip()
            줄들.append(줄)
        return 줄들
    for c in 번호:
        x = d.get(str(c), {}); 고칠, 볼 = 검사(c, x); [print(f"[고칠 것] 컷 {c}: {말}") for 말 in 고칠]; [print(f"[확인] 컷 {c}: {말}") for 말 in 볼]
        if 고칠: 나쁨 = 1; x.pop("프롬프트", None); continue
        x["프롬프트"] = 보낼글(c, x); 설명, 글 = 나눔(x["우리말"], 본, 폭 - 500), 나눔(우리말글(c), 작은, 폭 - 80); 위 = max(236, 52 + 42 * len(설명)); 높이 = 위 + 33 * len(글) + 74
        im = Image.new("RGB", (폭, 높이), "white"); t = ImageDraw.Draw(im); t.text((460, 18), f"컷 {c}", font=굵은, fill="#1d5fb0"); t.text((460 + 굵은.getlength(f"컷 {c}  "), 24), f"클링 {'4.0' if 사영(x) else '4.5'} · {컷표[c]['길이']:g}초 · {x.get('번수', 1)}번 뽑기", font=작은, fill="#77746c")
        im.paste(첫화면(c, x).convert("RGB").resize((420, 236), Image.LANCZOS), (20, 20))
        for i, 줄 in enumerate(설명): t.text((460, 70 + 42 * i), 줄, font=본, fill="black")
        t.rounded_rectangle((20, 위 + 32, 폭 - 20, 높이 - 10), 10, fill="#f3f2ee")
        for i, 줄 in enumerate(글): t.text((40, 위 + 42 + 33 * i), 줄, font=작은, fill="#333333")
        카드들.append((c, im))
    print(f"보낼 수 있는 컷 {len(카드들)}개, 모두 {sum(d[str(c)]['초'] * d[str(c)].get('번수', 1) for c, _ in 카드들)}초")
    할일쓰기(d); [p.unlink() for p in 폴더.glob("프롬프트_확인_*.jpg")]
    for n, i in enumerate(range(0, len(카드들), 5), 1):
        묶음 = 카드들[i:i + 5]; 판 = Image.new("RGB", (폭, sum(im.height + 8 for _, im in 묶음)), "#c9c6bd"); y = 0
        for _, im in 묶음: 판.paste(im, (0, y)); y += im.height + 8
        판.save(폴더 / f"프롬프트_확인_{n}.jpg", quality=88); print(f"08_컷_영상/클링/프롬프트_확인_{n}.jpg (컷 {', '.join(str(c) for c, _ in 묶음)})")
    return 나쁨

def 승인(번호):
    d = 할일읽기(); 없음 = [c for c in 번호 if not d.get(str(c), {}).get("프롬프트")]
    if 없음 or not 번호: print(f"[막힘] 프롬프트를 아직 만들지 않은 컷: {없음}" if 없음 else "승인할 컷 번호를 적는다"); return 1
    for c in 번호: d[str(c)]["승인"] = 승인값(c, d[str(c)])
    할일쓰기(d); print("승인한 컷:", ", ".join(map(str, 번호)), "· 남은 컷:", ", ".join(str(c) for c in sorted(컷표) if not (x := d.get(str(c), {})).get("프롬프트") or x.get("승인") != 승인값(c, x)) or "없음"); return 0

def 받은영상(c): return next((q for q in (원본 / f"컷{c:02d}_확정.mp4", 원본 / f"컷{c:02d}_초안.mp4") if q.exists()), None)

def 맞추기(c):                       # 확정본이 있으면 확정본, 없으면 초안에서 화면(mp4)과 소리(wav)를 자른다
    p = 받은영상(c)
    if not p: return c, "받은 영상이 없음"
    시작, L = 파일시작(c), 컷표[c]["길이"]
    있음 = float(실행("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration", "-of", "csv=p=0", p).stdout.strip().strip(",") or 0)
    if 시작 + L > 있음 + .03: return c, f"영상이 {시작 + L - 있음:.2f}초 모자람(받은 영상 {있음:.2f}초). 파일시작을 줄이거나 더 길게 다시 만든다"
    r = 실행("ffmpeg", "-v", "error", "-y", "-ss", 시작, "-i", p, "-an", "-vf", "fps=24,scale=1920:1080:force_original_aspect_ratio=increase:out_color_matrix=bt709:out_range=tv,crop=1920:1080,setsar=1,format=yuv420p", "-frames:v", round(L * 24),
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:v", "libx264", "-crf", 16, "-preset", "fast", 폴더 / f"컷{c:02d}.mp4")
    if r.returncode: return c, r.stderr.strip()
    r = 실행("ffmpeg", "-v", "error", "-y", "-ss", 시작, "-i", p, "-vn", "-ar", 48000, "-ac", 2, "-t", L + .3, 폴더 / f"컷{c:02d}.wav")
    if r.returncode: return c, "영상에 소리가 없음. 소리를 켜고 다시 만든다"
    print(f"컷 {c}: {p.stem.split('_')[1]}에서 {시작:g}초부터 {L}초"); return c, ""

후보 = 원본 / "후보"
def 후보들(c): return sorted(후보.glob(f"컷{c:02d}_*.mp4"), key=lambda p: int(p.stem.split("_")[1]))
def 바꿔놓기(새, c, 종류):              # 새 초안을 쓰면 예전 확정본도 더는 맞지 않으므로 함께 치운다
    for k in (["초안", "확정"] if 종류 == "초안" else ["확정"]):
        옛 = 원본 / f"컷{c:02d}_{k}.mp4"
        if 옛.exists():
            (원본 / "이전버전").mkdir(exist_ok=True); n = 1
            while (원본 / f"이전버전/{옛.stem}_v{n}.mp4").exists(): n += 1
            옛.replace(원본 / f"이전버전/{옛.stem}_v{n}.mp4")
    새.replace(원본 / f"컷{c:02d}_{종류}.mp4")

def 받기(종류, 짝들):
    후보.mkdir(parents=True, exist_ok=True); 짝 = []; 다음 = {}
    for x in 짝들:
        a, u = x.split("=", 1); c = int(a); 다음[c] = 다음.get(c, max([int(p.stem.split("_")[1]) for p in 후보들(c)], default=0)) + 1; 짝.append((c, u, 다음[c]))
    def 하나(x):
        c, u, n = x; 새 = 후보 / f"컷{c:02d}_{n}.받는중"
        r = 실행("curl", "-sSfL", "-m", 280, "-o", 새, u)
        if r.returncode: 새.unlink(missing_ok=True); return c, f"{n}번 후보를 받지 못함 {r.stderr.strip()}"
        if 종류 == "초안": 새.replace(후보 / f"컷{c:02d}_{n}.mp4"); print(f"컷 {c}: {n}번 후보"); return c, ""
        바꿔놓기(새, c, 종류); return 맞추기(c)
    with ThreadPoolExecutor(4) as ex: return list(ex.map(하나, 짝))

def 고르기(짝들):
    d, 결과 = 할일읽기(), []
    for c, n in (map(int, x.split("=", 1)) for x in 짝들):
        p = 후보 / f"컷{c:02d}_{n}.mp4"
        if not p.exists(): 결과.append((c, f"{n}번 후보가 없음")); continue
        임시 = 원본 / f"컷{c:02d}.고른것"; shutil.copy2(p, 임시); 바꿔놓기(임시, c, "초안"); d.setdefault(str(c), {})["고른후보"] = n; 할일쓰기(d)
        if 사영(d[str(c)]): shutil.copy2(원본 / f"컷{c:02d}_초안.mp4", 원본 / f"컷{c:02d}_확정.mp4")      # 4.0은 초안과 확정이 따로 없어 고른 것이 곧 확정본이다
        결과.append(맞추기(c))
    return 결과

def 후보영상(번호):                    # 컷마다 1번, 2번, 3번 후보를 차례로 잇는다. 후보마다 소리가 다르므로 나란히 놓지 않는다
    글꼴 = ImageFont.truetype("malgunbd.ttf", 26); 할것 = []
    with tempfile.TemporaryDirectory() as 임시:
        for c in 번호:
            할것 += [(c, f"컷 {c} · {p.stem.split('_')[1]}번", p) for p in 후보들(c)]
            if not 후보들(c): print(f"[알림] 컷 {c}: 클링 후보가 없음")
        def 하나(x):
            i, (c, 이름, p) = x; 띠 = Path(임시) / f"{i}.png"; w = int(글꼴.getlength(이름)) + 28; im = Image.new("RGB", (w, 44), "white"); ImageDraw.Draw(im).text((14, 22), 이름, font=글꼴, fill="black", anchor="lm"); im.save(띠); 나감 = Path(임시) / f"{i}.mp4"
            소리 = bool(실행("ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", p).stdout.strip())
            r = 실행("ffmpeg", "-v", "error", "-y", "-i", p, "-i", 띠, "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-filter_complex", "[0:v]fps=24,scale=854:480:force_original_aspect_ratio=increase,crop=854:480,setsar=1[v];[v][1:v]overlay=12:12,format=yuv420p[o]", "-map", "[o]", "-map", "0:a:0" if 소리 else "2:a", "-shortest", "-c:v", "libx264", "-crf", 23, "-preset", "fast", "-c:a", "aac", "-ar", 48000, "-ac", 2, 나감)
            return 이름, 나감, r.stderr.strip() if r.returncode else ""
        with ThreadPoolExecutor(4) as ex: 된 = list(ex.map(하나, enumerate(할것)))
        for 이름, _, 말 in 된:
            if 말: print(f"[고칠 것] {이름}: {말}")
        if not 된 or any(말 for *_, 말 in 된): return 1
        목록 = Path(임시) / "목록.txt"; 목록.write_text("".join(f"file '{p.as_posix()}'\n" for _, p, _ in 된), encoding="utf-8"); 출력 = 폴더 / "후보_비교.mp4"
        r = 실행("ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", 0, "-i", 목록, "-c", "copy", "-movflags", "+faststart", 출력)
        if r.returncode: print(r.stderr.strip()); return 1
    print(f"08_컷_영상/클링/후보_비교.mp4 · {len(된)}개"); return 0

def 받아쓰기(p):                     # [(시작, 끝, 글)]. 이 컴퓨터 안에서만 돌고 소리를 밖으로 보내지 않는다
    r = 실행("ffmpeg", "-v", "error", "-i", p.resolve(), "-vn", "-af", f"aresample=16000,whisper=model={받아쓰기모델.name}:language=ko:queue=60:format=json:destination=-", "-f", "null", "-", cwd=받아쓰기모델.parent)
    if r.returncode: raise RuntimeError(r.stderr.strip()[-300:])
    줄 = [json.loads(x) for x in r.stdout.splitlines() if x.strip().startswith("{")]; return [(x["start"] / 1000, x["end"] / 1000, x["text"]) for x in 줄 if 다듬기(x["text"])]

def 듣기(c, p=None):
    p = p or 받은영상(c)
    if not p: return c, None, ["받은 영상이 없음"]
    줄들 = 컷표[c].get("대사", []); 말 = []; 들은, 시각 = "", []
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-f", "f32le", "-ar", "16000", "-ac", "1", "-"], capture_output=True); x = np.frombuffer(r.stdout, np.float32)
    if len(x) < 1600: return c, None, ["영상에 소리가 없음. 소리를 켜고 다시 만든다"]
    칸 = 320; e = np.sqrt((x[:len(x) // 칸 * 칸].reshape(-1, 칸) ** 2).mean(1)) + 1e-5; 조각들 = 받아쓰기(p) if e.max() > .004 else []
    for s, 끝, 글 in 조각들:
        글 = 다듬기(글); a, b = int(s * 50), max(int(끝 * 50), int(s * 50) + 1); 큰 = np.flatnonzero(e[a:b] > e[a:b].max() * .12) if len(e[a:b]) else []
        if len(큰): s, 끝 = (a + 큰[0]) / 50, (a + 큰[-1] + 1) / 50                                  # 받아쓰기 시각은 앞뒤 조용한 곳까지 잡으므로 실제 소리가 나는 곳으로 좁힌다
        시각 += [(s + (끝 - s) * i / len(글), s + (끝 - s) * (i + 1) / len(글)) for i in range(len(글))]; 들은 += 글
    대본글 = "".join(다듬기(줄["글"]) for 줄 in 줄들); 짝 = {}
    for m in difflib.SequenceMatcher(None, 들은, 대본글, autojunk=False).get_matching_blocks(): 짝.update({m.b + i: m.a + i for i in range(m.size)})
    자리, 결과 = 0, []
    for 줄 in 줄들:
        n = len(다듬기(줄["글"])); 맞은 = [짝[i] for i in range(자리, 자리 + n) if i in 짝]; 자리 += n
        if len(맞은) < max(n * .8, 1): 말.append(f"대본 \"{줄['글']}\"과 다르게 들림({len(맞은)}/{n}자)")
        if len(맞은) >= max(n * .5, 1): 결과.append({"글": 줄["글"], "시작": round(시각[맞은[0]][0], 2), "끝": round(시각[맞은[-1]][1], 2)})
    부드 = np.convolve(e, np.ones(9) / 9, "same")
    for 앞, 뒤 in zip(결과, 결과[1:]):                              # 받아쓰기는 두 줄을 한 덩어리로 주기도 한다. 두 줄이 만나는 곳 둘레에서 가장 조용한 순간을 경계로 삼는다
        둘 = sorted((앞["끝"], 뒤["시작"])); 폭 = .1 if 둘[1] - 둘[0] > .05 else .8                  # 한 덩어리였으면 넓게 찾는다
        a, b = int(max(둘[0] - 폭, 앞["시작"]) * 50), int(min(둘[1] + 폭, 뒤["끝"]) * 50) + 1; q = a + int(np.argmin(부드[a:b])); 큰 = e > e[a:b].max() * .12
        앞["끝"] = round((a + (np.flatnonzero(큰[a:q + 1])[-1] if 큰[a:q + 1].any() else 0) + 1) / 50, 2); 뒤["시작"] = round((q + (np.flatnonzero(큰[q:b])[0] if 큰[q:b].any() else 0)) / 50, 2)
    if len(들은) > len(대본글) * 1.25 + 2: 말.append("대본에 없는 말이 더 들림")
    if 줄들 and 들은: print(f"컷 {c}: 들은 말 \"{' / '.join(g.strip() for _, _, g in 조각들)}\"")
    말속 = np.zeros(len(e), bool)
    for q in 결과: 말속[int(q["시작"] * 50):int(q["끝"] * 50) + 5] = True
    큰소리 = []
    for i in range(10, len(e)):
        if not 말속[i] and e[i] > .02 and e[i] > 3 * np.median(e[i - 10:i]) and (not 큰소리 or i / 50 - 큰소리[-1] > .4): 큰소리.append(round(i / 50, 2))
    if len(결과) < len(줄들): 결과 = []
    elif 줄들:
        필요 = 결과[-1]["끝"] - 파일시작(c) + .4
        if 필요 > 컷표[c]["길이"] + .05: 말.append(f"말이 길어 컷 길이를 {math.ceil(필요)}초로 늘려야 함(지금 {컷표[c]['길이']}초). 프리비즈 길이도 맞춰 그 길이로 다시 만들어야 함")
    return c, {"줄": 결과, "큰소리": 큰소리}, 말

def 듣고적기(번호):
    if not 받아쓰기모델.exists(): print(f"[막힘] 받아쓰기 모델이 없음: {받아쓰기모델}. scripts/설치점검.ps1에 나온 방법으로 받는다"); return 1
    p = 작품 / "07_소리/말시각.json"; p.parent.mkdir(exist_ok=True); 표 = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}; 나쁨 = 0
    for c in 번호:                   # 받아쓰기는 컴퓨터를 많이 쓰므로 하나씩 한다
        c, 값, 말 = 듣기(c); 나쁨 |= bool(말)
        if 값: 표[str(c)] = 값; p.write_text(json.dumps(표, ensure_ascii=False, indent=1), encoding="utf-8"); print(f"컷 {c}: " + (", ".join(f"{x['시작']}~{x['끝']}초 {x['글']}" for x in 값["줄"]) or "말 없음") + (f" · 큰 소리 {값['큰소리']}" if 값["큰소리"] else ""))
        for x in 말: print(f"[확인] 컷 {c}: {x}")
    return 나쁨

def 후보듣기(번호):
    if not 받아쓰기모델.exists(): print(f"[막힘] 받아쓰기 모델이 없음: {받아쓰기모델}"); return 1
    for c in 번호:
        for p in 후보들(c):
            말 = 듣기(c, p)[2]; print(f"컷 {c} · {p.stem.split('_')[1]}번: {' / '.join(말) or '대본대로 들림'}")
    return 0

def 알리기(결과): [print(f"[고칠 것] 컷 {c}: {말}") for c, 말 in 결과 if 말]; return any(말 for _, 말 in 결과)

if __name__ == "__main__":
    명령, *a = sys.argv[1:] or [""]
    if 명령 == "프롬프트": sys.exit(프롬프트([int(c) for c in a] or sorted(컷표)))
    if 명령 == "승인": sys.exit(승인([int(c) for c in a]))
    if 명령 == "올리기" and len(a) in (3, 4): sys.exit(올리기(*a))
    if 명령 == "보내기" and a: sys.exit(보내기([int(c) for c in a]))
    if 명령 == "받기" and a and a[0] in ("초안", "확정"): sys.exit(알리기(받기(a[0], a[1:])))
    if 명령 == "고르기" and a: sys.exit(알리기(고르기(a)))
    if 명령 == "후보영상": sys.exit(후보영상([int(c) for c in a] or sorted(컷표)))
    if 명령 == "후보듣기": sys.exit(후보듣기([int(c) for c in a] or sorted(컷표)))
    if 명령 == "맞추기": sys.exit(알리기([맞추기(c) for c in [int(c) for c in a] or [c for c in sorted(컷표) if list(원본.glob(f"컷{c:02d}_*.mp4"))]]))
    if 명령 == "듣기": sys.exit(듣고적기([int(c) for c in a] or [c for c in sorted(컷표) if 받은영상(c)]))
    sys.exit("쓰는 법은 이 파일 첫머리를 본다")
