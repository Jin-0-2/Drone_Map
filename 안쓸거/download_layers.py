import os
import requests

# 레이어 이름과 코드 매핑
LAYER_MAP = {
    "비행금지구역": "lt_c_aisprhc",
    "비행제한구역": "lt_c_aisresc",
    "경량항공기 이착륙장": "lt_c_aisfldc",
    "관제권": "lt_c_aisctrc",
    "비행장교통구역": "lt_c_aisatzc",
    "위험구역": "lt_c_aisdngc",
    "경계구역": "lt_c_aisaltc",
    "문화유산보호도": "lt_c_uo301",
    "국립자연공원": "lt_c_wgisnpgug",
    "초경량비행장치 가능": "lt_c_aisuac",
}

# vWorld WMS API 기본 설정
VWORLD_URL = "https://api.vworld.kr/req/wms"
API_KEY = "4617C907-683B-3E7E-BD86-FC36C5248F2F"
DOMAIN = "https://www.wsu.ac.kr"

# 저장 디렉토리
SAVE_DIR = "output_images"
os.makedirs(SAVE_DIR, exist_ok=True)

# 공통 WMS 파라미터
COMMON_PARAMS = {
    "service": "WMS",
    "version": "1.3.0",
    "request": "GetMap",
    "styles": "",
    "bbox": "124.0,32.0,132.0,39.0",  # 경도, 위도 순서로 수정
    "width": 4096,
    "height": 4096,
    "crs": "EPSG:4326",
    "format": "image/png",
    "key": API_KEY,
    "domain": DOMAIN
}


# 각 레이어 이미지 다운로드
for name, code in LAYER_MAP.items():
    params = COMMON_PARAMS.copy()
    params["layers"] = code

    print(f"📥 {name} 다운로드 중...")

    try:
        response = requests.get(VWORLD_URL, params=params)
        if response.status_code == 200 and "image" in response.headers.get("Content-Type", ""):
            filepath = os.path.join(SAVE_DIR, f"{name}.png")
            with open(filepath, "wb") as f:
                f.write(response.content)
            print(f"✅ 저장 완료: {filepath}")
        else:
            print(f"❌ 실패: {name} (Status: {response.status_code})")
    except Exception as e:
        print(f"⚠️ 에러 발생 - {name}: {e}")
