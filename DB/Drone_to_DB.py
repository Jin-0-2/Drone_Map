import pandas as pd

file_path = 'dron_sp.xlsx'

df = pd.read_excel(file_path)

# 이름이 빈 값인 행 제거
df = df[df['드론'].notna() & (df['드론'].str.strip() != '')]

# 무게(g) 컬럼의 '<' 문자 제거하고 숫자로 변환
df['무게(g)'] = df['무게(g)'].astype(str).str.replace('<', '').astype(float)

# 작동 온도 최저, 최고 숫자형 변환 (오류 무시)
df['작동 온도 최저'] = pd.to_numeric(df['작동 온도 최저'], errors='coerce')
df['작동 온도 최고'] = pd.to_numeric(df['작동 온도 최고'], errors='coerce')

# 데이터프레임 전체 출력
print(df)


import pyodbc

server_name = r"BIT\SQLEXPRESS"   # \\ 대신 \ 하나만 쓰고, r""로 raw 문자열 처리
db_name = "wb41"
sql_id = "aaa"
sql_pw = "1234"

conn_str = (
    "DRIVER={SQL Server Native Client 10.0};"
    f"SERVER={server_name};"
    f"DATABASE={db_name};"
    f"UID={sql_id};"
    f"PWD={sql_pw}"
)

try:
    conn = pyodbc.connect(conn_str)
    cursor = conn.cursor()
    print("연결 성공")

    # 데이터 삽입 코드
    insert_sql = """
        INSERT INTO D_Drone (D_Name, D_Weight, D_Wind, D_Temp_min, D_Temp_max)
        VALUES (?, ?, ?, ?, ?)
    """

    for _, row in df.iterrows():
        cursor.execute(insert_sql,
                       row['드론'],
                       row['무게(g)'],
                       row['내풍 가능 최대 풍속(m/s)'],
                       row['작동 온도 최저'],
                       row['작동 온도 최고'])

    conn.commit()
    print("데이터 삽입 완료")

    cursor.close()
    conn.close()

except Exception as e:
    print("연결 실패 또는 삽입 오류:", e)
