# 완성본을 사람에게 보여주기 전에 재고 모아 보는 스크립트. 사용법: python 도구/검사.py 완성 [영상파일]
import json, re, subprocess, sys
import cv2, numpy as np
from pathlib import Path
from 대본 import 작품

def 프레임(p, w=480):                        # 작게 줄인 프레임 전부
    h = w * 9 // 16; r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(r, np.uint8).reshape(-1, h, w, 3)
def 저장(p, a): cv2.imencode(".jpg", a, [1, 88])[1].tofile(str(p))
def 모음(칸, 열): 칸 = 칸 + [np.zeros_like(칸[0])] * (-len(칸) % 열); return np.vstack([np.hstack(칸[i:i + 열]) for i in range(0, len(칸), 열)])

def 완성검사(p):
    i = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(p)], capture_output=True, check=True).stdout); v = [s for s in i["streams"] if s["codec_type"] == "video"][0]; L = float(i["format"]["duration"])
    t = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(p), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr; 크기, 최대 = float(re.findall(r"I:\s+(-?[\d.]+|-?inf) LUFS", t)[-1]), float(re.findall(r"Peak:\s+(-?[\d.]+|-?inf) dBFS", t)[-1])
    for 이름, 값, 맞음 in [("길이(1분 30초~2분)", f"{L:.1f}초", 90 <= L <= 120), ("화면", f"{v['width']}x{v['height']}", (v["width"], v["height"]) == (1920, 1080)), ("초당 장수", v["r_frame_rate"], v["r_frame_rate"] == "24/1"), ("소리 크기(-16±1.5)", f"{크기} LUFS" if 크기 > -69 else "소리 없음", abs(크기 + 16) <= 1.5), ("순간 최대(-1 아래)", f"{최대} dBFS", 최대 <= -1)]: print("통과" if 맞음 else "확인", 이름, 값)
    f = 프레임(p); 칸 = []
    for k in range(0, len(f), 72): a = f[k].copy(); cv2.putText(a, f"{k / 24:.0f}s", (8, 26), 0, .8, (0, 0, 255), 2); 칸.append(a)
    저장(작품 / "09_합본/완성_모아보기.jpg", 모음(칸, 6)); print("09_합본/완성_모아보기.jpg 를 눈으로 확인한다(3초 간격)")
    from 합본 import 대본, 제목길이, 원안길이, 입체길이, 로고페이드, 로고유지; 자리 = [제목길이]
    for _ in 대본["변환장면"]: 자리 += [자리[-1] + 원안길이, 자리[-1] + 원안길이 + 입체길이]
    칸 = []
    for s in 자리 + [len(f) / 24 - 로고페이드 - 로고유지]:
        for k in (-8, -2, 0, 2): i = min(max(round(s * 24) + k, 0), len(f) - 1); a = f[i].copy(); cv2.putText(a, f"{i / 24:.2f}s", (8, 26), 0, .8, (0, 0, 255), 2); 칸.append(a)
    저장(작품 / "09_합본/전환_모아보기.jpg", 모음(칸, 4)); print("09_합본/전환_모아보기.jpg 에서 장면이 바뀌는 순간을 확인한다(한 줄이 전환 하나)")

if __name__ == "__main__": 완성검사(Path(sys.argv[2]) if len(sys.argv) > 2 else sorted((작품 / "09_합본").glob("*_완성초안.mp4"))[0])
