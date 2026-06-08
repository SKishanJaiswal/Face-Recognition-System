from flask import Flask, render_template, jsonify, request, redirect, url_for, flash, Response
from tensorflow.keras.models import load_model
import cv2
import numpy as np
import sqlite3
import os
import time
from collections import deque
from PIL import Image

# =============================
# Flask App Initialization
# =============================
app = Flask(__name__)
app.secret_key = "supersecretkey"

# =============================
# Database Setup
# =============================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "songs.db")

def get_songs_by_emotion(emotion, limit=5):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Use LOWER() to make it case-insensitive
    cursor.execute(
        "SELECT title, artist, youtube_link FROM songs WHERE LOWER(emotion)=LOWER(?) ORDER BY RANDOM() LIMIT ?",
        (emotion, limit)
    )

    songs = cursor.fetchall()
    conn.close()
    return songs

# =============================
# Load Model & Face Detector
# =============================
model = load_model("emotion_model.h5")

EMOTIONS = ['Angry', 'Disgust', 'Fear', 'Happy', 'Sad', 'Surprise', 'Neutral']

face_cascade = cv2.CascadeClassifier("haarcascade_frontalface_default.xml")
if face_cascade.empty():
    raise FileNotFoundError("Haarcascade file missing!")

# =============================
# Global Variables
# =============================
current_emotion = None
emotion_buffer = deque(maxlen=20)
final_emotion = None
last_cropped_face = None
detecting = False
start_time = None
DETECTION_TIME = 3
ready_for_detection = True

# =============================
# Reset Detection
# =============================
def reset_state():
    global emotion_buffer, final_emotion, last_cropped_face
    global detecting, start_time, ready_for_detection

    emotion_buffer.clear()
    final_emotion = None
    last_cropped_face = None
    detecting = False
    ready_for_detection = True
    start_time = None

# =============================
# Live Detection Stream
# =============================
def gen_frames():
    global final_emotion, emotion_buffer, detecting
    global start_time, ready_for_detection
    global last_cropped_face, current_emotion

    cap = cv2.VideoCapture(0)

    while True:
        success, frame = cap.read()
        if not success:
            break

        if ready_for_detection and not detecting:
            detecting = True
            start_time = time.time()
            ready_for_detection = False

        if detecting:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = face_cascade.detectMultiScale(gray, 1.3, 5)

            if len(faces) > 0:
                (x, y, w, h) = max(faces, key=lambda f: f[2]*f[3])
                roi = gray[y:y+h, x:x+w]
                last_cropped_face = frame[y:y+h, x:x+w]

                resized = cv2.resize(roi, (48,48))
                norm = resized.astype("float32") / 255.0
                norm = np.expand_dims(norm, axis=(0,-1))

                preds = model.predict(norm, verbose=0)[0]
                emotion_buffer.append(preds)

                # =============================
                # DRAW LIVE PROBABILITY BARS
                # =============================
                for i, (emotion, prob) in enumerate(zip(EMOTIONS, preds)):
                    bar_x = 10
                    bar_y = 50 + i * 30
                    bar_width = int(prob * 200)

                    # Background bar
                    cv2.rectangle(frame,
                                  (bar_x, bar_y),
                                  (bar_x + 200, bar_y + 20),
                                  (50, 50, 50), -1)

                    # Filled bar
                    cv2.rectangle(frame,
                                  (bar_x, bar_y),
                                  (bar_x + bar_width, bar_y + 20),
                                  (0, 255, 0), -1)

                    # Text
                    cv2.putText(frame,
                                f"{emotion}: {prob*100:.1f}%",
                                (bar_x + 5, bar_y + 15),
                                cv2.FONT_HERSHEY_SIMPLEX,
                                0.5,
                                (255, 255, 255),
                                1)

                cv2.rectangle(frame, (x, y), (x+w, y+h), (0,255,0), 2)

            else:
                emotion_buffer.clear()

            if final_emotion is None and len(emotion_buffer) > 0:
                if time.time() - start_time >= DETECTION_TIME:
                    avg = np.mean(emotion_buffer, axis=0)
                    final_emotion = EMOTIONS[np.argmax(avg)]
                    current_emotion = final_emotion
                    detecting = False

        if final_emotion:
            cv2.putText(frame,
                        f"Detected: {final_emotion}",
                        (10,30),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        1,
                        (0,255,255),
                        2)

        ret, buffer = cv2.imencode(".jpg", frame)
        frame = buffer.tobytes()

        yield (b"--frame\r\n"
               b"Content-Type: image/jpeg\r\n\r\n" + frame + b"\r\n")

    cap.release()

# =============================
# Routes
# =============================
@app.route("/")
def home():
    return render_template("home.html")

@app.route("/live_detection")
def live_detection():
    return render_template("index.html")

@app.route("/image_detection")
def image_detection():
    return render_template("image_detection.html")

@app.route('/video_feed')
def video_feed():
    return Response(gen_frames(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route("/test_emotion")
def test_emotion():
    return str(current_emotion)

@app.route("/detect_image", methods=["POST"])
def detect_image():
    file = request.files.get("file")
    if not file:
        return jsonify({"error":"No file uploaded!"})
    
    try:
        img = Image.open(file).convert("RGB")
        img_cv = np.array(img)
        gray = cv2.cvtColor(img_cv, cv2.COLOR_RGB2GRAY)

        faces = face_cascade.detectMultiScale(gray, 1.3, 5)
        if len(faces) == 0:
            return jsonify({"error": "No face detected!"})

        (x, y, w, h) = max(faces, key=lambda f: f[2]*f[3])
        roi = gray[y:y+h, x:x+w]

        resized = cv2.resize(roi, (48,48))
        norm = resized.astype("float32") / 255.0
        norm = np.expand_dims(norm, axis=(0,-1))

        preds = model.predict(norm, verbose=0)[0]
        emotion = EMOTIONS[np.argmax(preds)]

        global current_emotion
        current_emotion = emotion

        return jsonify({"emotion": emotion})
    
    except Exception as e:
        return jsonify({"error": str(e)})

@app.route("/songs")
def get_songs():
    global current_emotion

    if current_emotion is None:
        return jsonify([])

    songs = get_songs_by_emotion(current_emotion, limit=5)

    return jsonify([
        {
            "title": s[0],
            "artist": s[1],
            "youtube_link": s[2]
        } for s in songs
    ])

@app.route("/restart", methods=["POST"])
def restart():
    reset_state()
    return jsonify({"status": "started"})

@app.route("/face")
def face():
    global last_cropped_face

    if last_cropped_face is None:
        return ""

    ret, buffer = cv2.imencode(".jpg", last_cropped_face)
    return Response(buffer.tobytes(), mimetype='image/jpeg')

@app.route("/result")
def result():
    if detecting or final_emotion is None:
        return jsonify({"status": "detecting"})
    return jsonify({
        "status": "done",
        "emotion": final_emotion,
        "message": f"You look {final_emotion}. I have some songs for you 🎧"
    })

@app.route("/probabilities")
def probabilities():
    global emotion_buffer

    if len(emotion_buffer) == 0:
        return jsonify({})

    latest = emotion_buffer[-1]  # most recent prediction

    return jsonify({
        EMOTIONS[i]: float(latest[i])
        for i in range(len(EMOTIONS))
    })

@app.route("/admin", methods=["GET", "POST"])
def admin():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    if request.method == "POST":
        title = request.form.get("title")
        artist = request.form.get("artist")
        emotion = request.form.get("emotion")
        youtube_link = request.form.get("youtube_link")

        if title and artist and emotion and youtube_link:
            cursor.execute(
                "INSERT INTO songs (title, artist, emotion, youtube_link) VALUES (?, ?, ?, ?)",
                (title, artist, emotion, youtube_link)
            )
            conn.commit()
            flash("Song added successfully!", "success")

    cursor.execute("SELECT id, title, artist, emotion, youtube_link FROM songs")
    songs = cursor.fetchall()
    conn.close()

    return render_template("admin.html", songs=songs)

@app.after_request
def add_header(response):
    response.headers["Cache-Control"] = "no-store"
    return response

# =============================
# Run App
# =============================
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=True)