import requests

url = "https://apihub.kma.go.kr/api/typ01/url/fct_shrt.php"
params = {
    "reg": "11B00000",        # 서울.인천.경기
    "tmfc": 0,                # 가장 최근 발표
    "disp": 1,                # CSV 형태로 요청
    "authKey": "iV7vwyAPRTqe78MgD-U6_Q"
}

res = requests.get(url, params=params)
res.encoding = 'euc-kr'  # CSV 인코딩
print(res.text)
