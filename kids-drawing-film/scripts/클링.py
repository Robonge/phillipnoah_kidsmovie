# 클링으로 만든 컷을 주고받고 컷 길이에 맞추는 스크립트(작업 폴더에서 실행). 클링을 부르는 일은 Codex가 커넥터로 한다
# python 도구/클링.py 첫그림 [컷...]                  아스트라 컷의 첫 화면과 끝 화면을 08_컷_영상/클링/그림/에 뽑는다
# python 도구/클링.py 올리기 그림.png 주소 표          file_upload가 준 uploadUrl과 ticket으로 그림을 올리고 답을 보여준다
# python 도구/클링.py 받기 초안|확정 4=주소 5=주소     영상을 받아 원본/에 두고 컷 길이에 맞춘다
# python 도구/클링.py 맞추기 [컷...]                  대본의 길이나 할일.json의 파일시작을 바꾼 뒤 받은 영상에서 다시 자른다
import json, math, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from 대본 import 대본읽기, 작품, 컷영상

폴더 = 작품 / "08_컷_영상/클링"; 원본 = 폴더 / "원본"
대본 = 대본읽기(); 컷표 = {c["번호"]: c for c in 대본["컷"]}
def 할일(): p = 폴더 / "할일.json"; return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
def 실행(*a): return subprocess.run([str(x) for x in a], capture_output=True, text=True, encoding="utf-8", errors="replace")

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

def 맞추기(c):                       # 확정본이 있으면 확정본, 없으면 초안에서 자른다. 클링이 만든 소리는 빼고 화면만 쓴다
    p = next((q for q in (원본 / f"컷{c:02d}_확정.mp4", 원본 / f"컷{c:02d}_초안.mp4") if q.exists()), None)
    if not p: return c, "받은 영상이 없음"
    시작, L = float(할일().get(str(c), {}).get("파일시작", 0)), 컷표[c]["길이"]
    있음 = float(실행("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration", "-of", "csv=p=0", p).stdout.strip().strip(",") or 0)
    if 시작 + L > 있음 + .03: return c, f"영상이 {시작 + L - 있음:.2f}초 모자람(받은 영상 {있음:.2f}초). 파일시작을 줄이거나 더 길게 다시 만든다"
    r = 실행("ffmpeg", "-v", "error", "-y", "-ss", 시작, "-i", p, "-an", "-vf", "fps=24,scale=1920:1080:force_original_aspect_ratio=increase:out_color_matrix=bt709:out_range=tv,crop=1920:1080,setsar=1,format=yuv420p", "-frames:v", round(L * 24),
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:v", "libx264", "-crf", 16, "-preset", "fast", 폴더 / f"컷{c:02d}.mp4")
    if r.returncode: return c, r.stderr.strip()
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

def 알리기(결과): [print(f"[고칠 것] 컷 {c}: {말}") for c, 말 in 결과 if 말]; return any(말 for _, 말 in 결과)

if __name__ == "__main__":
    명령, *a = sys.argv[1:] or [""]
    if 명령 == "첫그림": sys.exit(첫그림([int(c) for c in a] or sorted(컷표)))
    if 명령 == "올리기": sys.exit(올리기(*a))
    if 명령 == "받기" and a and a[0] in ("초안", "확정"): sys.exit(알리기(받기(a[0], a[1:])))
    if 명령 == "맞추기": sys.exit(알리기([맞추기(c) for c in [int(c) for c in a] or [c for c in sorted(컷표) if list(원본.glob(f"컷{c:02d}_*.mp4"))]]))
    sys.exit("쓰는 법은 이 파일 첫머리를 본다")
