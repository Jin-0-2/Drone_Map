import requests
import pandas as pd
from datetime import datetime, timedelta

now = datetime.now()
base_date = now.strftime('%Y%m%d')

# 가장 최근 발표 시간으로 맞추기
def get_base_time():
    h = now.hour
    if h < 2:
        return "2300"
    for t in [2, 5, 8, 11, 14, 17, 20, 23]:
        if h < t:
            return f"{t-3:02}00"
    return "2300"

url = "https://apihub.kma.go.kr/api/typ02/openApi/VilageFcstInfoService_2.0/getVilageFcst"
base_time = get_base_time()
params = {
    "authKey": "iV7vwyAPRTqe78MgD-U6_Q",
    "pageNo": "1",
    "numOfRows": "1000",
    "dataType": "JSON",  # 또는 XML
    "base_date": base_date,  # 예시 날짜
    "base_time": "2000",       # 발표 시각
    "nx": 55,  # 격자 X
    "ny": 127  # 격자 Y
}

res = requests.get(url, params=params)
data = res.json()
print(data)

items = data["response"]["body"]["items"]["item"]
df = pd.DataFrame(items)
print(df)
