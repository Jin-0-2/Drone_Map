import requests
import json
from datetime import datetime

def parse_kma_line(line):
    return {
        "TM": line[0:12].strip(),
        "STN": line[13:16].strip(),
        "WD": line[17:20].strip(),
        "WS": line[21:25].strip(),
        "GST_WD": line[26:29].strip(),
        "GST_WS": line[30:34].strip(),
        "GST_TM": line[35:38].strip(),
        "PA": line[39:45].strip(),
        "PS": line[46:52].strip(),
        "PT": line[53:56].strip(),
        "PR": line[57:62].strip(),
        "TA": line[63:68].strip(),
        "TD": line[69:74].strip(),
        "HM": line[75:79].strip(),
        "PV": line[80:85].strip(),
        "RN": line[86:91].strip(),
        "RN_DAY": line[92:97].strip(),
        "RN_JUN": line[98:103].strip(),
        "RN_INT": line[104:109].strip(),
        "SD_HR3": line[110:115].strip(),
        "SD_DAY": line[116:121].strip(),
        "SD_TOT": line[122:127].strip(),
        "WC": line[128:131].strip(),
        "WP": line[132:135].strip(),
        "WW": line[136:158].strip(),
        "CA_TOT": line[158:161].strip(),
        "CA_MID": line[162:165].strip(),
        "CH_MIN": line[166:169].strip(),
        "CT": line[170:178].strip(),
        "CT_TOP": line[178:181].strip(),
        "CT_MID": line[181:184].strip(),
        "CT_LOW": line[184:187].strip(),
        "VS": line[188:192].strip(),
        "SS": line[193:197].strip(),
        "SI": line[198:203].strip(),
        "ST_GD": line[204:207].strip(),
        "TS": line[208:212].strip(),
        "TE_005": line[213:217].strip(),
        "TE_01": line[218:222].strip(),
        "TE_02": line[223:227].strip(),
        "TE_03": line[228:232].strip(),
        "ST_SEA": line[233:236].strip(),
        "WH": line[237:241].strip(),
        "BF": line[242:244].strip(),
        "IR": line[245:247].strip(),
        "IX": line[248:250].strip(),
    }

def fetch_and_save_weather():
    # now = datetime.now()
    # date_str = now.strftime("%Y%m%d%H%M")  # YYYYMMDDHHMI 포맷
    base_url = "https://apihub.kma.go.kr/api/typ01/url/kma_sfctm2.php"
    params = {
        # "tm": date_str,
        "stn": "0",
        "help": "0",
        "authKey": "iV7vwyAPRTqe78MgD-U6_Q"
    }

    response = requests.get(base_url, params=params)
    response.encoding = 'utf-8'

    if response.status_code == 200:
        raw_text = response.text
        lines = raw_text.splitlines()
        data_lines = []
        for line in lines:
            if line.strip() == "" or line.startswith("#"):
                continue
            if line[0:12].isdigit():
                data_lines.append(line)

        parsed_data = [parse_kma_line(line) for line in data_lines]

        with open("output.json", "w", encoding="utf-8") as f:
            json.dump(parsed_data, f, ensure_ascii=False, indent=2)

        print(f"[{datetime.now()}] 파싱 완료 및 output.json 저장됨.")
    else:
        print("HTTP 요청 실패:", response.status_code)
        print(response.text)

fetch_and_save_weather()