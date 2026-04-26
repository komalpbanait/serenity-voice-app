"""
config.py  –  All configuration for Serenity Voice Flask app
"""

import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # ── Flask ─────────────────────────────────────────
    SECRET_KEY = os.getenv('SECRET_KEY', 'serenity-voice-secret-change-in-prod')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024   # 16 MB

    # ── MySQL ─────────────────────────────────────────
    MYSQL_HOST     = os.getenv('MYSQL_HOST',     'localhost')
    MYSQL_USER     = os.getenv('MYSQL_USER',     'root')
    MYSQL_PASSWORD = os.getenv('MYSQL_PASSWORD', '')
    MYSQL_DB       = os.getenv('MYSQL_DB',       'serenity_voice')
    MYSQL_PORT     = int(os.getenv('MYSQL_PORT', 3306))

    # SQLAlchemy URI (used if you switch to SQLAlchemy later)
    SQLALCHEMY_DATABASE_URI = (
        f"mysql+pymysql://{MYSQL_USER}:{MYSQL_PASSWORD}"
        f"@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DB}"
    )

    # ── Uploads ───────────────────────────────────────
    UPLOAD_FOLDER  = os.path.join(os.path.dirname(__file__), 'uploads')
    ALLOWED_EXTS   = {'wav', 'mp3', 'ogg', 'flac', 'm4a', 'webm'}

    # ── ML Model ──────────────────────────────────────
    MODEL_PATH = os.path.join(os.path.dirname(__file__), 'ml', 'models', 'emotion_model.pkl')
