import cv2
import numpy as np
import os
import csv
import smtplib
import requests
import winsound
from email.message import EmailMessage
from datetime import datetime
import tkinter as tk
from PIL import Image, ImageTk
import math
import time


time.sleep(10)  # Windows ko camera ready hone ka time

cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)

if not cap.isOpened():
    print("Camera not available")
    exit()

    
# ================== BASE DIR ==================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE_DIR)

# ================== SOUND =====================
SOUND_FILE = os.path.join(BASE_DIR, "speech.wav")

def play_sound():
    if os.path.exists(SOUND_FILE):
        winsound.PlaySound(
            SOUND_FILE,
            winsound.SND_FILENAME | winsound.SND_ASYNC
        )

# ================== EMAIL =====================
EMAIL_USER = "ayushk10122004@gmail.com"
EMAIL_PASS = "zukw nmlc mdqw ivzz"

# ================== DIRECTORIES ===============
KNOWN_DIR = "known"
CAPTURE_DIR = "captures"
LOG_DIR = "logs"
LOG_FILE = os.path.join(LOG_DIR, "attendance.csv")

os.makedirs(CAPTURE_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)

# ================== FACE SETTINGS ==============
FACE_SIZE = (200, 200)
MATCH_CONF_THRESHOLD = 60

# ================== EMPLOYEE EMAIL ============
EMPLOYEE_EMAIL = "hr@outrightcrm.com"

# ================== OFFICE CONFIG =============
OFFICE_LAT = 28.5355
OFFICE_LNG = 77.3910
OFFICE_RADIUS_KM = 0.3
ALLOWED_IPS = set()

# ================== HAAR CASCADE ===============
face_cascade = cv2.CascadeClassifier(
    cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
)

# ================== LOAD KNOWN FACES ===========
faces_data, labels = [], []
label_map, stored_images = {}, {}
label_id = 0

for file in os.listdir(KNOWN_DIR):
    if file.lower().endswith((".jpg", ".png", ".jpeg")):
        name = os.path.splitext(file)[0].lower()
        path = os.path.join(KNOWN_DIR, file)

        img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
        faces = face_cascade.detectMultiScale(img, 1.3, 5)
        if len(faces) == 0:
            continue

        x, y, w, h = faces[0]
        face = cv2.resize(img[y:y+h, x:x+w], FACE_SIZE)
        face = cv2.equalizeHist(face)

        faces_data.append(face)
        labels.append(label_id)
        label_map[label_id] = name
        stored_images[name] = path
        label_id += 1

recognizer = cv2.face.LBPHFaceRecognizer_create()
recognizer.train(faces_data, np.array(labels))

# ================== HELPERS ====================
def get_public_ip():
    try:
        return requests.get("https://api.ipify.org", timeout=5).text
    except:
        return "UNKNOWN"

def get_distance_km(lat1, lon1, lat2, lon2):
    R = 6371
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * \
        math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))

def detect_office_location():
    location = "Outside Office"
    ip = None
    try:
        ip = get_public_ip()
        url = f"https://ipinfo.io/{ip}/json?token=a0a1f61fe1457d"
        response = requests.get(url, timeout=5).json()

        ip_addr = response.get("ip", "")
        org = (response.get("org") or "").lower()
        loc = response.get("loc", "")
        ip_parts = ip_addr.split(".")

        if ip_addr in ALLOWED_IPS:
            location = "Inside Office"
        elif len(ip_parts) >= 2 and ip_parts[0] == "49" and ip_parts[1] == "36" and "jio" in org:
            location = "Inside Office"
        elif len(ip_parts) >= 2 and ip_parts[0] == "122" and ip_parts[1] == "176" and "airtel" in org:
            location = "Inside Office"

        if loc:
            lat, lng = map(float, loc.split(","))
            if get_distance_km(lat, lng, OFFICE_LAT, OFFICE_LNG) <= OFFICE_RADIUS_KM:
                location = "Inside Office"

    except Exception as e:
        print("❌ Location detection error:", e)

    print(f"🌍 IP: {ip}, Location: {location}")
    return location

def save_log(name, location):
    now = datetime.now()
    date = now.strftime("%Y-%m-%d")
    time = now.strftime("%H:%M:%S")

    file_exists = os.path.isfile(LOG_FILE)
    with open(LOG_FILE, "a", newline="") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(["Name", "Date", "Time", "Location"])
        writer.writerow([name, date, time, location])

    return now.strftime("%Y-%m-%d_%H-%M-%S")

def flight_login_api(email, reason="Login"):
    try:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        url = (
            "https://php7.outrightcrm.in/hr_crm_new/index.php"
            "?entryPoint=flight_login"
            "&outright_token=test"
            "&flight_login=1"
            f"&email={requests.utils.quote(email)}"
        )
        payload = {
            "login_time": timestamp,
            "ip": get_public_ip() or "UNKNOWN",
            "reason": reason,
            "lunch_reason": "",
        }
        response = requests.post(url, data=payload, timeout=10)
        print("✈️ CRM STATUS:", response.status_code)
    except Exception as e:
        print("❌ CRM API ERROR:", e)

def send_email(name, captured_img, stored_img, date_time, location):
    try:
        msg = EmailMessage()
        msg["Subject"] = f"Face Login Detected: {name}"
        msg["From"] = EMAIL_USER
        msg["To"] = EMAIL_USER
        msg.set_content(f"""
Face Recognition Login Alert ✈️

Name: {name}
Date & Time: {date_time}
Location: {location}
""")
        for img_path in [captured_img, stored_img]:
            with open(img_path, "rb") as f:
                msg.add_attachment(
                    f.read(),
                    maintype="image",
                    subtype="jpeg",
                    filename=os.path.basename(img_path)
                )
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(EMAIL_USER, EMAIL_PASS)
            server.send_message(msg)
    except Exception as e:
        print("❌ Email Error:", e)

def show_popup(name, captured, stored, date_time, location):
    win = tk.Tk()
    win.title("Flight Login Successful")
    win.geometry("600x380")
    win.configure(bg="#1e1e1e")

    tk.Label(win, text="LOGIN SUCCESSFUL ✈️",
             fg="lime", bg="#1e1e1e",
             font=("Arial", 16, "bold")).pack(pady=5)

    tk.Label(win, text=f"Name: {name}", fg="white", bg="#1e1e1e").pack()
    tk.Label(win, text=f"Time: {date_time}", fg="white", bg="#1e1e1e").pack()
    tk.Label(win, text=f"Location: {location}", fg="cyan", bg="#1e1e1e").pack()

    frame = tk.Frame(win, bg="#1e1e1e")
    frame.pack(pady=10)

    cap_img = ImageTk.PhotoImage(Image.open(captured).resize((180, 180)))
    store_img = ImageTk.PhotoImage(Image.open(stored).resize((180, 180)))

    tk.Label(frame, image=cap_img).grid(row=0, column=0, padx=10)
    tk.Label(frame, image=store_img).grid(row=0, column=1, padx=10)

    win.after(3000, win.destroy)
    win.mainloop()

# ================== CAMERA =====================
cap = cv2.VideoCapture(0)
last_person = None

while True:
    ret, frame = cap.read()
    if not ret:
        break

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    faces = face_cascade.detectMultiScale(gray, 1.3, 5)

    for (x, y, w, h) in faces:
        face = cv2.resize(gray[y:y+h, x:x+w], FACE_SIZE)
        face = cv2.equalizeHist(face)

        label, confidence = recognizer.predict(face)

        if confidence < MATCH_CONF_THRESHOLD:
            name = label_map[label]

            if last_person != name:
                play_sound()  # 🔊 SOUND HERE

                location = detect_office_location()
                timestamp = save_log(name, location)

                capture_path = os.path.join(
                    CAPTURE_DIR, f"{name}_{timestamp}.jpg")
                cv2.imwrite(capture_path, frame[y:y+h, x:x+w])

                flight_login_api(EMPLOYEE_EMAIL)

                show_popup(
                    name,
                    capture_path,
                    stored_images[name],
                    timestamp.replace("_", " "),
                    location
                )

                send_email(
                    name,
                    capture_path,
                    stored_images[name],
                    timestamp.replace("_", " "),
                    location
                )

                last_person = name
        else:
            last_person = None

        cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 255, 0), 2)
        cv2.putText(frame, name if confidence < MATCH_CONF_THRESHOLD else "UNKNOWN",
                    (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                    (0, 255, 0) if confidence < MATCH_CONF_THRESHOLD else (0, 0, 255), 2)

    cv2.imshow("Flight Face Login System", frame)
    if cv2.waitKey(1) & 0xFF in [27, ord('q')]:
        break

cap.release()
cv2.destroyAllWindows()
