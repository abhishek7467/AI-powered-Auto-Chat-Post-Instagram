"""
Flask App Configuration
"""
import os
from datetime import timedelta
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Get base directory (parent of config folder, which is the app root)
basedir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))

class Config:
    # Flask
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'your-secret-key-change-in-production'
    
    # Database - Create db directory if it doesn't exist
    DB_DIR = os.path.join(basedir, 'db')
    os.makedirs(DB_DIR, exist_ok=True)
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or f'sqlite:///{os.path.join(DB_DIR, "app.db")}?timeout=20'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_timeout': 20,
        'pool_recycle': -1,
        'pool_pre_ping': True,
        'connect_args': {
            'timeout': 20,
            'check_same_thread': False
        }
    }
    
    # Upload settings
    UPLOAD_FOLDER = 'uploads'
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max file size
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
    
    # Instagram
    SESSION_FILE = os.getenv('SESSION_PATH', 'instagram_session/session.json')
    CREDENTIALS_FILE = 'credentials.json'
    
    # Instagram Credentials from .env
    INSTAGRAM_USERNAME = os.getenv('INSTAGRAM_USERNAME')
    INSTAGRAM_PASSWORD = os.getenv('INSTAGRAM_PASSWORD')
    
    # Caption settings
    STOPWORDS = ["is", "am", "are", "the", "a", "an", "to", "of", "in", "and", "or", "but", "with", "for", "at", "on"]
    MAX_HASHTAGS = 25
    
    # Batch settings
    DEFAULT_BATCH_SIZE = 5
    MAX_BATCH_SIZE = 20
    UPLOAD_DELAY = 10  # seconds between batches
    
    # AI Chat settings
    OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY')
    GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY')
    CHAT_DELAY = 5  # seconds between auto responses
    MAX_CHAT_HISTORY = 10  # number of messages to keep in context

class DevelopmentConfig(Config):
    DEBUG = True

class ProductionConfig(Config):
    DEBUG = False

config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}