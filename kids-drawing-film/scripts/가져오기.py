# Codex가 만든 이미지를 작업 폴더로 옮기며 작업 크기(2720x1536)로 맞추는 스크립트. 사용법: python 가져오기.py 저장할파일.png=만든이미지경로 ...
# 같은 이름이 이미 있으면 지우지 않고 그 폴더의 이전버전/에 남긴다.
import sys
from pathlib import Path
from PIL import Image, ImageOps

def 맞춰저장(p, im):                # 제미나이.py도 함께 쓴다. 저장했으면 True
    p = Path(p); im = im.convert("RGB"); w, h = im.size
    if abs(w / h - 16 / 9) > .02: print(f"{p}: 16:9가 아님 {w}x{h}. 저장하지 않음. 자르면 자리가 어긋나므로 16:9로 다시 만든다"); return False
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        옛 = p.parent / "이전버전"; 옛.mkdir(exist_ok=True); n = 1
        while (옛 / f"{p.stem}_v{n}{p.suffix}").exists(): n += 1
        p.rename(옛 / f"{p.stem}_v{n}{p.suffix}")
    ImageOps.fit(im, (2720, 1536), Image.LANCZOS).save(p); print(f"{p}: {w}x{h} → 2720x1536" + (" [알림] 원본이 작아 흐릴 수 있음" if w < 1800 else "")); return True

if __name__ == "__main__":
    실패 = 0
    for a in sys.argv[1:]:
        p, q = (Path(x) for x in a.split("=", 1))
        if not q.exists(): print(f"{p}: 만든 이미지가 없음 {q}"); 실패 = 1; continue
        if not 맞춰저장(p, Image.open(q)): 실패 = 1
    sys.exit(실패)
