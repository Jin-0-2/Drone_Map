import time
import subprocess
from datetime import datetime

log_file = "log.txt"

while True:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{now}] 🔁 10분마다 스크립트 실행 중...")

    with open(log_file, "a", encoding="utf-8") as log:
        log.write(f"\n[{now}] 📌 new_기상청.py 실행\n")
        subprocess.run(["python", "기상청_API/new_기상청.py"], stdout=log, stderr=log)

        log.write(f"\n[{now}] 📌 예보받기final.py 실행\n")
        subprocess.run(["python", "기상청_API/예보받기final.py"], stdout=log, stderr=log)

    print(f"[{now}] ✅ 실행 완료. 10분 대기...\n")
    time.sleep(600)  # 10분 = 600초

# 수동 종료 방지 (실행 중에는 도달 안 함, 테스트용으로 유용)
input("❗종료하려면 Enter 키를 누르세요...")
