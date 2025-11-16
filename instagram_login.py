"""
Instagram Login - Session Generator
Run this file FIRST to generate session.json for the Flask app
"""
from instagrapi import Client
import os
from dotenv import load_dotenv
from pathlib import Path

# Load environment variables from .env file
load_dotenv()

username = os.getenv('INSTAGRAM_USERNAME')
password = os.getenv('INSTAGRAM_PASSWORD')
session_path = Path(os.getenv('SESSION_PATH', 'instagram_session/session.json'))

cl = Client()

def login_ins():
    """Login to Instagram and generate session.json"""
    print("\n" + "="*60)
    print("🔐 Instagram Session Generator")
    print("="*60 + "\n")
    
    # Check if credentials are loaded
    if not username or not password:
        print("❌ Error: Instagram credentials not found in .env file!")
        print("Please check your .env file contains:")
        print("INSTAGRAM_USERNAME=your_username")
        print("INSTAGRAM_PASSWORD=your_password")
        return None
    
    # Create instagram_session directory if it doesn't exist
    session_dir = session_path.parent
    if not session_dir.exists():
        session_dir.mkdir(parents=True, exist_ok=True)
        print(f"📁 Created directory: {session_dir}")
    
    # 1. Check if session file exists
    if session_path.exists():
        print("✅ Loading session from file...")
        cl.load_settings(session_path)
    
        try:
            cl.login(username, password)
            print("✅ Logged in using saved session!")
            print(f"👤 User: {username}")
        except Exception as e:
            print("⚠️  Saved session invalid. Logging in fresh...")
            session_path.unlink()
            cl.login(username, password)
            cl.dump_settings(session_path)
            print("✅ New session saved!")
            print(f"👤 User: {username}")
    
    else:
        # 2. No session file, login fresh and save
        print("⚠️  No session file found. Logging in...")
        cl.login(username, password)
        cl.dump_settings(session_path)
        print("✅ Session saved!")
        print(f"👤 User: {username}")
    
    print("\n" + "="*60)
    print(f"✅ Session saved to: {session_path}")
    print("✅ You can now run the Flask app: python3 app.py")
    print("="*60 + "\n")
    
    return cl

if __name__ == "__main__":
    login_ins()
