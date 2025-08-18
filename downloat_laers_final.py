import requests
import json

# ▼ 사용자 설정
API_KEY = "4617C907-683B-3E7E-BD86-FC36C5248F2F"
DOMAIN = "https://www.wsu.ac.kr"  # 웹 브라우저에서 직접 테스트 시 필요
TYPENAME = "lt_c_aisfldc"  # 예: 법정동 경계
BBOX = "124.0,32.0,132.0,39.5"  # (minX, minY, maxX, maxY)

# ▼ WFS 요청 URL
url = "https://api.vworld.kr/req/wfs"
params = {
    "key": API_KEY,
    "domain": DOMAIN,
    "SERVICE": "WFS",
    "VERSION": "1.1.0",
    "REQUEST": "GetFeature",
    "TYPENAME": TYPENAME,
    "OUTPUTFORMAT": "application/json",  # GeoJSON
    "SRSNAME": "EPSG:4326",
    "BBOX": BBOX
}

response = requests.get(url, params=params)

# ▼ 응답 확인 및 저장
if response.status_code == 200:
    data = response.json()
    
    # 파일로 저장 (선택사항)
    with open("lt_c_aisfldc.geojson", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    
    print("✅ GeoJSON 저장 완료: lt_c_aisfldc.geojson")
else:
    print("❌ 요청 실패:", response.status_code, response.text)
