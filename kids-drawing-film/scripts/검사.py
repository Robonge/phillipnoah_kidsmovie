# 컷과 완성본을 사람에게 보여주기 전에 재고 모아 보는 스크립트. 사용법: python 도구/검사.py 컷 [번호...] (고른 컷) / 아스트라 [번호...] / 클링 [번호...] / 완성 [영상파일]
import json, re, subprocess, sys
import cv2, numpy as np
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from 대본 import 대본읽기, 작품, 컷영상

def 프레임(p, w=480):                        # 작게 줄인 프레임 전부
    h = w * 9 // 16; r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(r, np.uint8).reshape(-1, h, w, 3)
def 저장(p, a): cv2.imencode(".jpg", a, [1, 88])[1].tofile(str(p))
def 모음(칸, 열): 칸 = 칸 + [np.zeros_like(칸[0])] * (-len(칸) % 열); return np.vstack([np.hstack(칸[i:i + 열]) for i in range(0, len(칸), 열)])

def 컷검사(번호, 방식=None):
    표 = {c["번호"]: c for c in 대본읽기()["컷"]}; 폴더 = 작품 / "09_합본/컷_모아보기"; 폴더.mkdir(exist_ok=True)
    def 한컷(c):
        if not 컷영상(c, 방식).exists(): return c, 0, 0, 0, ["영상이 없음"]
        f = 프레임(컷영상(c, 방식)); d = np.abs(np.diff(f.astype(np.int16), axis=0)).mean((1, 2, 3)); 칸 = []
        for i in range(0, len(f), 10): a = f[i].copy(); cv2.putText(a, f"{c}  {i / 24:.1f}s", (8, 26), 0, .8, (0, 0, 255), 2); 칸.append(a)
        저장(폴더 / f"{'클링_' if 방식 == '클링' else ''}컷{c:02d}.jpg", 모음(칸, 4)); 말 = []
        if abs(len(f) / 24 - 표[c]["길이"]) > .06: 말.append(f"길이가 대본({표[c]['길이']}초)과 다름")
        if np.median(d) < .25: 말.append("거의 멈춰 보임")
        튐 = [i for i in range(2, len(d) - 2) if d[i] > 4 and d[i] > 3.5 * np.median(d[max(i - 6, 0):i + 7])]
        if 튐: 말.append("화면이 튐 " + ", ".join(f"{(i + 1) / 24:.2f}s" for i in 튐[:5]))
        return c, len(f) / 24, float(np.median(d)), float(d.max()), 말
    with ThreadPoolExecutor(4) as ex:
        for c, L, m, x, 말 in ex.map(한컷, 번호 or sorted(표)): print(f"컷 {c:2d}  {L:4.1f}초  움직임 보통 {m:4.1f} 최대 {x:5.1f}  {' / '.join(말)}")
    print("09_합본/컷_모아보기/ 의 그림을 눈으로 확인한다")

def 완성검사(p):
    i = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(p)], capture_output=True, check=True).stdout); v = [s for s in i["streams"] if s["codec_type"] == "video"][0]; L = float(i["format"]["duration"])
    t = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(p), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr; 크기, 최대 = float(re.findall(r"I:\s+(-?[\d.]+|-?inf) LUFS", t)[-1]), float(re.findall(r"Peak:\s+(-?[\d.]+|-?inf) dBFS", t)[-1])
    for 이름, 값, 맞음 in [("길이(1분 30초~2분)", f"{L:.1f}초", 90 <= L <= 120), ("화면", f"{v['width']}x{v['height']}", (v["width"], v["height"]) == (1920, 1080)), ("초당 장수", v["r_frame_rate"], v["r_frame_rate"] == "24/1"), ("소리 크기(-16±1.5)", f"{크기} LUFS" if 크기 > -69 else "소리 없음(녹음 전이면 정상)", abs(크기 + 16) <= 1.5 or 크기 <= -69), ("순간 최대(-1 아래)", f"{최대} dBFS", 최대 <= -1)]: print("통과" if 맞음 else "확인", 이름, 값)
    f = 프레임(p); 칸 = []
    for k in range(0, len(f), 72): a = f[k].copy(); cv2.putText(a, f"{k / 24:.0f}s", (8, 26), 0, .8, (0, 0, 255), 2); 칸.append(a)
    저장(작품 / "09_합본/완성_모아보기.jpg", 모음(칸, 6)); print("09_합본/완성_모아보기.jpg 를 눈으로 확인한다(3초 간격)")
    from 합본 import 대본, 제목길이, 원안길이, 입체길이, 로고페이드, 로고유지; 자리 = [제목길이]
    for _ in 대본["변환장면"]: 자리 += [자리[-1] + 원안길이, 자리[-1] + 원안길이 + 입체길이]
    칸 = []
    for s in 자리 + [len(f) / 24 - 로고페이드 - 로고유지]:
        for k in (-8, -2, 0, 2): i = min(max(round(s * 24) + k, 0), len(f) - 1); a = f[i].copy(); cv2.putText(a, f"{i / 24:.2f}s", (8, 26), 0, .8, (0, 0, 255), 2); 칸.append(a)
    저장(작품 / "09_합본/전환_모아보기.jpg", 모음(칸, 4)); print("09_합본/전환_모아보기.jpg 에서 장면이 바뀌는 순간을 확인한다(한 줄이 전환 하나)")

if __name__ == "__main__":
    if sys.argv[1] in ("컷", "아스트라", "클링"): 컷검사([int(c) for c in sys.argv[2:]], None if sys.argv[1] == "컷" else sys.argv[1])
    else: 완성검사(Path(sys.argv[2]) if len(sys.argv) > 2 else sorted((작품 / "09_합본").glob("*_완성초안.mp4"))[0])
