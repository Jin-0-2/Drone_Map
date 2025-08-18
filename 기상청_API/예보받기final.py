from datetime import datetime
import pandas as pd
import requests
import os
import json

def get_base_time():
    base_times = ['0200', '0500', '0800', '1100', '1400', '1700', '2000', '2300']
    now = datetime.now()
    for bt in reversed(base_times):
        bt_hour = int(bt[:2])
        if now.hour >= bt_hour:
            return bt
    return base_times[-1]

def fetch_weather(nx, ny):
    url = 'http://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getVilageFcst'
    base_date = datetime.now().strftime("%Y%m%d")
    base_time = get_base_time()
    params = {
        'serviceKey': 'PqH4ggV4jEiM7NOnQIIuhsNCyCNaDtEW9TfaL9L/C6pk+KHIARxIcd70tNDVEKLavpc+eOJu/jhH3GHiwmHAoQ==',
        'pageNo': '1',
        'numOfRows': '1200',
        'dataType': 'JSON',
        'base_date': base_date,
        'base_time': base_time,
        'nx': str(nx),
        'ny': str(ny)
    }
    response = requests.get(url, params=params)
    data = response.json()
    header = data["response"]["header"]
    if header["resultCode"] == "00":
        items = data["response"]["body"]["items"]["item"]
        return items
    else:
        raise ValueError(header.get("resultMsg", "알 수 없는 오류"))

# 주요 도시 리스트 (nx, ny)
cities = [
    {"city": "서울특별시", "nx": 55, "ny": 127},
    {"city": "부산광역시", "nx": 98, "ny": 76},
    {"city": "대구광역시", "nx": 89, "ny": 90},
    {"city": "인천광역시", "nx": 52, "ny": 124},
    {"city": "광주광역시", "nx": 58, "ny": 74},
    {"city": "대전광역시", "nx": 67, "ny": 100},
    {"city": "울산광역시", "nx": 102, "ny": 84},
    {"city": "세종특별자치시", "nx": 69, "ny": 107},
    {"city": "제주시", "nx": 52, "ny": 38},
    {"city": "서귀포시", "nx": 52, "ny": 36},
    {"city": "수원시", "nx": 57, "ny": 124},
    {"city": "성남시", "nx": 59, "ny": 125},
    {"city": "고양시", "nx": 54, "ny": 128},
    {"city": "춘천시", "nx": 73, "ny": 134},
    {"city": "원주시", "nx": 77, "ny": 123},
    {"city": "강릉시", "nx": 86, "ny": 137},
    {"city": "청주시", "nx": 63, "ny": 109},
    {"city": "충주시", "nx": 70, "ny": 114},
    {"city": "제천시", "nx": 75, "ny": 121},
    {"city": "천안시", "nx": 61, "ny": 106},
    {"city": "아산시", "nx": 59, "ny": 106},
    {"city": "서산시", "nx": 52, "ny": 103},
    {"city": "전주시", "nx": 64, "ny": 90},
    {"city": "군산시", "nx": 57, "ny": 90},
    {"city": "익산시", "nx": 60, "ny": 90},
    {"city": "목포시", "nx": 51, "ny": 64},
    {"city": "여수시", "nx": 66, "ny": 66},
    {"city": "순천시", "nx": 62, "ny": 66},
    {"city": "포항시", "nx": 93, "ny": 91},
    {"city": "구미시", "nx": 81, "ny": 88},
    {"city": "안동시", "nx": 87, "ny": 98},
    {"city": "창원시", "nx": 81, "ny": 77},
    {"city": "진주시", "nx": 75, "ny": 74},
    {"city": "김해시", "nx": 83, "ny": 78}
]

# 저장할 카테고리만 필터링
wanted_categories = {'TMP', 'SKY', 'PTY', 'WSD', 'VEC'}
all_items = []

for city in cities:
    print(f"{city['city']} 데이터 요청 중...")
    try:
        items = fetch_weather(city["nx"], city["ny"])

        # 필터링 + 도시명 추가
        filtered_items = [
            {**item, "city": city["city"]}
            for item in items
            if item["category"] in wanted_categories
        ]
        all_items.extend(filtered_items)
    except Exception as e:
        print(f"{city['city']} 데이터 요청 실패: {e}")

# 디렉토리 생성
os.makedirs("Test_JSON", exist_ok=True)

file_path = f"Test_JSON/vilage_fcst_filtered.json"

with open(file_path, 'w', encoding='utf-8') as f:
    json.dump(all_items, f, ensure_ascii=False, indent=4)

print(f"필터링된 도시별 날씨 JSON 저장 완료: {file_path}")
