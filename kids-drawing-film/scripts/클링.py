# 클링으로 만든 컷을 주고받고 컷 길이에 맞추는 스크립트(작업 폴더에서 실행). 클링을 부르는 일은 Codex가 커넥터로 한다
# python 도구/클링.py 첫그림 [컷...]                  아스트라 컷의 첫 화면과 끝 화면을 08_컷_영상/클링/그림/에 뽑는다
# python 도구/클링.py 소리글 [컷...]                  클링 프롬프트에 그대로 붙일 대사·내레이션·효과음 글을 대본에서 만든다
# python 도구/클링.py 프롬프트 [컷...]                할일.json의 영어에 소리글을 붙여 보낼 글을 만들고, 사람이 볼 우리말 확인판 프롬프트_확인_N.jpg를 그린다
# python 도구/클링.py 승인 컷...                     사용자가 좋다고 한 컷을 적는다. 승인한 글과 다르면 그림을 올리지 않는다
# python 도구/클링.py 올리기 그림.png 주소 표          file_upload가 준 uploadUrl과 ticket으로 그림을 올리고 답을 보여준다
# python 도구/클링.py 받기 초안 4=주소 4=주소 5=주소   초안을 원본/후보/컷04_1.mp4, 컷04_2.mp4 … 로 받는다. 한 컷에 여러 개를 받을 수 있다
# python 도구/클링.py 후보듣기 [컷...]                후보마다 대본대로 말했는지 받아쓴다(기록은 남기지 않는다)
# python 도구/클링.py 후보영상 [컷...]                컷마다 후보와 아스트라 컷을 차례로 이은 후보_비교.mp4를 만든다
# python 도구/클링.py 고르기 4=2 5=1                 사용자가 고른 후보를 그 컷의 영상으로 쓴다
# python 도구/클링.py 받기 확정 4=주소                1080p 확정본을 받아 컷 길이에 맞춘다
# python 도구/클링.py 맞추기 [컷...]                  대본의 길이나 할일.json의 파일시작을 바꾼 뒤 받은 영상에서 다시 자른다
# python 도구/클링.py 듣기 [컷...]                    받은 영상을 받아써서 대본과 맞는지 보고, 말이 나오는 시각을 07_소리/말시각.json에 적는다
import difflib, json, math, os, re, shutil, subprocess, sys, tempfile
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from 대본 import 대본읽기, 작품, 컷영상, 다듬기, 파일시작

폴더 = 작품 / "08_컷_영상/클링"; 원본 = 폴더 / "원본"
대본 = 대본읽기(); 컷표 = {c["번호"]: c for c in 대본["컷"]}
받아쓰기모델 = Path(os.environ.get("WHISPER_MODEL") or Path.home() / ".cache/whisper/ggml-large-v3-turbo-q5_0.bin")
def 실행(*a, cwd=None): return subprocess.run([str(x) for x in a], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=cwd)

def 첫그림(번호):
    (폴더 / "그림").mkdir(parents=True, exist_ok=True); 나쁨 = 0
    for c in 번호:
        p = 컷영상(c, "아스트라"); 끝 = round(컷표[c]["길이"] * 24) - 1
        r = 실행("ffmpeg", "-v", "error", "-y", "-i", p, "-vf", f"select=eq(n\\,0)+eq(n\\,{끝})", "-fps_mode", "vfr", "-start_number", 0, 폴더 / f"그림/임시{c:02d}_%d.png")
        둘 = [폴더 / f"그림/임시{c:02d}_{i}.png" for i in (0, 1)]
        if r.returncode or not all(q.exists() for q in 둘): print(f"컷 {c}: 아스트라 컷에서 그림을 뽑지 못함 {r.stderr.strip()}"); 나쁨 = 1; continue
        for q, 이름 in zip(둘, ("첫", "끝")): q.replace(폴더 / f"그림/컷{c:02d}_{이름}.png")
        print(f"컷 {c}: 그림/컷{c:02d}_첫.png, 컷{c:02d}_끝.png · 클링에 부탁할 길이: 연기 컷 {max(3, math.ceil(컷표[c]['길이']))}초, 풍경 컷 {max(3, math.ceil(컷표[c]['길이']) + 1)}초")
    return 나쁨

def 올리기(그림, 주소, 표):           # 파일 이름은 보내지 않는다
    번 = re.search(r"컷(\d+)_", Path(그림).name); x = 할일읽기().get(str(int(번[1])), {}) if 번 else {}
    if not x.get("프롬프트") or x.get("승인") != 보낼것(int(번[1]), x): print(f"[막힘] {Path(그림).name}: 사용자가 아직 확인하지 않은 프롬프트다. 프롬프트 → 사용자 확인 → 승인 순서로 한다"); return 1
    r = 실행("curl", "-sS", "--fail-with-body", "-m", 120, "--form-string", f"ticket={표}", "-F", f"file=@{그림};filename=frame.png;type=image/png", 주소); print(r.stdout or r.stderr); return r.returncode

def 소리글(c):                       # 길면 영상 품질이 떨어지므로 짧게 쓴다. 목소리 설명은 모든 컷에 똑같은 글로 들어가야 목소리가 덜 달라진다
    줄들, 목소리 = 컷표[c].get("대사", []), 대본.get("목소리", {}); 글 = ["All speech in Korean, exactly these words:"] if 줄들 else ["No speech."]
    for 줄 in 줄들: 글.append(f"{'Off-screen narrator' if 줄['누가'] == '내레이션' else 줄['누가']} ({목소리.get(줄['누가'], {}).get('영어', '')}): \"{줄['글']}\"")
    if 컷표[c].get("효과음"): 글.append(f"Sounds: {', '.join(v['영어'] for v in 컷표[c]['효과음'])}.")
    return "\n".join(글 + ["No music, no subtitles."])

할일파일 = 폴더 / "할일.json"
def 할일읽기(): return json.loads(할일파일.read_text(encoding="utf-8")) if 할일파일.exists() else {}
def 할일쓰기(d): 할일파일.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
def 보낼글(c, x): return f"One continuous shot. {x['영어'].strip()}\n{소리글(c)}"
def 끝그림(x): return x.get("종류") == "연기"              # 연기 컷은 밑그림(아스트라 컷)의 첫 화면과 끝 화면을 둘 다 준다. 풍경 컷은 첫 화면만 준다
겉모습 = re.compile(r"\b(red|orange|yellow|green|blue|purple|pink|white|black|brown|gr[ae]y|golden|fluffy|furry|wearing|dress(?:ed)?|skirt|shirt|jacket|pants|shoes|hat|cap|scarf|ribbon)\b", re.I)
def 보낼것(c, x): return [x["초"], x["종류"], x.get("번수", 3), x["우리말"], 보낼글(c, x)]          # 승인 뒤에 글, 대사, 길이, 끝그림이 바뀌면 다시 확인받게 한다
def 우리말글(c):                     # 사람이 볼 소리 설명
    줄들, 목소리 = 컷표[c].get("대사", []), 대본.get("목소리", {}); 글 = [f"{줄['누가']} ({목소리.get(줄['누가'], {}).get('우리말', '')}): \"{줄['글']}\"" for 줄 in 줄들] or ["대사 없음"]
    return "\n".join(글 + ([f"효과음: {', '.join(v['우리말'] for v in 컷표[c]['효과음'])}"] if 컷표[c].get("효과음") else ["효과음 없음"]))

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
        x = d.get(str(c), {}); 그림들 = [폴더 / f"그림/컷{c:02d}_{k}.png" for k in (["첫", "끝"] if 끝그림(x) else ["첫"])]
        빠짐 = [k for k in ("우리말", "영어", "초") if not x.get(k)] + [q.name for q in 그림들[:1] if not q.exists()]; 끝없음 = len(그림들) > 1 and not 그림들[1].exists()
        if 빠짐: print(f"[고칠 것] 컷 {c}: {', '.join(빠짐)} 없음"); 나쁨 = 1; continue
        if x.get("종류") not in ("연기", "풍경"): print(f"[고칠 것] 컷 {c}: 종류는 '연기'나 '풍경'이어야 함"); 나쁨 = 1; continue
        if 끝그림(x) and x["초"] != 컷표[c]["길이"]: print(f"[고칠 것] 컷 {c}: 연기 컷은 끝 그림에서 끝나야 하므로 초({x['초']})와 대본의 길이({컷표[c]['길이']})가 같아야 함"); 나쁨 = 1
        if 말 := sorted({m.lower() for m in 겉모습.findall(x["영어"])}): print(f"[확인] 컷 {c}: 생김새를 적은 것 같음({', '.join(말)}). 캐릭터의 색, 옷, 외형이면 뺀다")
        if len(x["영어"].split()) > 30: print(f"[고칠 것] 컷 {c}: 영어가 {len(x['영어'].split())}단어(30단어 안으로 줄인다)"); 나쁨 = 1
        if 끝없음: print(f"[고칠 것] 컷 {c}: 끝 그림({그림들[1].name})이 아직 없음. 글은 먼저 보여줄 수 있지만 승인은 끝 그림이 생긴 뒤에 한다"); 나쁨 = 1; x.pop("프롬프트", None)
        else: x["프롬프트"] = 보낼글(c, x)
        설명, 글 = 나눔(x["우리말"], 본, 폭 - 500), 나눔(우리말글(c), 작은, 폭 - 80); 위 = max(236 * len(그림들) + 10 * (len(그림들) - 1), 52 + 42 * len(설명)); 높이 = 위 + 33 * len(글) + 74
        im = Image.new("RGB", (폭, 높이), "white"); t = ImageDraw.Draw(im); t.text((460, 18), f"컷 {c}", font=굵은, fill="#1d5fb0"); t.text((460 + 굵은.getlength(f"컷 {c}  "), 24), f"{x['종류']} 컷 · {컷표[c]['길이']:g}초 · {x.get('번수', 3)}번 뽑기", font=작은, fill="#77746c")
        for i, q in enumerate(그림들):
            if q.exists(): im.paste(Image.open(q).convert("RGB").resize((420, 236), Image.LANCZOS), (20, 20 + 246 * i))
            else: t.rectangle((20, 20 + 246 * i, 440, 256 + 246 * i), fill="#e9e7e1"); t.text((230, 138 + 246 * i), "아직 없음", font=작은, fill="#77746c", anchor="mm")
            if len(그림들) > 1: t.rectangle((20, 20 + 246 * i, 138, 52 + 246 * i), fill="white"); t.text((28, 20 + 246 * i), ("첫 화면", "끝 화면")[i], font=작은, fill="#1d5fb0")
        for i, 줄 in enumerate(설명): t.text((460, 70 + 42 * i), 줄, font=본, fill="black")
        t.rounded_rectangle((20, 위 + 32, 폭 - 20, 높이 - 10), 10, fill="#f3f2ee")
        for i, 줄 in enumerate(글): t.text((40, 위 + 42 + 33 * i), 줄, font=작은, fill="#333333")
        카드들.append((c, im))
    할일쓰기(d); [p.unlink() for p in 폴더.glob("프롬프트_확인_*.jpg")]
    for n, i in enumerate(range(0, len(카드들), 5), 1):
        묶음 = 카드들[i:i + 5]; 판 = Image.new("RGB", (폭, sum(im.height + 8 for _, im in 묶음)), "#c9c6bd"); y = 0
        for _, im in 묶음: 판.paste(im, (0, y)); y += im.height + 8
        판.save(폴더 / f"프롬프트_확인_{n}.jpg", quality=88); print(f"08_컷_영상/클링/프롬프트_확인_{n}.jpg (컷 {', '.join(str(c) for c, _ in 묶음)})")
    return 나쁨

def 승인(번호):
    d = 할일읽기(); 없음 = [c for c in 번호 if not d.get(str(c), {}).get("프롬프트")]
    if 없음 or not 번호: print(f"[막힘] 프롬프트를 아직 만들지 않은 컷: {없음}" if 없음 else "승인할 컷 번호를 적는다"); return 1
    for c in 번호: d[str(c)]["승인"] = 보낼것(c, d[str(c)])
    할일쓰기(d); print("승인한 컷:", ", ".join(map(str, 번호)), "· 남은 컷:", ", ".join(str(c) for c in sorted(컷표) if not (x := d.get(str(c), {})).get("프롬프트") or x.get("승인") != 보낼것(c, x)) or "없음"); return 0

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
        임시 = 원본 / f"컷{c:02d}.고른것"; shutil.copy2(p, 임시); 바꿔놓기(임시, c, "초안"); d.setdefault(str(c), {})["고른후보"] = n; 할일쓰기(d); 결과.append(맞추기(c))
    return 결과

def 후보영상(번호):                    # 컷마다 1번, 2번, 3번 후보와 아스트라 컷을 차례로 잇는다. 후보마다 소리가 다르므로 나란히 놓지 않는다
    글꼴 = ImageFont.truetype("malgunbd.ttf", 26); 할것 = []
    with tempfile.TemporaryDirectory() as 임시:
        for c in 번호:
            a = 컷영상(c, "아스트라"); 할것 += [(c, f"컷 {c} · {p.stem.split('_')[1]}번", p) for p in 후보들(c)] + ([(c, f"컷 {c} · 아스트라 (소리 없음)", a)] if a.exists() else [])
            if not 후보들(c): print(f"[알림] 컷 {c}: 클링 후보가 없음")
        def 하나(x):
            i, (c, 이름, p) = x; 띠 = Path(임시) / f"{i}.png"; w = int(글꼴.getlength(이름)) + 28; im = Image.new("RGB", (w, 44), "white"); ImageDraw.Draw(im).text((14, 22), 이름, font=글꼴, fill="black", anchor="lm"); im.save(띠); 나감 = Path(임시) / f"{i}.mp4"
            소리 = not 이름.endswith("(소리 없음)") and bool(실행("ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", p).stdout.strip())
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
        if 필요 > 컷표[c]["길이"] + .05: 말.append(f"말이 길어 컷 길이를 {math.ceil(필요)}초로 늘려야 함(지금 {컷표[c]['길이']}초). 연기 컷은 그 길이로 다시 만들어야 함")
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
    if 명령 == "첫그림": sys.exit(첫그림([int(c) for c in a] or sorted(컷표)))
    if 명령 == "프롬프트": sys.exit(프롬프트([int(c) for c in a] or sorted(컷표)))
    if 명령 == "승인": sys.exit(승인([int(c) for c in a]))
    if 명령 == "올리기": sys.exit(올리기(*a))
    if 명령 == "받기" and a and a[0] in ("초안", "확정"): sys.exit(알리기(받기(a[0], a[1:])))
    if 명령 == "고르기" and a: sys.exit(알리기(고르기(a)))
    if 명령 == "후보영상": sys.exit(후보영상([int(c) for c in a] or sorted(컷표)))
    if 명령 == "후보듣기": sys.exit(후보듣기([int(c) for c in a] or sorted(컷표)))
    if 명령 == "맞추기": sys.exit(알리기([맞추기(c) for c in [int(c) for c in a] or [c for c in sorted(컷표) if list(원본.glob(f"컷{c:02d}_*.mp4"))]]))
    if 명령 == "소리글": [print(f"--- 컷 {c}\n{소리글(c)}\n") for c in [int(c) for c in a] or sorted(컷표)]; sys.exit()
    if 명령 == "듣기": sys.exit(듣고적기([int(c) for c in a] or [c for c in sorted(컷표) if 받은영상(c)]))
    sys.exit("쓰는 법은 이 파일 첫머리를 본다")
