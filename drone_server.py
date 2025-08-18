from flask import Flask, request, Response, send_from_directory, jsonify, send_file
from flask_cors import CORS
import pyodbc
import os
import json
import csv
import datetime
import threading
import math
import requests
import base64
import zipfile
import io

app = Flask(__name__)
CORS(app)

# 현재 프로젝트 디렉토리 기준으로 layers 폴더 지정
IMAGE_DIR = os.path.join(app.root_path, 'layers')

# 기상청 JSON, CSV 파일 경로
WEATHER_FILE = os.path.join(app.root_path, 'output.json')
STATION_CSV = os.path.join(app.root_path, '지점번호.csv')

# region  내부함수들
# 문자열 또는 숫자를 float으로 변환. 실패 시 default 반환.
def safe_float(value, default=0.0):
    try:
        value = str(value).strip().split()[0]  # 첫 숫자만 추출 ("0   -" -> "0")
        return float(value)
    except:
        return default

# entry: dict, 한 지점의 기상 관측 데이터
# 반환: '맑음', '비', '눈', '바람' 중 하나
def get_weather_condition(entry):
    try:
        rn = float(entry.get("RN", -9))         # 강수량(mm)
        rn_day = safe_float(entry.get("RN_DAY", -9)) # 일강수량(mm)
        sd_day = safe_float(entry.get("SD_DAY", -9)) # 일 신적설(cm)
        ta = float(entry.get("TA", -999))       # 기온(°C)
        ws = float(entry.get("WS", -1))         # 풍속(m/s)

        if rn < 0: rn = 0
        if rn_day < 0: rn_day = 0
        if sd_day < 0: sd_day = 0

        # 눈 판단
        if sd_day > 0 or (ta <= 0 and rn > 0):
            return "눈"

        # 비 판단
        if rn > 0:
            return "비"

        # 바람 판단 (기준: 풍속 10m/s 이상)
        if ws >= 10:
            return "바람"

        return "맑음"

    except Exception:
        return "맑음" 


server_name = r"BIT\SQLEXPRESS"   # \\ 대신 \ 하나만 쓰고, r""로 raw 문자열 처리
db_name = "wb41"
sql_id = "aaa"
sql_pw = "1234"

# DB연결
def get_db_connection():
    conn_str = (
        r"DRIVER={ODBC Driver 17 for SQL Server};"
        fr"SERVER={server_name};"
        f"DATABASE={db_name};"
        f"UID={sql_id};"
        f"PWD={sql_pw};"
        "TrustServerCertificate=yes;"
    )
    return pyodbc.connect(conn_str)

# 기상청 JSON 데이터 읽기
def load_weather_data():
    with open(WEATHER_FILE, encoding='utf-8') as f:
        data = json.load(f)
    return data

# CSV -> 딕셔너리 변환 함수 (지점번호.csv)
def load_stations():
    stations = {}
    with open(STATION_CSV, encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            stations[row['지점명']] = {
                '지점번호': row['지점번호'],
                '위도': float(row['위도']),
                '경도': float(row['경도']),
            }
    return stations
    locations = set()
    with open(INIT_SCREEN_CSV, encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            locations.add(row['지점명'])
    return locations

# 드론 운용 여부 판단 코드
def assess_drone_operation(drone, weather):
    wind = float(weather["WS"])
    temp = float(weather["TA"])

    wind_max = drone["wind_max"]
    temp_min = drone["temp_min"]
    temp_max = drone["temp_max"]

    # → wind_ratio = 6 / 10 = 0.6 (즉, 60%)

    # 이렇게 계산해서:
    # 0.6 이하 → 풍속 여유 충분 → "운용 가능"
    # 0.6~0.8 → 좀 강한 바람 → "주의 필요"
    # 0.8~1.0 → 임계점 근접 → "권장하지 않음"
    # 1.0 → 초과 → "불가능"

    # 풍속 평가 (보수적 조정)
    wind_ratio = wind / wind_max
    if wind > wind_max:
        return "불가능"
    elif wind_ratio > 0.8:
        wind_status = "권장하지 않음"
    elif wind_ratio > 0.6:
        wind_status = "주의 필요"
    else:
        wind_status = "가능"

    # 온도 평가 (보수적 조정)
    if temp < temp_min or temp > temp_max:
        return "불가능"
    elif (temp_min <= temp < temp_min + 3) or (temp_max - 3 < temp <= temp_max):
        temp_status = "권장하지 않음"
    elif (temp_min + 3 <= temp < temp_min + 5) or (temp_max - 5 < temp <= temp_max - 3):
        temp_status = "주의 필요"
    else:
        temp_status = "가능"

    # 최종 판정
    levels = ["불가능", "권장하지 않음", "주의 필요", "가능"]
    return min(wind_status, temp_status, key=levels.index)

# 드론 이름으로 드론 스펙 빼오기 From DB
def get_drone_spec_from_db(drone_name):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # 파라미터는 튜플로 넘겨야 함
        cursor.execute("SELECT D_Name, D_Weight, D_Wind, D_Temp_min, D_Temp_max FROM D_Drone WHERE D_Name = ?", (drone_name,))
        row = cursor.fetchone()

        if row is None:
            return None

        drone_spec = {
            "name": row[0],
            "weight": row[1],
            "wind_max": row[2],
            "temp_min": row[3],
            "temp_max": row[4]
        }
        return drone_spec

    except Exception as e:
        print(f"DB 조회 오류: {e}")
        return None

    finally:
        if 'conn' in locals():
            conn.close()

# 운용 가능 여부 판단 # 초단기 실황
def assess_drone_operation_with_kma(drone_spec, kma_response_dict):
    """
    드론 스펙과 kma_response_dict 딕셔너리를 받아 운용 가능 여부 판단
    :param drone_spec: dict, {"wind_max": 최대 풍속(m/s), "temp_min": 최소 온도(°C), "temp_max": 최대 온도(°C), ...}
    :param kma_response_dict: dict, 예) {"PTY": "0", "REH": "35", "RN1": "0", "T1H": "27", "WSD": "2.4", "VEC": "38", ...}
    :return: dict, {"status": 운용 가능 등급, "reason": 설명, "wind": 풍속, "temp": 온도, "wind_dir": 풍향}
    """
    # 강수 형태 변환 테이블
    pty_map = {
        "0": "없음",
        "1": "비",
        "2": "비/눈",
        "3": "눈",
        "4": "소나기",
        "5": "빗방울",
        "6": "빗방울/눈날림",
        "7": "눈날림"
    }


    try:
        wind = float(kma_response_dict.get("WSD", -1))
        temp = float(kma_response_dict.get("T1H", -999))
        wind_dir = float(kma_response_dict.get("VEC", -999))
    except Exception as e:
        return {"status": "판단 오류", "reason": f"측정값 변환 오류: {e}", "wind": None, "temp": None, "wind_dir": None}

    wind_max = drone_spec.get("wind_max", 0)
    temp_min = drone_spec.get("temp_min", -999)
    temp_max = drone_spec.get("temp_max", 999)

    pty_code = kma_response_dict.get("PTY", "0")
    precipitation = pty_map.get(pty_code, "알 수 없음")

    # 풍속 운용 판단
    if wind < 0:
        wind_status = "측정 오류"
    else:
        wind_ratio = wind / wind_max if wind_max > 0 else 1.0
        if wind > wind_max:
            wind_status = "불가능"
        elif wind_ratio > 0.8:
            wind_status = "권장하지 않음"
        elif wind_ratio > 0.6:
            wind_status = "주의 필요"
        else:
            wind_status = "가능"

    # 온도 운용 판단
    if temp < temp_min or temp > temp_max:
        temp_status = "불가능"
    elif (temp_min <= temp < temp_min + 3) or (temp_max - 3 < temp <= temp_max):
        temp_status = "권장하지 않음"
    elif (temp_min + 3 <= temp < temp_min + 5) or (temp_max - 5 < temp <= temp_max - 3):
        temp_status = "주의 필요"
    else:
        temp_status = "가능"

    levels = ["불가능", "권장하지 않음", "주의 필요", "가능"]

    if "측정 오류" in [wind_status, temp_status]:
        final_status = "판단 오류"
        reason = "풍속 또는 온도 측정 오류 발생"
    else:
        final_status = min(wind_status, temp_status, key=levels.index)
        reasons = []
        if wind_status != "가능":
            reasons.append(f"풍속 {wind}m/s ({wind_status})")
        if temp_status != "가능":
            reasons.append(f"온도 {temp}°C ({temp_status})")
        reason = ", ".join(reasons) if reasons else "풍속 및 온도 모두 양호"

    return {
        "status": final_status,
        "reason": reason,
        "temp": temp,
        "wind": wind,
        "wind_dir": wind_dir,
        "precipitation": precipitation
    }

# 운용 가능 여부 판단 # 일반 기상
def assess_drone_operation_normal(drone_spec, kma_response_dict):
    """
    드론 스펙과 kma_response_dict 딕셔너리를 받아 운용 가능 여부 판단
    :param drone_spec: dict, {"wind_max": 최대 풍속(m/s), "temp_min": 최소 온도(°C), "temp_max": 최대 온도(°C), ...}
    :param kma_response_dict: dict, 예) {"PTY": "0", "REH": "35", "RN1": "0", "T1H": "27", "WSD": "2.4", "VEC": "38", ...}
    :return: dict, {"status": 운용 가능 등급, "reason": 설명, "wind": 풍속, "temp": 온도, "wind_dir": 풍향}
    """
    # 강수 형태 변환 테이블
    pty_map = {
        "0": "없음",
        "1": "비",
        "2": "비/눈",
        "3": "눈",
        "4": "소나기",
        "5": "빗방울",
        "6": "빗방울/눈날림",
        "7": "눈날림"
    }


    try:
        wind = float(kma_response_dict.get("WS", -1))
        temp = float(kma_response_dict.get("TA", -999))
        wind_dir = float(kma_response_dict.get("WD", -999))
    except Exception as e:
        return {"status": "판단 오류", "reason": f"측정값 변환 오류: {e}", "wind": None, "temp": None, "wind_dir": None}

    wind_max = drone_spec.get("wind_max", 0)
    temp_min = drone_spec.get("temp_min", -999)
    temp_max = drone_spec.get("temp_max", 999)

    pty_code = kma_response_dict.get("PTY", "0")
    precipitation = pty_map.get(pty_code, "알 수 없음")

    # 풍속 운용 판단
    if wind < 0:
        wind_status = "측정 오류"
    else:
        wind_ratio = wind / wind_max if wind_max > 0 else 1.0
        if wind > wind_max:
            wind_status = "불가능"
        elif wind_ratio > 0.8:
            wind_status = "권장하지 않음"
        elif wind_ratio > 0.6:
            wind_status = "주의 필요"
        else:
            wind_status = "가능"

    # 온도 운용 판단
    if temp < temp_min or temp > temp_max:
        temp_status = "불가능"
    elif (temp_min <= temp < temp_min + 3) or (temp_max - 3 < temp <= temp_max):
        temp_status = "권장하지 않음"
    elif (temp_min + 3 <= temp < temp_min + 5) or (temp_max - 5 < temp <= temp_max - 3):
        temp_status = "주의 필요"
    else:
        temp_status = "가능"

    levels = ["불가능", "권장하지 않음", "주의 필요", "가능"]

    if "측정 오류" in [wind_status, temp_status]:
        final_status = "판단 오류"
        reason = "풍속 또는 온도 측정 오류 발생"
    else:
        final_status = min(wind_status, temp_status, key=levels.index)
        reasons = []
        if wind_status != "가능":
            reasons.append(f"풍속 {wind}m/s ({wind_status})")
        if temp_status != "가능":
            reasons.append(f"온도 {temp}°C ({temp_status})")
        reason = ", ".join(reasons) if reasons else "풍속 및 온도 모두 양호"

    return {
        "status": final_status,
        "reason": reason,
        "temp": temp,
        "wind": wind,
        "wind_dir": wind_dir,
        "precipitation": precipitation
    }

# 위도/경도 > 기상청 격자 변환
def convert_to_grid(lat, lon):
    RE = 6371.00877  # 지구 반경(km)
    GRID = 5.0       # 격자 간격(km)
    SLAT1 = 30.0     # 표준위도 1
    SLAT2 = 60.0     # 표준위도 2
    OLON = 126.0     # 기준점 경도
    OLAT = 38.0      # 기준점 위도
    XO = 43          # 기준점 X좌표 (GRID)
    YO = 136         # 기준점 Y좌표 (GRID)

    DEGRAD = math.pi / 180.0
    re = RE / GRID
    slat1 = SLAT1 * DEGRAD
    slat2 = SLAT2 * DEGRAD
    olon = OLON * DEGRAD
    olat = OLAT * DEGRAD

    sn = math.tan(math.pi * 0.25 + slat2 * 0.5) / math.tan(math.pi * 0.25 + slat1 * 0.5)
    sn = math.log(math.cos(slat1) / math.cos(slat2)) / math.log(sn)
    sf = math.tan(math.pi * 0.25 + slat1 * 0.5)
    sf = (sf ** sn * math.cos(slat1)) / sn
    ro = math.tan(math.pi * 0.25 + olat * 0.5)
    ro = re * sf / (ro ** sn)

    ra = math.tan(math.pi * 0.25 + lat * DEGRAD * 0.5)
    ra = re * sf / (ra ** sn)
    theta = lon * DEGRAD - olon
    if theta > math.pi:
        theta -= 2.0 * math.pi
    if theta < -math.pi:
        theta += 2.0 * math.pi
    theta *= sn

    x = int(ra * math.sin(theta) + XO + 0.5)
    y = int(ro - ra * math.cos(theta) + YO + 0.5)
    return x, y


# 원하는 날짜 + 시간으로 예보 반환
def extract_weather_info(file_path, date, time):
    with open(file_path, encoding='utf-8') as f:
        data = json.load(f)

    # 항목 이름 매핑
    categories = {
        "T1H": "기온 (°C)",
        "WSD": "풍속 (m/s)",
        "VEC": "풍향",
        "PTY": "강수 형태",
        "SKY": "하늘 상태"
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


# endregion

# region 기상청 및 vworld에서 실시간 API 요청

# 위도/경도 > 행정동 이름 구하기(vWorld API)
def get_dong_name(lat, lon):
    url = f"http://api.vworld.kr/req/address"
    params = {
        'service': 'address',
        'request': 'getAddress',
        'version': '2.0',
        'format': 'json',
        'type': 'PARCEL',
        'point': f"{lon},{lat}",
        'key': '4617C907-683B-3E7E-BD86-FC36C5248F2F'
    }

    res = requests.get(url, params=params)
    res.raise_for_status()
    data = res.json()
    print(data)

    try:
        structure = data['response']['result'][0]['structure']
        city = structure.get('level1')      # 시/도
        district = structure.get('level2')  # 구/군
        dong = structure.get('level4L')     # 동
        if city and district and dong:
            dong = f"{city} {district} {dong}"
            return dong
        else:
            return None
    except (KeyError, IndexError):
        return None

# 기상청 초단기 실황 조회 (기상청 API)
def get_ultra_short_nowcast(lat, lon):
    # 1. 현재 시각 (정시 기준으로 맞춤)
    now = datetime.datetime.now()
    if now.minute < 40:
        now = now - datetime.timedelta(hours=1)
    base_date = now.strftime('%Y%m%d')
    base_time = now.strftime('%H') + "00"

    # 2. 좌표 변환
    nx, ny = convert_to_grid(lat, lon)

    # 3. API 요청 URL
    url = (
        "https://apihub.kma.go.kr/api/typ02/openApi/VilageFcstInfoService_2.0/"
        "getUltraSrtNcst" 
    )
    params = {
        "pageNo": 1,
        "numOfRows": 1000,
        "dataType": "JSON",
        "base_date": base_date,
        "base_time": base_time,
        "nx": nx,
        "ny": ny,
        "authKey" : "iV7vwyAPRTqe78MgD-U6_Q"
    }

    # 4. 요청 및 응답 처리
    response = requests.get(url, params=params)
    data = response.json()
    print(data)

    if data.get("response", {}).get("header", {}).get("resultCode") != "00":
        print("API 오류:", data["response"]["header"]["resultMsg"])
        return None

    items = data["response"]["body"]["items"]["item"]
    result = {item["category"]: item["obsrValue"] for item in items}

    return result

# endregion

# region 클라이언트의 API 요청
# 1) 이미지 레이어 제공 API (기존)
@app.route('/get-layer-zip')
def get_layer_zip():
    try:
        # 메모리에 ZIP 파일 생성
        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zipf:
            found = False
            for filename in os.listdir(IMAGE_DIR):
                if filename.endswith('.geojson'):
                    filepath = os.path.join(IMAGE_DIR, filename)
                    zipf.write(filepath, arcname=filename)
                    found = True

        if not found:
            return Response("❌ GeoJSON 파일이 없습니다.", status=404)

        # 버퍼 포인터 맨 앞으로 이동
        zip_buffer.seek(0)

        return send_file(
            zip_buffer,
            mimetype='application/zip',
            as_attachment=True,
            download_name='geojson_layers.zip'
        )

    except Exception as e:
        return Response(f"서버 오류: {e}", status=500)

# 5) 초기화면(로그인 전) 전체 지역별 풍속 정보 반환 API
@app.route('/get-initial-wind-speeds')
def get_initial_wind_speeds():
    stations = load_stations()
    weather_data = load_weather_data()

    wind_data = {}
    weather_condition_data = {}
    for entry in weather_data:
        stn = entry.get('STN')
        ws = entry.get('WS')
        wd = entry.get('WD')
        ta = entry.get('TA')
        if stn and ws not in ('-9', '', None) and wd not in ('-9', '', None):
            try:
                wind_data[str(stn)] = {
                    '풍속': float(ws),
                    '풍향': float(wd),
                    '온도': float(ta)
                }
                # 날씨 상태 판별 결과 저장
                weather_condition_data[str(stn)] = get_weather_condition(entry)
            except ValueError:
                pass

    result = []
    for name, info in stations.items():
        point_id = info['지점번호']
        
        # 🔴 해당 지점번호가 실제 기상청 데이터(wind_data)에 없으면 skip
        if point_id not in wind_data:
            continue

        wind = wind_data.get(point_id)
        날씨상태 = weather_condition_data.get(point_id, "맑음")

        result.append({
            '지점명': name,
            '지점번호': point_id,
            '위도': info['위도'],
            '경도': info['경도'],
            '풍속': wind['풍속'],
            '풍향': wind['풍향'],
            '온도': wind['온도'],
            '날씨상태': 날씨상태
        })

    return jsonify(result)

# 6) 로그인 후 화면 : 전체 지역 드론 별 풍속 정보 반환 API # 드론 선택 시
@app.route('/get-after-login-wind-speeds', methods=['POST'])
def get_after_login_wind_speeds():
    data = request.get_json()

    # 필수 항목 확인
    if not all(k in data for k in ('d_name',)):
        return jsonify({'error': '필수 항목(d_name)이 누락되었습니다.'}), 400
    
    d_name = data['d_name'].strip()

    stations = load_stations()
    weather_data = load_weather_data()

    # db에서 드론 스펙 찾아오기
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM D_Drone WHERE D_Name = ?", (d_name,))

    row = cursor.fetchall()

    if not row:
        return jsonify({'error': f"'{d_name}'에 해당하는 드론이 존재하지 않습니다."}), 404
    
    
    D_Name, D_Weight, D_Wind, D_Temp_min, D_Temp_max = row[0]

    drone_spec = {
        "wind_max": D_Wind,
        "temp_min": D_Temp_min,
        "temp_max": D_Temp_max
    }

    results = []

    for station_name, info in stations.items():
        point_id = info['지점번호']
        entry = next((e for e in weather_data if str(e.get("STN")) == str(point_id)), None)
        if not entry:
            continue

        assessment = assess_drone_operation_normal(drone_spec, entry)

        results.append({
            '지점명': station_name,
            '지점번호': point_id,
            '위도': info['위도'],
            '경도': info['경도'],
            '풍속': assessment['wind'],
            '풍향': assessment['wind_dir'],
            '온도': assessment['temp'],
            '강수형태': assessment['precipitation'],
            '운용등급': assessment['status'],
        })

    return jsonify(results)

# 회원가입
@app.route('/register', methods=['POST'])
def register_user():
    data = request.get_json()

    # 필수 항목 확인
    if not all(k in data for k in ('id', 'password', 'name')):
        return jsonify({'error': '필수 항목(id, password, name)이 누락되었습니다.'}), 400

    user_id = data['id'].strip()
    password = data['password'].strip()
    name = data['name'].strip()

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # ID 중복 확인
        cursor.execute("SELECT COUNT(*) FROM D_User WHERE id = ?", user_id)
        if cursor.fetchone()[0] > 0:
            return jsonify({'error': '이미 존재하는 ID입니다.'}), 409

        # INSERT
        cursor.execute(
            "INSERT INTO D_User (id, pw, name) VALUES (?, ?, ?)",
            user_id, password, name
        )
        conn.commit()

        return jsonify({'message': '회원 가입 성공'}), 201

    except Exception as e:
        return jsonify({'error': f'DB 오류: {str(e)}'}), 500

    finally:
        if 'conn' in locals():
            conn.close()

# 로그인
@app.route('/login', methods=['POST'])
def login_user():
    data = request.get_json()

    if not all(k in data for k in ('id', 'password')):
        return jsonify({'error': '필수 항목(id, password)이 누락되었습니다.'}), 400

    user_id = data['id'].strip()
    password = data['password'].strip()

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # 사용자 존재 확인 및 비밀번호 검증
        cursor.execute("SELECT name FROM D_User WHERE id = ? AND pw = ?", user_id, password)
        row = cursor.fetchone()

        if row:
            user_name = row[0]

            cursor.execute("SELECT D_Name FROM D_My_Drone WHERE User_Id = ?", (user_id,))
            drone_rows = cursor.fetchall()
            drone_names = [dr[0] for dr in drone_rows] if drone_rows else []

            return jsonify({
                'message': f'{user_name}님 환영합니다!',
                'name': user_name,
                'drones': drone_names
                }), 200
        else:
            return jsonify({'error': 'ID 또는 비밀번호가 올바르지 않습니다.'}), 401

    except Exception as e:
        return jsonify({'error': f'DB 오류: {str(e)}'}), 500

    finally:
        if 'conn' in locals():
            conn.close()

# 내 드론 추가(리스트 박스 선택)
@app.route('/add-my-drone', methods=['POST'])
def add_drone():
    data = request.get_json()

    if not all(k in data for k in ('userId', 'droneType')):
        return jsonify({'error': 'user_id와 drone_name이 모두 필요합니다.'}), 400

    user_id = data['userId'].strip()
    drone_name = data['droneType'].strip()

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # 동일한 사용자 + 드론 이름 중복 확인
        cursor.execute("""
            SELECT COUNT(*) FROM D_My_Drone WHERE User_Id = ? AND D_Name = ?
        """, (user_id, drone_name))
        if cursor.fetchone()[0] > 0:
            return jsonify({'error': '이미 같은 이름의 드론이 등록되어 있습니다.'}), 409

        # 드론 등록
        cursor.execute("""
            INSERT INTO D_My_Drone (User_Id, D_Name) VALUES (?, ?)
        """, (user_id, drone_name))
        conn.commit()

        return jsonify({'message': '드론이 성공적으로 등록되었습니다.'}), 201

    except Exception as e:
        return jsonify({'error': f'DB 오류: {str(e)}'}), 500

    finally:
        if 'conn' in locals():
            conn.close()

# 드론 이름들 리턴
@app.route('/drone-names', methods=['GET'])
def get_drone_names():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT D_Name FROM D_Drone")
        rows = cursor.fetchall()

        names = [row[0] for row in rows]

        #fhrm

        return jsonify(names), 200

    except Exception as e:
        return jsonify({'error': f'DB 오류: {str(e)}'}), 500

    finally:
        if 'conn' in locals():
            conn.close()

# 없는 드론 추가 및 내 드론에 등록
@app.route('/add-custom-drone', methods=['POST'])
def add_custom_drone():
    data = request.get_json()

    # 입력 검증
    required_keys = ('user_id', 'd_name', 'weight', 'wind_limit', 'temp_min', 'temp_max')
    if not all(k in data for k in required_keys):
        return jsonify({'error': '필수 항목이 누락되었습니다.'}), 400

    user_id = data['user_id'].strip()
    d_name = data['d_name'].strip()
    weight = data['weight']
    wind_limit = data['wind_limit']
    temp_min = data['temp_min']
    temp_max = data['temp_max']

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # 1. D_Drone 테이블에 드론 제원 정보 INSERT (이미 있으면 생략)
        cursor.execute("SELECT COUNT(*) FROM D_Drone WHERE D_Name = ?", d_name)
        if cursor.fetchone()[0] == 0:
            cursor.execute("""
                INSERT INTO D_Drone (D_Name, D_Weight, D_Wind, D_Temp_min, D_Temp_max)
                VALUES (?, ?, ?, ?, ?)
            """, d_name, weight, wind_limit, temp_min, temp_max)

        # 2. D_My_Drone 테이블에 사용자-드론 정보 INSERT
        cursor.execute("SELECT COUNT(*) FROM D_My_Drone WHERE User_Id = ? AND D_Name = ?", user_id, d_name)
        if cursor.fetchone()[0] == 0:
            cursor.execute("""
                INSERT INTO D_My_Drone (D_Name, User_Id)
                VALUES (?, ?)
            """, d_name, user_id)

        conn.commit()

        return jsonify({'message': '드론 등록 완료'}), 201

    except Exception as e:
        return jsonify({'error': f'DB 오류: {str(e)}'}), 500

    finally:
        if 'conn' in locals():
            conn.close()

# 드론 운용 가능 여부 판단
@app.route('/drone-operation-status', methods=['POST'])
def drone_operation_status():
    data = request.get_json()
    
    if not all(k in data for k in ('user_id', 'drone_name', 'stn')):
        return jsonify({'error': 'user_id, drone_name, stn이 필요합니다.'}), 400

    user_id = data['user_id'].strip()
    drone_name = data['drone_name'].strip()
    stn = str(data['stn']).strip()

    try:
        # 1. 드론 정보 조회
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT D_Wind, D_Temp_min, D_Temp_max
            FROM D_Drone
            WHERE D_Name = ?
        """, drone_name)
        row = cursor.fetchone()
        if not row:
            return jsonify({'error': '드론 정보가 없습니다.'}), 404

        drone = {
            "wind_max": float(row[0]),
            "temp_min": float(row[1]),
            "temp_max": float(row[2])
        }

        # 2. 날씨 정보 조회
        weather_data = load_weather_data()
        weather = next((e for e in weather_data if str(e.get("STN")) == stn), None)
        if not weather:
            return jsonify({'error': f'{stn}에 해당하는 기상 정보가 없습니다.'}), 404

        # 3. 운용 가능 여부 판단
        result = assess_drone_operation(drone, weather)

        return jsonify({
            "result": result,
            "drone": drone,
            "weather": {
                "WS": weather.get("WS"),
                "TA": weather.get("TA")
            }
        }), 200

    except Exception as e:
        return jsonify({'error': f'서버 오류: {str(e)}'}), 500

    finally:
        if 'conn' in locals():
            conn.close()

# 클라(위/경도, 드론이름), 초단기실황이랑 조회 > 
@app.route("/drone_weather", methods=["POST"])
def drone_weather():
    data = request.json
    lat = data["lat"]
    lon = data["lon"]
    drone_name = data["drone_name"]

    # 법정동이름
    legalDongName = get_dong_name(lat, lon)

    drone = get_drone_spec_from_db(drone_name)
    if drone is None:
        return jsonify({"error": f"드론 스펙 정보가 없습니다: {drone_name}"}), 400

    weather_data = get_ultra_short_nowcast(lat, lon)
    if weather_data is None:
        return jsonify({"error": "기상청 API 오류 발생"}), 500

    assessment = assess_drone_operation_with_kma(drone, weather_data)

    response_data = {
        "legalDongName" : legalDongName,
        "drone": drone_name,
        "lat": lat,
        "lon": lon,
        "weather": weather_data,
        "assessment": assessment
    }
    print(response_data)

    return jsonify(response_data)

# 위에거 하고 ★ 누를 시 즐겨찾기 등록
@app.route("/drone_weather_BookMark", methods=["POST"])

# 클라에서 유저 id를 받아 보유한 드론 반환, 로그인 후 햄버거 버튼 옆에 드론 선택 박스에 띄울거
@app.route('/get-user-drones', methods=['POST'])
def get_user_drones():
    data = request.json  # request.json() -> .json 로 수정해야 함
    
    if 'user_id' not in data:
        return jsonify({'error': '필수 항목(user_id)이 누락되었습니다.'}), 400

    user_id = data['user_id'].strip()

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            SELECT D_Name FROM D_My_Drone WHERE User_Id = ?
        """, (user_id,))
        rows = cursor.fetchall()
    finally:
        conn.close()

    if not rows:
        return jsonify({'error': '해당 유저가 보유한 드론이 없습니다.'}), 404

    # Row 객체에서 컬럼값만 뽑아서 리스트 생성
    drones = [row[0] for row in rows]  # row[0] = D_Name 컬럼 값
    d = jsonify(drones)

    return d

# 마이페이지
# 비밀번호 변경
@app.route('/change_password', methods=['POST'])
def change_password():
    data = request.get_json()

    if not all(k in data for k in ('id', 'new_password')):
        return jsonify({'error': '필수 항목(id, current_password, new_password)이 누락되었습니다.'}), 400

    user_id = data['id'].strip()
    new_pw = data['new_password'].strip()

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # 비밀번호 업데이트
        cursor.execute("UPDATE D_User SET pw = ? WHERE id = ?", (new_pw, user_id))
        conn.commit()

        return jsonify({'message': '비밀번호가 성공적으로 변경되었습니다.'}), 200

    except Exception as e:
        return jsonify({'error': f'DB 오류: {str(e)}'}), 500

    finally:
        if 'conn' in locals():
            conn.close()

# 클라에서 선택된 드론 이름 > DB > 정보 전송(전부다)
@app.route('/get_drone_info', methods=['POST'])
def get_drone_info():
    data = request.get_json()

    if 'drone_name' not in data:
        return jsonify({'error': 'drone_name 항목이 누락되었습니다.'}), 400

    drone_name = data['drone_name'].strip()
  
    try:
        return jsonify(get_drone_spec_from_db(drone_name)), 200

    except Exception as e:
        return jsonify({'error': f'DB 오류: {str(e)}'}), 500

# 클라에서 선택된 드론 이름 + ID > DB에서 삭제
@app.route('/delete_drone', methods=['POST'])
def delete_drone():
    data = request.get_json()

    if not all(k in data for k in ('user_id', 'drone_name')):
        return jsonify({'error': 'user_id 또는 drone_name 항목이 누락되었습니다.'}), 400

    user_id = data['user_id'].strip()
    drone_name = data['drone_name'].strip()

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # 해당 user_id와 drone_name에 맞는 드론 삭제
        cursor.execute("DELETE FROM D_My_Drone WHERE User_Id = ? AND D_Name = ?", (user_id, drone_name))
        conn.commit()

        if cursor.rowcount == 0:
            return jsonify({'error': '해당 사용자의 드론이 존재하지 않습니다.'}), 404

        return jsonify({'message': f'{drone_name} 드론이 삭제되었습니다.'}), 200

    except Exception as e:
        return jsonify({'error': f'DB 오류: {str(e)}'}), 500

    finally:
        if 'conn' in locals():
            conn.close()
#짬처리 ********************************************************************************** 숙제
# 클라이언트에서 다른 날짜 정보 요청(년월(YYYYMMDD), 시간대(HHMM))
@app.route('/next_weather', methods=['POST'])
def next_weather():
    data = request.get_json()
    if not all(k in data for k in ('base_year', 'base_time')):
        return jsonify({'error': 'base_year 또는 base_time 항목이 누락되었습니다.'}), 400
    
    base_year = data['base_year'].strip()   #YYYYMMDD
    base_time = data['base_time'].strip()   #HHMM

    weather = extract_weather_info("Test_JSON/vilage_fcst_filtered.json", base_year, base_time)

    # list.json에 있는 위치 정보 병합
    with open("기상청_API\list.json", "r", encoding="utf-8") as f:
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

    return jsonify(merged_data)
    # {
    #     "city": "부산광역시",
    #     "lat": 35.1796,
    #     "lon": 129.0756,
    #     "weather": {
    #       "기온": "22",
    #       "풍향": "299° (북서)",
    #       "풍속": "3",
    #       "하늘": "맑음",
    #       "강수": "없음"
    #     }
    #   },

#짬처리 **********************************************************************************
# endregion


print("✅ 로컬 이미지 서버 실행 중... (output_images 사용)")

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)