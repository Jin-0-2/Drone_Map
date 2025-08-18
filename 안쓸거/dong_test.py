import requests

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

d = get_dong_name(37.90425135637293, 128.42674255371097)

print(d)