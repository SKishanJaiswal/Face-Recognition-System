import sqlite3

def init_db():
    conn = sqlite3.connect("songs.db")
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS songs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            artist TEXT,
            emotion TEXT,
            youtube_link TEXT
        )
    """)

    conn.commit()
    conn.close()

init_db()