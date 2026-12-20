# 클링으로 만든 컷을 주고받고 컷 길이에 맞추는 스크립트(작업 폴더에서 실행). 클링을 부르는 일은 Codex가 커넥터로 한다
# python 도구/클링.py 첫그림 [컷...]                  아스트라 컷의 첫 화면과 끝 화면을 08_컷_영상/클링/그림/에 뽑는다
# python 도구/클링.py 소리글 [컷...]                  클링 프롬프트에 그대로 붙일 대사·내레이션·효과음 글을 대본에서 만든다
# python 도구/클링.py 올리기 그림.png 주소 표          file_upload가 준 uploadUrl과 ticket으로 그림을 올리고 답을 보여준다
# python 도구/클링.py 받기 초안|확정 4=주소 5=주소     영상을 받아 원본/에 두고 컷 길이에 맞춘다
# python 도구/클링.py 맞추기 [컷...]                  대본의 길이나 할일.json의 파일시작을 바꾼 뒤 받은 영상에서 다시 자른다
# python 도구/클링.py 듣기 [컷...]                    받은 영상을 받아써서 대본과 맞는지 보고, 말이 나오는 시각을 07_소리/말시각.json에 적는다
import difflib, json, math, os, subprocess, sys
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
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
        print(f"컷 {c}: 그림/컷{c:02d}_첫.png, 컷{c:02d}_끝.png · 클링에 부탁할 길이 {max(5, math.ceil(컷표[c]['길이']) + 1)}초")
    return 나쁨

def 올리기(그림, 주소, 표):           # 파일 이름은 보내지 않는다
    r = 실행("curl", "-sS", "--fail-with-body", "-m", 120, "--form-string", f"ticket={표}", "-F", f"file=@{그림};filename=frame.png;type=image/png", 주소); print(r.stdout or r.stderr); return r.returncode

def 소리글(c):                       # 등장인물의 목소리 설명은 모든 컷에 똑같은 글로 들어가야 목소리가 덜 달라진다
    줄들, 목소리 = 컷표[c].get("대사", []), 대본.get("목소리", {}); 글 = ["AUDIO:"]
    if 줄들: 글.append("Spoken lines in Korean, in this order, starting about 0.5 seconds in. Say each line exactly once, word for word, and add no other words:")
    for i, 줄 in enumerate(줄들, 1):
        누구 = "Off-screen narrator (nobody on screen moves their mouth)" if 줄["누가"] == "내레이션" else f"{줄['누가']}, on screen"
        글.append(f"{i}. {누구}. Voice: {목소리.get(줄['누가'], '')}. Line: \"{줄['글']}\"")
    if not 줄들: 글.append("Nobody speaks. No voice of any kind.")
    글.append(f"Sound effects, synced to the action and quieter than speech: {'; '.join(컷표[c]['효과음'])}." if 컷표[c].get("효과음") else "Only a very soft natural ambience."); 글.append("No background music, no singing. No subtitles or captions on screen.")
    return "\n".join(글)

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
    if 시작 and c in [v["컷"] for v in 대본["변환장면"]]: print(f"[알림] 컷 {c}은 원안 바로 뒤에 나오므로 파일시작이 0이어야 자리가 맞음")
    print(f"컷 {c}: {p.stem.split('_')[1]}에서 {시작:g}초부터 {L}초"); return c, ""

def 받기(종류, 짝들):
    원본.mkdir(parents=True, exist_ok=True); 짝 = [(int(a), u) for a, u in (x.split("=", 1) for x in 짝들)]
    def 하나(x):
        c, u = x; 새 = 원본 / f"컷{c:02d}_{종류}.받는중"
        r = 실행("curl", "-sSfL", "-m", 280, "-o", 새, u)
        if r.returncode: 새.unlink(missing_ok=True); return c, f"받지 못함 {r.stderr.strip()}"
        for k in (["초안", "확정"] if 종류 == "초안" else ["확정"]):          # 새 초안이 오면 예전 확정본도 더는 맞지 않으므로 함께 치운다
            옛 = 원본 / f"컷{c:02d}_{k}.mp4"
            if 옛.exists():
                (원본 / "이전버전").mkdir(exist_ok=True); n = 1
                while (원본 / f"이전버전/{옛.stem}_v{n}.mp4").exists(): n += 1
                옛.replace(원본 / f"이전버전/{옛.stem}_v{n}.mp4")
        새.replace(원본 / f"컷{c:02d}_{종류}.mp4"); return 맞추기(c)
    with ThreadPoolExecutor(4) as ex: return list(ex.map(하나, 짝))

def 받아쓰기(p):                     # [(시작, 끝, 글)]. 이 컴퓨터 안에서만 돌고 소리를 밖으로 보내지 않는다
    r = 실행("ffmpeg", "-v", "error", "-i", p.resolve(), "-vn", "-af", f"aresample=16000,whisper=model={받아쓰기모델.name}:language=ko:queue=60:format=json:destination=-", "-f", "null", "-", cwd=받아쓰기모델.parent)
    if r.returncode: raise RuntimeError(r.stderr.strip()[-300:])
    줄 = [json.loads(x) for x in r.stdout.splitlines() if x.strip().startswith("{")]; return [(x["start"] / 1000, x["end"] / 1000, x["text"]) for x in 줄 if 다듬기(x["text"])]

def 듣기(c):
    p = 받은영상(c)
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
        if 필요 > 컷표[c]["길이"] + .05: 말.append(f"말이 길어 컷 길이를 {math.ceil(필요 * 10) / 10}초로 늘려야 함(지금 {컷표[c]['길이']}초)")
    return c, {"줄": 결과, "큰소리": 큰소리}, 말

def 듣고적기(번호):
    if not 받아쓰기모델.exists(): print(f"[막힘] 받아쓰기 모델이 없음: {받아쓰기모델}. scripts/설치점검.ps1에 나온 방법으로 받는다"); return 1
    p = 작품 / "07_소리/말시각.json"; p.parent.mkdir(exist_ok=True); 표 = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}; 나쁨 = 0
    for c in 번호:                   # 받아쓰기는 컴퓨터를 많이 쓰므로 하나씩 한다
        c, 값, 말 = 듣기(c); 나쁨 |= bool(말)
        if 값: 표[str(c)] = 값; p.write_text(json.dumps(표, ensure_ascii=False, indent=1), encoding="utf-8"); print(f"컷 {c}: " + (", ".join(f"{x['시작']}~{x['끝']}초 {x['글']}" for x in 값["줄"]) or "말 없음") + (f" · 큰 소리 {값['큰소리']}" if 값["큰소리"] else ""))
        for x in 말: print(f"[확인] 컷 {c}: {x}")
    return 나쁨

def 알리기(결과): [print(f"[고칠 것] 컷 {c}: {말}") for c, 말 in 결과 if 말]; return any(말 for _, 말 in 결과)

if __name__ == "__main__":
    명령, *a = sys.argv[1:] or [""]
    if 명령 == "첫그림": sys.exit(첫그림([int(c) for c in a] or sorted(컷표)))
    if 명령 == "올리기": sys.exit(올리기(*a))
    if 명령 == "받기" and a and a[0] in ("초안", "확정"): sys.exit(알리기(받기(a[0], a[1:])))
    if 명령 == "맞추기": sys.exit(알리기([맞추기(c) for c in [int(c) for c in a] or [c for c in sorted(컷표) if list(원본.glob(f"컷{c:02d}_*.mp4"))]]))
    if 명령 == "소리글": [print(f"--- 컷 {c}\n{소리글(c)}\n") for c in [int(c) for c in a] or sorted(컷표)]; sys.exit()
    if 명령 == "듣기": sys.exit(듣고적기([int(c) for c in a] or [c for c in sorted(컷표) if 받은영상(c)]))
    sys.exit("쓰는 법은 이 파일 첫머리를 본다")
