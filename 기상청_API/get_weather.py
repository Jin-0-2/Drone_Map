import json

def extract_weather_info(file_path, date, time):
    with open(file_path, encoding='utf-8') as f:
        data = json.load(f)

    # 항목 이름 매핑
    categories = {
        "TMP": "기온",
        "WSD": "풍속",
        "VEC": "풍향",
        "PTY": "강수",
        "SKY": "하늘"
    }

    PTY_DICT = {
        "0": "없음",
        "1": "비",
        "2": "비/눈",
        "3": "눈",
        "4": "소나기"
    }

    SKY_DICT = {
        "1": "맑음",
        "3": "구름 많음",
        "4": "흐림"
    }

    def vec_to_direction(degree):
        degree = int(degree)
        directions = ["북", "북동", "동", "남동", "남", "남서", "서", "북서"]
        idx = int((degree + 22.5) % 360 // 45)
        return directions[idx]

    results_by_city = {}

    for item in data:
        if item["fcstDate"] == date and item["fcstTime"] == time and item["category"] in categories:
            city = item["city"].strip()
            name = categories[item["category"]]
            value = item["fcstValue"]

            if item["category"] == "PTY":
                value = PTY_DICT.get(value, f"알 수 없음({value})")
            elif item["category"] == "SKY":
                value = SKY_DICT.get(value, f"알 수 없음({value})")
            elif item["category"] == "VEC":
                direction = vec_to_direction(value)
                value = f"{value}° ({direction})"

            if city not in results_by_city:
                results_by_city[city] = {}
            results_by_city[city][name] = value

    return results_by_city

# weather 정보 추출
weather = extract_weather_info("Test_JSON/vilage_fcst_filtered.json", "20250601", "0900")

# list.json에 있는 위치 정보 병합
with open("예보\list.json", "r", encoding="utf-8") as f:
    location_data = json.load(f)

merged_data = []

for loc in location_data:
    city_name = loc["city"].strip()
    if city_name in weather:
        merged_data.append({
            "city": city_name,
            "lat": loc["lat"],
            "lon": loc["lon"],
            "weather": weather[city_name]
        })
    else:
        print(f"[경고] '{city_name}'의 날씨 정보 없음")

# 결과 출력 or 저장
print(json.dumps(merged_data, ensure_ascii=False, indent=2))
# 저장하고 싶으면 아래 주석 해제
with open("merged_weather_data.json", "w", encoding="utf-8") as f:
    json.dump(merged_data, f, ensure_ascii=False, indent=2)
