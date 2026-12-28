# 입력 폴더를 검사하고 작업 폴더를 만드는 스크립트. 사용법: python 새작품.py <입력폴더> [작업폴더]
import re, shutil, sys, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

스킬 = Path(__file__).resolve().parent.parent
입력 = Path(sys.argv[1]).resolve()
작업 = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else 입력.parent.parent / "output" / 입력.name
필수 = ["제목", "주인공", "다른 등장인물"]
막힘, 알림 = [], []

def 정보읽기(p):
    값 = {}
    for 줄 in p.read_text(encoding="utf-8-sig").splitlines():
        if ":" in 줄 and not 줄.lstrip().startswith("#"): k, v = 줄.split(":", 1); 값[k.strip()] = v.strip()
    return 값

def 글읽기(p):                      # 텍스트 파일이나 워드(.docx)의 글을 그대로 읽는다
    if p.suffix.lower() == ".txt":
        try: return p.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError: return p.read_text(encoding="cp949")
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"; 몸 = ET.fromstring(zipfile.ZipFile(p).read("word/document.xml"))
    return "\n".join("".join("\n" if t.tag == w + "br" else t.text or "" for t in 문단.iter() if t.tag in (w + "t", w + "br")) for 문단 in 몸.iter(w + "p"))

def 번호정리(원문, 제목):            # 그림마다 붙은 "1장", "그림 1", "1번 그림:", "1)" 같은 표시를 "01:" 번호로 바꾸고, 맨 앞의 작품 제목은 뺀다. 이야기가 아닌 말이 내레이션이나 컷에 섞이지 않게 한다
    줄들 = 원문.splitlines(); 표시 = r"\s*[(\[<]?\s*(?:그림|제)?\s*(\d{1,2})\s*(?:장|번)?\s*(?:그림)?\s*(?:[)\]>:.]+\s*(.*))?"
    if sum(bool(re.fullmatch(표시, x)) for x in 줄들) < 2: return 원문
    맞춤 = lambda s: re.sub(r"^제목:|[\s《》<>「」『』\"'“”‘’]", "", s); 첫 = next(i for i, x in enumerate(줄들) if x.strip())
    if 제목 and 맞춤(줄들[첫]) == 맞춤(제목): 줄들 = 줄들[첫 + 1:]
    return "\n".join(f"{int(m[1]):02d}: {m[2] or ''}".strip() if (m := re.fullmatch(표시, x)) else x for x in 줄들).strip()

def 스토리읽기(원문):               # "01: 글" 줄을 번호별로 모은다. 첫 줄에 번호가 없으면 줄글로 보고 빈 값을 돌려준다
    글, 번호 = {}, None; 줄들 = [x for x in 원문.splitlines() if x.strip()]
    if not 줄들 or not re.match(r"\s*\d{1,2}\s*[:.]", 줄들[0]): return 글
    for 줄 in 줄들:
        m = re.match(r"\s*(\d{1,2})\s*[:.]\s*(.*)", 줄)
        if m: 번호 = int(m[1]); 글[번호] = m[2].strip()
        else: 글[번호] = (글[번호] + " " + 줄.strip()).strip()
    return 글

p = 입력 / "정보.txt"
정보 = 정보읽기(p) if p.exists() else {}
if not p.exists(): 막힘.append("정보.txt 없음")
else: 막힘 += [f"정보.txt에 '{k}' 값이 없음" for k in 필수 if not 정보.get(k)]
if 정보.get("보호자 동의") == "아니오": 막힘.append("보호자 동의가 '아니오'인 작품. 그림을 AI 서비스에 올리지 않는다")
글파일 = [q for q in sorted([*입력.glob("*.txt"), *입력.glob("*.docx")]) if q.name != "정보.txt" and not q.name.startswith("~$")]
원문 = 번호정리(글읽기(글파일[0]).strip(), 정보.get("제목", "")) if len(글파일) == 1 else ""
글 = 스토리읽기(원문); 줄글 = bool(원문) and not 글
if not 글파일: 막힘.append("스토리 글이 없음. 스토리.txt나 스토리.docx를 넣어야 함")
elif len(글파일) > 1: 막힘.append(f"스토리 글이 여러 개임. 하나만 남겨야 함: {', '.join(q.name for q in 글파일)}")
elif not re.sub(r"[\d\s:.]", "", 원문): 막힘.append(f"{글파일[0].name}이 비어 있음")
elif 줄글 and len(re.findall(r"(?m)^\d{2}:", 원문)) > 1: 알림.append(f"번호 앞에 다른 글이 있어 줄글로 읽음: '{원문.splitlines()[0][:30]}'. 이야기가 아니면 작업 폴더의 스토리.txt에서 뺀다")

그림 = {}
for q in sorted((입력 / "그림").glob("*")):
    m = re.fullmatch(r"(\d{1,2})", q.stem)
    if q.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"): 알림.append(f"열 수 없는 그림 형식: {q.name}(JPG나 PNG로 바꿔야 함)"); continue
    if not m: 알림.append(f"번호가 아닌 파일 이름이라 건너뜀: {q.name}"); continue
    if int(m[1]) in 그림: 막힘.append(f"같은 번호 그림이 둘: {int(m[1]):02d}")
    그림[int(m[1])] = q
if not 그림: 막힘.append("그림 폴더에 01.jpg처럼 번호 붙은 그림이 없음")
for n in sorted(set(그림) ^ set(글)) if 글 else []: 막힘.append(f"{n:02d}번은 {'스토리' if n in 그림 else '그림'}가 없음")
if 그림 and sorted(그림) != list(range(1, len(그림) + 1)): 알림.append(f"그림 번호가 이어지지 않음: {sorted(그림)}")

아이 = 입력.name.split("_")[0]; 짧은이름 = 아이[1:] if len(아이) == 3 else 아이
if 짧은이름 in " ".join([정보.get("제목", ""), 정보.get("주인공", ""), 원문]): 알림.append(f"이야기에 아이 이름으로 보이는 '{짧은이름}'이 나옴. 제목·자막·목소리에 이 이름을 써도 되는지 물어야 함")

이어하기 = (작업 / "실행기록.md").exists()
for d in ["00_입력/그림", "01_스타일시안", "02_주인공_기준", "03_장면_이미지/배치도", "03_장면_이미지/빈장소", "04_제목_화면/원안화면", "04_제목_화면/포스터", "05_대본", 
          "07_소리/배경음악", "08_컷_영상/프리비즈", "08_컷_영상/시작그림", "08_컷_영상/컷", "09_합본", "10_최종본", "도구"]: (작업 / d).mkdir(parents=True, exist_ok=True)
for n in ["스토리라인", "미리보기", "화면기법", "블렌더그리기", "시작맞춤", "프리비즈비교", "이어보기", "그림대조", "대사표", "대본", "배치도", "컷영상", "합본", "검사"]:
    if not (작업 / f"도구/{n}.py").exists(): shutil.copy2(스킬 / f"scripts/{n}.py", 작업 / "도구")
if p.exists(): shutil.copy2(p, 작업 / "00_입력/정보.txt")
if not (작업 / "04_제목_화면/엔딩로고.png").exists(): shutil.copy2(스킬 / "assets/엔딩로고.png", 작업 / "04_제목_화면")
if 원문 and not (이어하기 and (작업 / "00_입력/스토리.txt").exists()): (작업 / "00_입력/스토리.txt").write_text(원문 + "\n", encoding="utf-8")                 # 뒤 단계는 모두 이 사본을 읽는다. 이어할 때는 고친 글을 덮지 않는다

for i, q in enumerate(sorted(q for q in (입력 / "포스터").glob("*") if q.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")), 1):      # 제목 화면을 만들 때 참고할 영화 포스터
    im = ImageOps.exif_transpose(Image.open(q)).convert("RGB"); im.thumbnail((2000, 2000), Image.LANCZOS); im.save(작업 / f"04_제목_화면/포스터/포스터{i}.png"); print(f"참고 포스터 {i}: {q.name}")

칸, 정사각 = [], []
글꼴 = ImageFont.load_default(40)
for n, q in sorted(그림.items()):                                 # 휴대폰 회전 정보를 적용해 저장하고 한눈에 볼 모음판을 만든다
    im = ImageOps.exif_transpose(Image.open(q)).convert("RGB"); im.thumbnail((2600, 2600), Image.LANCZOS); im.save(작업 / f"00_입력/그림/{n:02d}.png")
    if min(im.size) < 1000: 알림.append(f"{n:02d}번 그림이 작음({im.width}x{im.height}). 원본 파일인지 확인")
    if abs(im.width / im.height - 1) < .02: 정사각.append(f"{n:02d}")
    if im.height > im.width * 1.02: 알림.append(f"{n:02d}번은 세로 사진. 옆으로 누운 그림인지 눈으로 확인")
    t = im.copy(); t.thumbnail((480, 480)); c = Image.new("RGB", (490, 490), "white"); c.paste(t, (5, 5)); ImageDraw.Draw(c).text((14, 8), f"{n:02d}", fill="red", font=글꼴, stroke_width=3, stroke_fill="white"); 칸.append(c)
if 정사각: 알림.append(f"정사각형 사진이라 양옆을 많이 채워야 함: {', '.join(정사각)}번")
if 칸:
    판 = Image.new("RGB", (490 * 4, 490 * ((len(칸) + 3) // 4)), "white")
    for i, c in enumerate(칸): 판.paste(c, (i % 4 * 490, i // 4 * 490))
    판.save(작업 / "00_입력/그림_모아보기.png")
if not 이어하기 and not 막힘: (작업 / "실행기록.md").write_text(f"# 실행 기록: {정보.get('제목') or 입력.name}\n\n- 입력: `{입력}`\n- 상태: **입력 검사**\n- 이미지 엔진: ②에서 고른다\n\n## 입력 검사\n\n" + "".join(f"- {x}\n" for x in 알림) + "\n## 사용량\n\n| 단계 | OpenAI 장수 | 나노 바나나 장수 | 힉스필드 크레딧 | 주간 사용률(사람이 알려준 값) |\n|---|---|---|---|---|\n", encoding="utf-8")

print("작업 폴더:", 작업); print("이어하기: 실행기록.md의 상태부터 읽는다" if 이어하기 else "막힘을 풀고 다시 실행한다" if 막힘 else "새 작품")
for k, v in 정보.items(): print(f"  {k}: {v}")
print(f"그림 {len(그림)}장, 스토리 " + (f"줄글 {len(원문)}자(스토리라인에서 그림에 맞춰 나눈다)" if 줄글 else f"그림마다 설명 {len(글)}개"))
for x in 막힘: print("[막힘]", x)
for x in 알림: print("[알림]", x)
sys.exit(bool(막힘))
