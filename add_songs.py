import sqlite3
import os

# Path to songs.db
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "songs.db")

# Songs to add (title, artist, emotion, youtube_link)
songs = [
    ("Happy Vibes", "Artist1", "Happy", "https://youtube.com/..."),
    ("Sad Melody", "Artist2", "Sad", "https://youtube.com/..."),
    ("Angry Beats", "Artist3", "Angry", "https://youtube.com/..."),
    ("Fearful Tune", "Artist4", "Fear", "https://youtube.com/..."),
    ("Surprise Song", "Artist5", "Surprise", "https://youtube.com/...")
]

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

cursor.executemany(
    "INSERT INTO songs (title, artist, emotion, youtube_link) VALUES (?, ?, ?, ?)",
    songs
)

conn.commit()
conn.close()

print("Songs added successfully!")