import requests
from PIL import Image, ImageTk
from io import BytesIO
import tkinter as tk

LAYER_MAP = {
    "비행금지구역": "비행금지구역",
    "비행제한구역": "비행제한구역",
    "경량항공기 이착륙장": "경량항공기 이착륙장",
    "관제권": "관제권",
    "비행장교통구역": "비행장교통구역",
    "위험구역": "위험구역",
    "경계구역": "경계구역",
    "문화유산보호도": "문화유산보호도",
    "국립자연공원": "국립자연공원",
    "초경량비행장치 가능": "초경량비행장치 가능",
}

selected_layers = set()

WIDTH, HEIGHT = 800, 600

def fetch_layer_image(layer_name, width, height):
    url = f"http://localhost:5000/get-layer-image?layer={LAYER_MAP[layer_name]}"
    try:
        response = requests.get(url)
        if response.status_code == 200 and "image" in response.headers.get("Content-Type", ""):
            img = Image.open(BytesIO(response.content)).convert("RGBA")
            img = img.resize((width, height), Image.Resampling.LANCZOS)
            return img
        else:
            print(f"❌ '{layer_name}' 이미지 요청 실패: {response.status_code}")
    except Exception as e:
        print(f"❌ 예외 발생: {e}")
    return None

def update_map():
    canvas_width = canvas.winfo_width()
    canvas_height = canvas.winfo_height()
    if canvas_width <= 1 or canvas_height <= 1:
        canvas_width, canvas_height = WIDTH, HEIGHT

    base = Image.new("RGBA", (canvas_width, canvas_height), (255, 255, 255, 255))  # 흰 배경

    for layer in selected_layers:
        img = fetch_layer_image(layer, canvas_width, canvas_height)
        if img:
            base = Image.alpha_composite(base, img)

    photo_img = ImageTk.PhotoImage(base)
    canvas.delete("all")
    canvas.create_image(0, 0, anchor=tk.NW, image=photo_img)
    canvas.image = photo_img  # reference 유지

def toggle_layer(layer_name):
    if layer_name in selected_layers:
        selected_layers.remove(layer_name)
    else:
        selected_layers.add(layer_name)
    update_map()

def on_resize(event):
    canvas.configure(width=event.width, height=event.height)
    update_map()

# Tkinter UI 설정
root = tk.Tk()
root.title("드론 중첩 이미지 뷰어")
root.geometry(f"{WIDTH}x{HEIGHT+100}")

root.grid_rowconfigure(0, weight=1)
root.grid_columnconfigure(0, weight=1)

canvas = tk.Canvas(root, width=WIDTH, height=HEIGHT, highlightthickness=0)
canvas.grid(row=0, column=0, sticky="nsew")

root.bind("<Configure>", on_resize)

button_frame = tk.Frame(root)
button_frame.grid(row=1, column=0, sticky="ew", padx=5, pady=5)
button_frame.grid_columnconfigure((0,1,2,3), weight=1)

row_idx = 0
col_idx = 0
for name in LAYER_MAP.keys():
    btn = tk.Button(button_frame, text=name, width=20,
                    command=lambda n=name: toggle_layer(n))
    btn.grid(row=row_idx, column=col_idx, padx=2, pady=2, sticky="ew")
    col_idx += 1
    if col_idx > 3:
        col_idx = 0
        row_idx += 1

update_map()
root.mainloop()
