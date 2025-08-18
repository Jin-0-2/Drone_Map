import tkinter as tk
from tkintermapview import TkinterMapView
from PIL import Image, ImageTk
import requests
from io import BytesIO

# 서버에 저장된 레이어 이름
LAYER_MAP = {
    "비행금지구역": "비행금지구역",
    "비행제한구역": "비행제한구역",
}

selected_layers = set()

# 지도 크기
WIDTH, HEIGHT = 800, 600

def fetch_layer_image(layer_name):
    """서버에서 투명 PNG 이미지를 가져와서 PIL 이미지로 반환"""
    url = f"http://localhost:5000/get-layer-image?layer={LAYER_MAP[layer_name]}"
    try:
        response = requests.get(url)
        if response.status_code == 200 and "image" in response.headers.get("Content-Type", ""):
            img = Image.open(BytesIO(response.content)).convert("RGBA")
            return img.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
        else:
            print(f"❌ 이미지 요청 실패 ({layer_name}): {response.status_code}")
    except Exception as e:
        print(f"❌ 예외 발생 ({layer_name}): {e}")
    return None

def update_overlay():
    """선택된 레이어를 불러와서 합성하고 캔버스에 표시"""
    if not selected_layers:
        base = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    else:
        base = None
        for layer in selected_layers:
            img = fetch_layer_image(layer)
            if img:
                if base is None:
                    base = img
                else:
                    base = Image.alpha_composite(base, img)
        if base is None:
            base = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))  # 투명 이미지

    tk_img = ImageTk.PhotoImage(base)
    canvas.delete("all")
    canvas.create_image(0, 0, anchor=tk.NW, image=tk_img)
    canvas.image = tk_img  # 참조 유지

def toggle_layer(name):
    if name in selected_layers:
        selected_layers.remove(name)
    else:
        selected_layers.add(name)
    update_overlay()

# Tkinter UI 설정
root = tk.Tk()
root.title("지도 + 서버 오버레이")
root.geometry(f"{WIDTH}x{HEIGHT+100}")  # 버튼 높이 고려

# 지도 위젯
map_widget = TkinterMapView(root, width=WIDTH, height=HEIGHT)
map_widget.set_position(36.0, 128.0)
map_widget.set_zoom(7)
map_widget.place(x=0, y=0)

# 오버레이 캔버스
canvas = tk.Canvas(root, width=WIDTH, height=HEIGHT, highlightthickness=0)
canvas.place(x=0, y=0)

# 버튼 영역
button_frame = tk.Frame(root)
button_frame.pack(side=tk.BOTTOM, pady=10)

for name in LAYER_MAP:
    btn = tk.Button(button_frame, text=name, command=lambda n=name: toggle_layer(n))
    btn.pack(side=tk.LEFT, padx=5)

root.mainloop()
