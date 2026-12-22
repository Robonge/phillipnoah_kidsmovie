# 구글 제미나이(나노 바나나 3)로 이미지를 만들거나 고치는 스크립트. 사용법: python 제미나이.py 할일.json [저장할파일.png ...] | python 제미나이.py 키확인
# 할일.json: {"01_스타일시안/시안1_솜_제미나이.png": {"프롬프트": "영어 글", "참고": ["03_장면_이미지/배치도/01.png"]}}. 파일 이름을 더 적으면 그것만 만든다.
import base64, io, json, os, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
from 가져오기 import 맞춰저장

모델 = "gemini-nano-banana-3"
주소 = f"https://generativelanguage.googleapis.com/v1beta/models/{모델}"
값 = {"입력": 1.5e-6, "글과생각": 7.5e-6, "그림": 30e-6}      # 토큰 하나의 달러(2026-12-21 구글 가격표). 2K 한 장의 그림값은 $0.0504, 1K는 $0.0336이고 참고 그림과 생각하는 값이 따로 붙는다
def 실제값(u):                       # 구글이 알려 준 토큰 수로 잰 실제 비용
    그림 = sum(x.get("tokenCount", 0) for x in u.get("candidatesTokensDetails", []) if x.get("modality") == "IMAGE"); 글 = u.get("candidatesTokenCount", 0) - 그림 + u.get("thoughtsTokenCount", 0)
    return u.get("promptTokenCount", 0) * 값["입력"], 글 * 값["글과생각"], 그림 * 값["그림"]
쓴돈 = []

def 키찾기():                       # 새로 넣은 키는 켜져 있던 프로그램에 전달되지 않으므로 윈도우 사용자 환경 변수도 직접 읽는다
    if os.environ.get("GEMINI_API_KEY"): return os.environ["GEMINI_API_KEY"].strip()
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k: return winreg.QueryValueEx(k, "GEMINI_API_KEY")[0].strip()
    except OSError: return ""

def 부르기(키, 길="", 몸=None):
    q = urllib.request.Request(주소 + 길, data=몸 and json.dumps(몸).encode("utf-8"), headers={"x-goog-api-key": 키, "Content-Type": "application/json"})
    for 번 in range(3):
        try:
            with urllib.request.urlopen(q, timeout=300) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            글 = e.read().decode("utf-8", "replace")
            try: 글 = json.loads(글)["error"]["message"]
            except (ValueError, KeyError, TypeError): pass
            if e.code in (500, 503) and 번 < 2: time.sleep(5 * (번 + 1)); continue
            도움 = {400: "키가 틀렸거나 요청이 잘못됨", 403: "이 키로 쓸 수 없는 모델", 404: "모델이 없어졌거나 이름이 바뀜", 429: "한도를 넘었거나 결제가 연결되지 않은 키"}.get(e.code, "구글 쪽 오류")
            raise RuntimeError(f"{도움}({e.code}): {글[:400]}") from None
        except (urllib.error.URLError, TimeoutError) as e: raise RuntimeError(f"구글에 연결하지 못함. 인터넷이나 네트워크 허락을 확인: {e}") from None

def 그림칸(p):                      # JPEG로 다시 담아 크기를 줄이고 사진 정보(위치 등)를 뺀다. 파일 이름은 보내지 않는다
    b = io.BytesIO(); Image.open(p).convert("RGB").save(b, "JPEG", quality=95)
    return {"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(b.getvalue()).decode()}}

def 만들기(키, 일):
    답 = 부르기(키, ":generateContent", {"contents": [{"role": "user", "parts": [*map(그림칸, 일.get("참고", [])), {"text": 일["프롬프트"]}]}],
        "generationConfig": {"responseModalities": ["IMAGE"], "thinkingConfig": {"thinkingLevel": 일.get("생각", "HIGH")}, "imageConfig": {"aspectRatio": "16:9", "imageSize": "2K"}}})
    후보 = (답.get("candidates") or [{}])[0]; a, b, c = 실제값(답.get("usageMetadata", {})); 쓴돈.append(a + b + c)
    그림 = [x["inlineData"]["data"] for x in 후보.get("content", {}).get("parts", []) if "inlineData" in x and not x.get("thought")]
    if not 그림: raise RuntimeError(f"그림이 오지 않음: {후보.get('finishReason') or 답.get('promptFeedback') or '까닭을 알 수 없음'} {후보.get('finishMessage', '')}")
    return Image.open(io.BytesIO(base64.b64decode(그림[-1])))

if __name__ == "__main__":
    키 = 키찾기()
    if not 키: sys.exit("[막힘] 제미나이 API 키가 없음. scripts/제미나이_키_넣기.cmd를 두 번 눌러 넣는다")
    if sys.argv[1:] == ["키확인"]:
        try: 부르기(키)
        except RuntimeError as e: sys.exit(f"[막힘] {e}")
        print(f"제미나이 키 확인됨({모델}). 결제가 연결됐는지는 첫 이미지를 만들 때 알 수 있다"); sys.exit()
    할일 = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")); 고른것 = sys.argv[2:] or list(할일)
    없음 = [f"할일에 없는 이름: {n}" for n in 고른것 if n not in 할일] + [f"참고 그림이 없음: {p}" for n in 고른것 if n in 할일 for p in 할일[n].get("참고", []) if not Path(p).exists()]
    if 없음: sys.exit("[막힘] " + "\n[막힘] ".join(없음))
    def 하나(n):
        try: return 만들기(키, 할일[n])
        except RuntimeError as e: return e
    with ThreadPoolExecutor(4) as ex: 결과 = list(ex.map(하나, 고른것))
    만든수 = 실패 = 0
    for n, r in zip(고른것, 결과):
        if isinstance(r, RuntimeError): print(f"{n}: 실패. {r}"); 실패 += 1; continue
        만든수 += 1; 실패 += not 맞춰저장(n, r)
    print(f"제미나이 {만든수}장, 실제 ${sum(쓴돈):.2f}" + (f", 실패 {실패}장" if 실패 else "")); sys.exit(bool(실패))
