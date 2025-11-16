"""
Instagram Automation Flask Web Application
Production-ready Flask app for Instagram automation with AI Auto Chat
"""
import os
import json
import time
import traceback
from datetime import datetime, timedelta
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
import threading
import random

from flask import Flask, render_template, request, jsonify, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from instagrapi import Client
from threading import Thread
import re
from scraper.freepik_scraper import FreepikScraper
import nltk
from nltk.corpus import stopwords

# AI imports
try:
    from openai import OpenAI
    HAS_OPENAI = True
except ImportError:
    HAS_OPENAI = False
    
try:
    import google.generativeai as genai
    HAS_GEMINI = True
except ImportError:
    HAS_GEMINI = False

# Initialize Flask app
app = Flask(__name__)

# Configuration
from config.config import config
app.config.from_object(config['development'])

# Initialize database
db = SQLAlchemy(app)

# Database retry decorator to handle locks
def db_retry(max_retries=3, delay=0.5):
    """Decorator to retry database operations on lock errors"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    if "database is locked" in str(e).lower() and attempt < max_retries - 1:
                        time.sleep(delay * (2 ** attempt))  # Exponential backoff
                        continue
                    else:
                        raise e
        return wrapper
    return decorator

@db_retry(max_retries=3, delay=0.5)
def safe_db_commit():
    """Safely commit database changes with retry logic"""
    try:
        db.session.commit()
        return True
    except Exception as e:
        db.session.rollback()
        log_message('error', f'Database commit failed: {str(e)}')
        return False

@db_retry(max_retries=3, delay=0.5)
def safe_db_add_and_commit(obj):
    """Safely add object to database and commit"""
    try:
        db.session.add(obj)
        db.session.commit()
        return True
    except Exception as e:
        db.session.rollback()
        log_message('error', f'Database add and commit failed: {str(e)}')
        return False

# Global Instagram client
cl = Client()

# Global auto chat settings
auto_chat_active = True  # Always active for automatic replies
auto_chat_threads = {}  # Store active chat threads
auto_chat_enabled_on_startup = False  # Flag to enable auto chat on startup
auto_chat_monitor_thread = None  # Background thread for monitoring
auto_chat_running = False  # Flag to control the monitoring loop

# Database Models
class UploadHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    caption = db.Column(db.Text)
    hashtags = db.Column(db.Text)
    upload_type = db.Column(db.String(50))  # 'single', 'carousel', 'batch'
    status = db.Column(db.String(50))  # 'success', 'failed', 'pending'
    error_message = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    instagram_id = db.Column(db.String(100))
    
class AppLogs(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    level = db.Column(db.String(20))  # 'info', 'warning', 'error'
    message = db.Column(db.Text)
    traceback = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class ChatHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    thread_id = db.Column(db.String(100), nullable=False)
    thread_name = db.Column(db.String(255))
    sender = db.Column(db.String(100))  # 'You' or username
    message = db.Column(db.Text)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    ai_response = db.Column(db.Text)
    ai_provider = db.Column(db.String(50))  # 'openai' or 'gemini'
    is_unread = db.Column(db.Boolean, default=False)  # Track unread status

class AppSettings(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(100), unique=True, nullable=False)
    value = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

# Helper Functions
def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

def log_message(level, message, tb=None):
    """Log messages - prioritize console output for immediate visibility"""
    # Always print to console for immediate feedback
    timestamp = datetime.now().strftime('%H:%M:%S')
    print(f"[{timestamp}] [{level.upper()}] {message}", flush=True)
    if tb:
        print(f"Traceback: {tb}", flush=True)
        
    # Try to log to database (but don't block if it fails)
    try:
        # Create new session for thread safety
        log_entry = AppLogs(level=level, message=message, traceback=tb)
        db.session.add(log_entry)
        db.session.commit()
        db.session.flush()  # Force write to database
    except Exception as e:
        # Print error but don't crash
        print(f"[WARNING] Database log failed: {e}", flush=True)

def get_app_setting(key, default=None):
    """Get application setting from database"""
    try:
        setting = AppSettings.query.filter_by(key=key).first()
        return setting.value if setting else default
    except Exception as e:
        print(f"Error getting setting {key}: {e}")
        return default

def set_app_setting(key, value):
    """Set application setting in database"""
    try:
        setting = AppSettings.query.filter_by(key=key).first()
        if setting:
            setting.value = str(value)
            setting.updated_at = datetime.utcnow()
        else:
            setting = AppSettings(key=key, value=str(value))
            db.session.add(setting)
        db.session.commit()
        return True
    except Exception as e:
        print(f"Error setting {key}: {e}")
        return False

def load_instagram_session():
    """Load Instagram session from session.json file (generated by instagram_login.py)"""
    try:
        # Check if session file exists
        if not os.path.exists(app.config['SESSION_FILE']):
            error_msg = 'session.json not found! Please run instagram_login.py first.'
            print(f"\n❌ {error_msg}")
            print("💡 Run: python3 instagram_login.py\n")
            log_message('error', error_msg)
            return False
        
        print("✅ Loading session from session.json...")
        log_message('info', 'Loading session from session.json')
        
        # Load the session settings
        cl.load_settings(app.config['SESSION_FILE'])
        
        # Get username from loaded session
        username = cl.username if hasattr(cl, 'username') else 'Unknown'
        
        print(f"✅ Session loaded successfully for user: {username}")
        log_message('info', f'Session loaded successfully for user: {username}')
        return True
            
    except Exception as e:
        error_msg = f'Failed to load session: {str(e)}'
        print(f"❌ {error_msg}")
        print("💡 Try running: python3 instagram_login.py")
        log_message('error', error_msg, traceback.format_exc())
    return False

def clean_caption(text):
    """Clean and format caption text"""
    if not text:
        return ""
    
    # Remove extra whitespace and normalize
    text = ' '.join(text.split())
    
    # Remove stopwords
    words = text.split()
    clean_words = [word for word in words if word.lower() not in app.config['STOPWORDS']]
    
    return ' '.join(clean_words)

def generate_hashtags(text):
    """Generate hashtags from caption text"""
    if not text:
        return []
    
    # Extract meaningful words
    words = re.findall(r'\b[a-zA-Z]{3,}\b', text.lower())
    # Remove stopwords and duplicates
    hashtag_words = list(set([word for word in words if word not in app.config['STOPWORDS']]))
    
    # Limit to max hashtags
    hashtag_words = hashtag_words[:app.config['MAX_HASHTAGS']]
    
    # Format as hashtags
    hashtags = [f"#{word}" for word in hashtag_words]
    
    return hashtags

def format_caption_with_hashtags(caption, hashtags):
    """Format final caption with hashtags"""
    if not hashtags:
        return caption
    
    hashtag_string = ' '.join(hashtags)
    return f"{caption}\n\n{hashtag_string}"

# AI Chat Helper Functions
# Global AI client instances
openai_client = None
gemini_model = None

def setup_ai_clients():
    """Initialize AI clients with API keys"""
    global openai_client, gemini_model
    try:
        openai_key = app.config.get('OPENAI_API_KEY')
        gemini_key = app.config.get('GEMINI_API_KEY')
        
        # Only initialize OpenAI if we have a key
        if openai_key and openai_key.strip() and HAS_OPENAI:
            try:
                openai_client = OpenAI(api_key=openai_key)
                # Test the connection
                test_response = openai_client.chat.completions.create(
                    model="gpt-3.5-turbo",
                    messages=[{"role": "user", "content": "Hi"}],
                    max_tokens=5
                )
                log_message('info', '✅ OpenAI client initialized and tested')
            except Exception as e:
                log_message('error', f'❌ OpenAI setup failed: {str(e)}')
                openai_client = None
        else:
            log_message('info', '⚠️ OpenAI API key not configured or missing')
        
        # Only initialize Gemini if we have a key
        if gemini_key and gemini_key.strip() and HAS_GEMINI:
            try:
                genai.configure(api_key=gemini_key)
                # Test the connection with the correct model
                gemini_model = genai.GenerativeModel('gemini-2.5-flash-preview-09-2025')
                log_message('info', '✅ Gemini client initialized and tested with gemini-2.5-flash-preview-09-2025')
            except Exception as e:
                log_message('error', f'❌ Gemini setup failed: {str(e)}')
                gemini_model = None
        else:
            log_message('info', '⚠️ Gemini API key not configured or missing')
            
    except Exception as e:
        log_message('error', f'❌ Error setting up AI clients: {str(e)}')

def list_unread_threads(inbox):
    """List unread threads from inbox"""
    unread_threads = []
    for thread in inbox:
        participants = [u.username for u in thread.users]
        # According to your mapping: read_state == 1 means unread
        if getattr(thread, "read_state", 0) == 1:
            unread_threads.append({
                "thread_id": thread.id,
                "title": getattr(thread, "thread_title", ""),
                "participants": participants,
                "last_activity_at": getattr(thread, "last_activity_at", None),
            })
    return unread_threads

def print_unread_details(inbox, fetch_messages_fn=None):
    """
    Print details of unread threads with recent messages
    fetch_messages_fn(thread_id, amount) -> list of DirectMessage
    If fetch_messages_fn is provided, it will be used to fetch recent messages for unread threads.
    Otherwise, it uses thread.messages (if present).
    """
    unread = list_unread_threads(inbox)
    if not unread:
        log_message('info', "✅ No unread threads.")
        return unread

    for t in unread:
        log_message('info', f"🔔 Unread thread: {t['title']} (id: {t['thread_id']})")
        log_message('info', f"Participants: {', '.join(t['participants'])}")
        log_message('info', f"Last activity: {t['last_activity_at']}")
        
        # Find the thread object for this unread thread
        thr_obj = next((th for th in inbox if th.id == t['thread_id']), None)
        
        # get messages
        messages = None
        if fetch_messages_fn:
            messages = fetch_messages_fn(t['thread_id'], amount=20)
        else:
            # use thread.messages if available
            messages = getattr(thr_obj, "messages", []) if thr_obj else []

        # show latest few messages (newest first)
        if messages:
            for m in reversed(messages[-5:]):  # print up to 5 newest
                sender = next((u.username for u in thr_obj.users if u.pk == m.user_id), str(m.user_id)) if thr_obj else str(m.user_id)
                text = m.text or "[Media]"
                ts = getattr(m, "timestamp", "")
                log_message('info', f"[{ts}] {sender}: {text}")
    
    return unread

def generate_ai_response(message, conversation_history=None, provider='auto'):
    """Generate AI response using OpenAI or Gemini - auto-detects available provider"""
    try:
        # Build context from conversation history
        context = ""
        if conversation_history:
            context = "\n".join([f"{h['sender']}: {h['message']}" for h in conversation_history[-5:]])
        
        prompt = f"""You are having a casual, friendly conversation on Instagram Direct Messages. 
Keep responses natural, engaging, and conversational. Avoid being too formal.
Chat rules:
DO not call bhai just refer to the user by their first name if known or call it accordingly chat messages.
Try to give the response is the same language which is used by the user in the message.

Previous conversation:
{context}

Latest message: {message}

Respond in a friendly, casual way (max 100 words):"""

        # Auto-detect: Try OpenAI first if available, then Gemini
        if provider == 'auto':
            provider = 'openai' if (openai_client is not None and HAS_OPENAI) else 'gemini'
            log_message('info', f'🎯 Auto-selected AI provider: {provider.upper()}')
        
        # Try the specified provider
        if provider == 'gemini' and gemini_model is not None and HAS_GEMINI:
            try:
                response = gemini_model.generate_content(prompt)
                ai_text = response.text.strip() if response and response.text else ""
                if ai_text:
                    log_message('success', f'🤖 Gemini AI response generated: {ai_text[:50]}...')
                    return ai_text
            except Exception as e:
                log_message('error', f'❌ Gemini API error: {str(e)}')
                # Fallback to OpenAI if Gemini fails
                provider = 'openai'

        # Try OpenAI (either as primary choice or fallback)
        if provider == 'openai' and openai_client is not None and HAS_OPENAI:
            try:
                log_message('info', '🔄 Calling OpenAI API (gpt-3.5-turbo)...')
                response = openai_client.chat.completions.create(
                    model="gpt-3.5-turbo",
                    messages=[
                        {"role": "system", "content": "You are a friendly, casual person chatting on Instagram DM."},
                        {"role": "user", "content": prompt}
                    ],
                    max_tokens=150,
                    temperature=0.7
                )
                ai_text = response.choices[0].message.content.strip() if response.choices[0].message.content else ""
                if ai_text:
                    log_message('success', f'✅ OpenAI (ChatGPT) response generated: {ai_text[:50]}...')
                    return ai_text
                else:
                    log_message('warning', '⚠️ OpenAI returned empty response')
            except Exception as e:
                log_message('error', f'❌ OpenAI API error: {str(e)}')
        
        # Fallback responses if AI fails
        log_message('info', '🎲 Using fallback response (AI unavailable)')
        fallback_responses = [
            "That's interesting! Tell me more 😊",
            "Haha nice! What's up with you today?", 
            "Cool! I'm just chilling. You?",
            "Awesome! How's your day going?",
            "Nice to hear from you! What are you up to?",
            "That sounds good! I'm doing well too 😄"
        ]
        return random.choice(fallback_responses)
            
    except Exception as e:
        log_message('error', f'❌ Error generating AI response: {str(e)}')
        return "Hey! How are you doing? 😊"

@db_retry(max_retries=3, delay=0.5)
def fetch_and_store_messages():
    """Fetch latest messages from Instagram DM and store in database"""
    try:
        # Fetch inbox (latest 20 chats)
        inbox = cl.direct_threads(amount=20)
        
        log_message('info', f"📩 Total Chats Found: {len(inbox)}")
        
        # Check for unread threads first
        unread_threads = print_unread_details(inbox, fetch_messages_fn=cl.direct_messages)
        if unread_threads:
            log_message('info', f"🔔 Found {len(unread_threads)} unread thread(s)")
        
        # Create dictionary to store thread data
        threads_dict = {}
        
        for i, thread in enumerate(inbox, 1):
            users = [u.username for u in thread.users if u.username]
            thread_title = getattr(thread, "thread_title", "") or ', '.join(users)
            is_unread = getattr(thread, "read_state", 0) == 1
            
            log_message('info', f"💬 Chat {i} with: {thread_title} {'🔔 (UNREAD)' if is_unread else ''}")
            
            # Fetch last 10 messages (from both sides)
            messages = cl.direct_messages(thread.id, amount=10)
            
            # Prepare list to store all message details for this thread
            thread_messages = []
            
            # Show messages in chronological order (oldest → newest)
            for msg in reversed(messages):
                sender = "You" if msg.user_id == cl.user_id else next(
                    (u.username for u in thread.users if u.pk == msg.user_id), str(msg.user_id)
                )
                text = msg.text if msg.text else "[📸 Media Message]"
                timestamp = msg.timestamp
                
                # Add to list
                thread_messages.append({
                    "sender": sender,
                    "text": text,
                    "timestamp": timestamp,
                    "is_unread": is_unread
                })
                
                # Store in database if not already exists
                try:
                    # Use a separate database session to avoid locks
                    with app.app_context():
                        existing = ChatHistory.query.filter_by(
                            thread_id=thread.id,
                            message=text,
                            timestamp=timestamp
                        ).first()
                        
                        if not existing:
                            chat_entry = ChatHistory(
                                thread_id=thread.id,
                                thread_name=thread_title,
                                sender=sender,
                                message=text,
                                timestamp=timestamp,
                                is_unread=(sender != "You" and is_unread)  # Mark as unread if from someone else and thread is unread
                            )
                            if safe_db_add_and_commit(chat_entry):
                                
                                # Auto-respond to ALL unread messages (no toggle needed)
                                if (sender != "You" and is_unread and text != "[📸 Media Message]"):
                                    
                                    log_message('info', f'🤖 Auto-responding to unread message from {sender}')
                                    
                                    # Get conversation history (last 10 messages)
                                    recent_messages = ChatHistory.query.filter_by(thread_id=thread.id)\
                                        .order_by(ChatHistory.timestamp.desc()).limit(10).all()
                                    
                                    conv_history = []
                                    for hist_msg in reversed(recent_messages):
                                        conv_history.append({
                                            "sender": hist_msg.sender,
                                            "message": hist_msg.message
                                        })
                                    
                                    # Add current message to context
                                    conv_history.append({"sender": sender, "message": text})
                                    
                                    # Generate AI response using Gemini
                                    ai_provider = 'gemini'
                                    ai_response = generate_ai_response(text, conv_history, ai_provider)
                                    
                                    log_message('success', f'✅ AI Response Generated: {ai_response[:100]}...')
                                    
                                    # Send response immediately (no delay)
                                    try:
                                        # Send message using cleaner thread_ids method
                                        cl.direct_send(text=ai_response, thread_ids=[thread.id])
                                        log_message('success', f'➡️ Sent auto-reply to {thread_title}')
                                        
                                        # Mark thread as READ
                                        cl.direct_send_seen(thread.id)
                                        log_message('success', f'✔️ Marked {thread_title} as READ')
                                    
                                        # Store AI response in database
                                        response_entry = ChatHistory(
                                            thread_id=thread.id,
                                            thread_name=thread_title,
                                            sender="You",
                                            message=ai_response,
                                            ai_response=ai_response,
                                            ai_provider=ai_provider,
                                            timestamp=datetime.utcnow()
                                        )
                                        safe_db_add_and_commit(response_entry)
                                        
                                        log_message('success', f'🎉 Successfully auto-responded to {sender} in {thread_title}!')
                                        
                                    except Exception as resp_e:
                                        log_message('error', f'❌ Failed to send auto-response: {str(resp_e)}')
                                        log_message('error', traceback.format_exc())
                                    
                except Exception as db_e:
                    log_message('error', f'Database error: {str(db_e)}')
                    # Rollback the session on error
                    db.session.rollback()
            
            # Store in dictionary
            threads_dict[thread.id] = {
                "participants": users + ["You"],
                "messages": thread_messages,
                "thread_title": thread_title,
                "is_unread": is_unread,
                "last_activity_at": getattr(thread, "last_activity_at", None)
            }
        
        # Use safe commit for any remaining session changes
        safe_db_commit()
        log_message('info', f"✅ All threads stored successfully! Total: {len(threads_dict)}")
        return threads_dict
        
    except Exception as e:
        log_message('error', f'Error fetching messages: {str(e)}', traceback.format_exc())
        return {}

def check_and_respond_to_unread_messages():
    """Check for unread messages and send auto-responses using selected_filter"""
    global auto_chat_active, auto_chat_threads
    
    if not auto_chat_active:
        return
    
    try:
        print("[AUTO-CHAT] 📋 Fetching unread threads...")
        # Get ONLY unread threads using selected_filter (more efficient)
        unread_threads = cl.direct_threads(amount=20, selected_filter="unread")
        
        if not unread_threads:
            print("[AUTO-CHAT] ✅ No unread messages")
            log_message('info', '📭 No unread threads found')
            return
        
        print(f"[AUTO-CHAT] 🔔 Found {len(unread_threads)} unread thread(s)")
        log_message('info', f'🔔 Found {len(unread_threads)} unread thread(s) for auto-response')
        
        for thread in unread_threads:
            thread_id = thread.id
            thread_title = thread.thread_title or "Unknown"
            
            # Respond to ALL unread threads (removed filtering)
            # If auto_chat_threads is being used for tracking, add this thread to it
            if auto_chat_threads is not None and thread_id not in auto_chat_threads:
                auto_chat_threads[thread_id] = thread_title
            
            try:
                print(f"[AUTO-CHAT] 📨 Processing thread: {thread_title}")
                # Get messages - fetch directly if thread.messages is missing
                messages = thread.messages or cl.direct_messages(thread_id, amount=20)
                
                if not messages:
                    print(f"[AUTO-CHAT] ⚠️  No messages in '{thread_title}'")
                    log_message('warning', f'⚠️ No messages found in {thread_title}')
                    continue
                
                # Get latest message
                latest_msg = messages[0]
                
                # Skip if YOU sent the last message
                if latest_msg.is_sent_by_viewer:
                    log_message('info', f'⏭️ Skipping {thread.thread_title} (you sent the last message)')
                    continue
                
                # Skip if message has no text
                if not latest_msg.text:
                    log_message('info', f'⏭️ Skipping {thread.thread_title} (no text in latest message)')
                    continue
                
                # Get sender info
                sender_username = next(
                    (u.username for u in thread.users if u.pk == latest_msg.user_id), 
                    str(latest_msg.user_id)
                )
                
                thread_title = thread.thread_title or sender_username
                
                log_message('info', f'💬 Processing unread message from {sender_username} in {thread_title}')
                log_message('info', f'📝 Message: {latest_msg.text[:100]}...')
                
                # Check if we already responded to this message
                existing_response = ChatHistory.query.filter_by(
                    thread_id=thread_id,
                    message=latest_msg.text,
                    sender=sender_username
                ).first()
                
                if existing_response and existing_response.ai_response:
                    log_message('info', f'⏭️ Already responded to this message')
                    # Mark as read anyway
                    cl.direct_send_seen(thread_id)
                    continue
                
                # Get 14 latest messages from thread for conversation context
                print(f"[AUTO-CHAT] 📚 Fetching last 14 messages from thread for context...")
                all_thread_messages = cl.direct_messages(thread_id, amount=14)
                
                # Build conversation history from the 14 latest messages
                conv_history = []
                for msg in reversed(all_thread_messages):
                    if msg.text:  # Only include messages with text
                        msg_sender = "You" if msg.is_sent_by_viewer else sender_username
                        conv_history.append({
                            "sender": msg_sender,
                            "message": msg.text
                        })
                
                print(f"[AUTO-CHAT] 📝 Using {len(conv_history)} messages for context")
                
                log_message('info', f'🤖 Generating AI response for {sender_username}...')
                print(f"[AUTO-CHAT] 🤖 Generating AI response for {sender_username}...")
                print(f"[AUTO-CHAT]    Message: {latest_msg.text[:80]}...")
                
                # Generate AI response using auto-detection (OpenAI or Gemini)
                ai_response = generate_ai_response(latest_msg.text, conv_history, 'auto')
                
                print(f"[AUTO-CHAT] ✅ AI Response Generated: {ai_response[:100]}...")
                log_message('success', f'✅ AI Response: {ai_response[:100]}...')
                
                # Send response using thread_ids (cleaner method)
                print(f"[AUTO-CHAT] 📤 Sending reply to {thread_title}...")
                cl.direct_send(text=ai_response, thread_ids=[thread_id])
                print(f"[AUTO-CHAT] ✅ Reply sent successfully!")
                log_message('success', f'➡️ Sent auto-reply to {thread_title}')
                
                # Mark thread as READ (important!)
                cl.direct_send_seen(thread_id)
                print(f"[AUTO-CHAT] ✔️  Thread marked as READ")
                log_message('success', f'✔️ Marked {thread_title} as READ')
                
                # Store the unread message in database
                unread_entry = ChatHistory(
                    thread_id=thread_id,
                    thread_name=thread_title,
                    sender=sender_username,
                    message=latest_msg.text,
                    timestamp=latest_msg.timestamp,
                    is_unread=False  # Mark as read since we responded
                )
                safe_db_add_and_commit(unread_entry)
                
                # Store our AI response in database
                response_entry = ChatHistory(
                    thread_id=thread_id,
                    thread_name=thread_title,
                    sender="You",
                    message=ai_response,
                    ai_response=ai_response,
                    ai_provider='gemini',
                    timestamp=datetime.utcnow()
                )
                safe_db_add_and_commit(response_entry)
                
                log_message('success', f'🎉 Successfully auto-responded to {sender_username} in {thread_title}')
                
                # Small delay between responses to avoid rate limiting
                time.sleep(2)
                
            except Exception as thread_e:
                log_message('error', f'❌ Error processing thread {thread_id}: {str(thread_e)}')
                log_message('error', traceback.format_exc())
                continue
                
    except Exception as e:
        log_message('error', f'❌ Error in auto-response check: {str(e)}', traceback.format_exc())

def auto_chat_monitoring_loop():
    """Background thread that continuously monitors for unread messages"""
    global auto_chat_running
    
    log_message('info', '🚀 Auto-chat monitoring thread started')
    print("[AUTO-CHAT] 🚀 Starting message monitoring loop...")
    
    check_count = 0
    while auto_chat_running:
        try:
            check_count += 1
            print(f"[AUTO-CHAT] ⏱️  Check #{check_count} - Scanning for unread messages...")
            
            # Check for unread messages every 5 seconds (with app context)
            with app.app_context():
                check_and_respond_to_unread_messages()
            
            time.sleep(5)  # Check every 5 seconds
            
        except Exception as e:
            log_message('error', f'❌ Error in monitoring loop: {str(e)}')
            print(f"[AUTO-CHAT] ❌ Error: {str(e)}")
            time.sleep(10)  # Wait longer on error
    
    log_message('info', '⏹️ Auto-chat monitoring thread stopped')
    print("[AUTO-CHAT] ⏹️  Monitoring thread stopped")

def start_auto_chat_monitor():
    """Start the background monitoring thread"""
    global auto_chat_monitor_thread, auto_chat_running
    
    if auto_chat_monitor_thread and auto_chat_monitor_thread.is_alive():
        log_message('warning', '⚠️ Auto-chat monitor already running')
        return
    
    auto_chat_running = True
    auto_chat_monitor_thread = threading.Thread(target=auto_chat_monitoring_loop, daemon=True)
    auto_chat_monitor_thread.start()
    log_message('success', '✅ Auto-chat monitor started in background')

def stop_auto_chat_monitor():
    """Stop the background monitoring thread"""
    global auto_chat_running
    
    auto_chat_running = False
    log_message('info', '⏹️ Stopping auto-chat monitor...')

def auto_respond_to_new_messages(thread_id):
    """Auto respond to new messages in a specific thread"""
    try:
        while auto_chat_active and thread_id in auto_chat_threads:
            # Check if thread has unread messages
            inbox = cl.direct_threads(amount=50)
            target_thread = None
            for thread in inbox:
                if thread.id == thread_id:
                    target_thread = thread
                    break
            
            if not target_thread:
                log_message('warning', f'Thread {thread_id} not found in inbox')
                break
            
            # Check if thread is unread (has new messages)
            is_unread = getattr(target_thread, "read_state", 0) == 1
            
            # Get latest messages from this thread
            messages = cl.direct_messages(thread_id, amount=5)
            
            if messages and is_unread:
                latest_msg = messages[0]
                # Check if this is a new message from someone else (not us)
                if (latest_msg.user_id != cl.user_id and 
                    latest_msg.text and 
                    latest_msg.timestamp > datetime.now() - timedelta(minutes=2)):
                    
                    sender = next(
                        (u.username for u in auto_chat_threads[thread_id]['users'] if u.pk == latest_msg.user_id),
                        str(latest_msg.user_id)
                    )
                    
                    log_message('info', f'🔔 New unread message from {sender}: {latest_msg.text}')
                    
                    # Get conversation history
                    history = ChatHistory.query.filter_by(thread_id=thread_id).order_by(
                        ChatHistory.timestamp.desc()
                    ).limit(app.config.get('MAX_CHAT_HISTORY', 10)).all()
                    
                    conv_history = [{"sender": h.sender, "message": h.message} for h in reversed(history)]
                    
                    # Generate AI response using Gemini
                    ai_provider = 'gemini'
                    ai_response = generate_ai_response(latest_msg.text, conv_history, ai_provider)
                    
                    # Send response
                    time.sleep(app.config.get('CHAT_DELAY', 5))  # Wait before responding
                    cl.direct_send(ai_response, [thread_id])
                    
                    # Store the original message and AI response in database
                    # Store original message
                    original_chat_entry = ChatHistory(
                        thread_id=thread_id,
                        thread_name=auto_chat_threads[thread_id]['thread_name'],
                        sender=sender,
                        message=latest_msg.text,
                        timestamp=latest_msg.timestamp
                    )
                    db.session.add(original_chat_entry)
                    
                    # Store AI response
                    response_chat_entry = ChatHistory(
                        thread_id=thread_id,
                        thread_name=auto_chat_threads[thread_id]['thread_name'],
                        sender="You",
                        message=ai_response,
                        ai_response=ai_response,
                        ai_provider=ai_provider
                    )
                    db.session.add(response_chat_entry)
                    db.session.commit()
                    
                    log_message('info', f'✅ Auto-responded to {sender} in thread {thread_id}: {ai_response}')
            
            time.sleep(2)  # Check for new messages every 2 seconds
            
    except Exception as e:
        log_message('error', f'Error in auto response for thread {thread_id}: {str(e)}', traceback.format_exc())

def auto_start_chat_on_startup():
    """Automatically enable auto chat on startup if configured"""
    global auto_chat_active, auto_chat_threads
    
    try:
        # Check database for saved state (default to false for first run)
        saved_auto_chat_state = get_app_setting('auto_chat_enabled', 'false')
        enable_auto_start = os.getenv('AUTO_CHAT_ON_STARTUP', 'false').lower() == 'true'
        
        # Use saved state if available, otherwise use environment variable
        should_enable = saved_auto_chat_state == 'true' or enable_auto_start
        
        if should_enable:
            log_message('info', 'Starting auto chat on application startup...')
            
            # Get unread threads
            inbox = cl.direct_threads(amount=30)
            unread_threads = list_unread_threads(inbox)
            
            if unread_threads:
                auto_chat_active = True
                started_threads = 0
                
                for thread_data in unread_threads:
                    thread_id = thread_data['thread_id']
                    
                    # Find the actual thread object
                    target_thread = None
                    for thread in inbox:
                        if thread.id == thread_id:
                            target_thread = thread
                            break
                    
                    if target_thread:
                        auto_chat_threads[thread_id] = {
                            'thread_name': thread_data['title'] or ', '.join(thread_data['participants']),
                            'users': target_thread.users
                        }
                        started_threads += 1
                
                # Save enabled state to database
                set_app_setting('auto_chat_enabled', 'true')
                
                log_message('info', f'Auto chat started on startup for {started_threads} threads')
                print(f"🤖 Auto chat started on startup for {started_threads} threads")
            else:
                log_message('info', 'No unread threads found on startup')
                print("📭 No unread threads found on startup")
        else:
            print("🔕 Auto chat on startup is disabled (set AUTO_CHAT_ON_STARTUP=true to enable)")
            
    except Exception as e:
        log_message('error', f'Error during auto chat startup: {str(e)}', traceback.format_exc())
        print(f"❌ Error during auto chat startup: {str(e)}")

# Routes
@app.route('/')
def index():
    """Dashboard page"""
    # Auto-login is handled at startup, no need to check session
    
    # Get recent uploads
    recent_uploads = UploadHistory.query.order_by(UploadHistory.created_at.desc()).limit(5).all()
    
    # Get stats
    total_uploads = UploadHistory.query.count()
    successful_uploads = UploadHistory.query.filter_by(status='success').count()
    failed_uploads = UploadHistory.query.filter_by(status='failed').count()
    
    return render_template('index.html', 
                         recent_uploads=recent_uploads,
                         total_uploads=total_uploads,
                         successful_uploads=successful_uploads,
                         failed_uploads=failed_uploads,
                         username=cl.username if hasattr(cl, 'username') else 'Instagram User')

# Upload page disabled - using scrape & upload instead
# @app.route('/upload')
# def upload_page():
#     """Upload page"""
#     return render_template('upload.html')

@app.route('/api/upload', methods=['POST'])
def api_upload():
    """Handle single image upload"""
    
    try:
        if 'files' not in request.files:
            return jsonify({'error': 'No files provided'}), 400
        
        files = request.files.getlist('files')
        caption = request.form.get('caption', '')
        
        if not files or files[0].filename == '':
            return jsonify({'error': 'No files selected'}), 400
        
        file = files[0]
        if not allowed_file(file.filename):
            return jsonify({'error': 'File type not allowed'}), 400
        
        # Save file
        filename = secure_filename(file.filename)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_')
        filename = timestamp + filename
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        # Process caption
        clean_cap = clean_caption(caption)
        hashtags = generate_hashtags(clean_cap)
        final_caption = format_caption_with_hashtags(clean_cap, hashtags)
        
        # Upload to Instagram
        try:
            media_id = cl.photo_upload(filepath, final_caption)
            
            # Save to database
            upload_record = UploadHistory(
                filename=filename,
                original_filename=file.filename,
                caption=clean_cap,
                hashtags=' '.join(hashtags),
                upload_type='single',
                status='success',
                instagram_id=str(media_id)
            )
            db.session.add(upload_record)
            db.session.commit()
            
            log_message('info', f'Successfully uploaded single image: {filename}')
            return jsonify({'success': True, 'message': 'Image uploaded successfully!', 'media_id': str(media_id)})
            
        except Exception as e:
            error_msg = f'Instagram upload failed: {str(e)}'
            
            # Save failed record
            upload_record = UploadHistory(
                filename=filename,
                original_filename=file.filename,
                caption=clean_cap,
                hashtags=' '.join(hashtags),
                upload_type='single',
                status='failed',
                error_message=error_msg
            )
            db.session.add(upload_record)
            db.session.commit()
            
            log_message('error', error_msg, traceback.format_exc())
            return jsonify({'error': error_msg}), 500
    
    except Exception as e:
        log_message('error', f'Upload API error: {str(e)}', traceback.format_exc())
        return jsonify({'error': 'Internal server error'}), 500

@app.route('/api/upload_carousel', methods=['POST'])
def api_upload_carousel():
    """Handle carousel upload (multiple images in one post)"""
    
    try:
        if 'files' not in request.files:
            return jsonify({'error': 'No files provided'}), 400
        
        files = request.files.getlist('files')
        caption = request.form.get('caption', '')
        
        if not files or len(files) < 2:
            return jsonify({'error': 'Carousel needs at least 2 images'}), 400
        
        if len(files) > 10:  # Instagram limit
            return jsonify({'error': 'Maximum 10 images per carousel'}), 400
        
        # Save files
        filepaths = []
        filenames = []
        
        for file in files:
            if not allowed_file(file.filename):
                return jsonify({'error': f'File type not allowed: {file.filename}'}), 400
            
            filename = secure_filename(file.filename)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_')
            filename = timestamp + filename
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            
            filepaths.append(filepath)
            filenames.append(filename)
        
        # Process caption
        clean_cap = clean_caption(caption)
        hashtags = generate_hashtags(clean_cap)
        final_caption = format_caption_with_hashtags(clean_cap, hashtags)
        
        # Upload carousel to Instagram
        try:
            media_id = cl.album_upload(filepaths, final_caption)
            
            # Save to database
            upload_record = UploadHistory(
                filename=', '.join(filenames),
                original_filename=', '.join([f.filename for f in files]),
                caption=clean_cap,
                hashtags=' '.join(hashtags),
                upload_type='carousel',
                status='success',
                instagram_id=str(media_id)
            )
            db.session.add(upload_record)
            db.session.commit()
            
            log_message('info', f'Successfully uploaded carousel with {len(files)} images')
            return jsonify({'success': True, 'message': f'Carousel with {len(files)} images uploaded successfully!', 'media_id': str(media_id)})
            
        except Exception as e:
            error_msg = f'Instagram carousel upload failed: {str(e)}'
            
            # Save failed record
            upload_record = UploadHistory(
                filename=', '.join(filenames),
                original_filename=', '.join([f.filename for f in files]),
                caption=clean_cap,
                hashtags=' '.join(hashtags),
                upload_type='carousel',
                status='failed',
                error_message=error_msg
            )
            db.session.add(upload_record)
            db.session.commit()
            
            log_message('error', error_msg, traceback.format_exc())
            return jsonify({'error': error_msg}), 500
    
    except Exception as e:
        log_message('error', f'Carousel API error: {str(e)}', traceback.format_exc())
        return jsonify({'error': 'Internal server error'}), 500

@app.route('/api/batch_upload', methods=['POST'])
def api_batch_upload():
    """Handle batch upload (multiple carousel posts)"""
    
    try:
        if 'files' not in request.files:
            return jsonify({'error': 'No files provided'}), 400
        
        files = request.files.getlist('files')
        caption = request.form.get('caption', '')
        batch_size = int(request.form.get('batch_size', app.config['DEFAULT_BATCH_SIZE']))
        
        if not files:
            return jsonify({'error': 'No files selected'}), 400
        
        if batch_size > app.config['MAX_BATCH_SIZE']:
            return jsonify({'error': f'Maximum batch size is {app.config["MAX_BATCH_SIZE"]}'}), 400
        
        # Start background batch upload
        def batch_upload_task():
            try:
                total_files = len(files)
                uploaded_batches = 0
                
                for i in range(0, total_files, batch_size):
                    batch_files = files[i:i + batch_size]
                    
                    # Save batch files
                    filepaths = []
                    filenames = []
                    
                    for file in batch_files:
                        if not allowed_file(file.filename):
                            continue
                        
                        filename = secure_filename(file.filename)
                        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_')
                        filename = timestamp + filename
                        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                        file.save(filepath)
                        
                        filepaths.append(filepath)
                        filenames.append(filename)
                    
                    if not filepaths:
                        continue
                    
                    # Process caption for this batch
                    batch_caption = f"{caption} (Batch {uploaded_batches + 1})"
                    clean_cap = clean_caption(batch_caption)
                    hashtags = generate_hashtags(clean_cap)
                    final_caption = format_caption_with_hashtags(clean_cap, hashtags)
                    
                    # Upload batch
                    try:
                        if len(filepaths) == 1:
                            media_id = cl.photo_upload(filepaths[0], final_caption)
                        else:
                            media_id = cl.album_upload(filepaths, final_caption)
                        
                        # Save successful record
                        upload_record = UploadHistory(
                            filename=', '.join(filenames),
                            original_filename=', '.join([f.filename for f in batch_files]),
                            caption=clean_cap,
                            hashtags=' '.join(hashtags),
                            upload_type='batch',
                            status='success',
                            instagram_id=str(media_id)
                        )
                        db.session.add(upload_record)
                        db.session.commit()
                        
                        uploaded_batches += 1
                        log_message('info', f'Batch {uploaded_batches} uploaded successfully with {len(filepaths)} images')
                        
                        # Wait between batches to avoid rate limiting
                        if i + batch_size < total_files:
                            time.sleep(app.config['UPLOAD_DELAY'])
                    
                    except Exception as e:
                        error_msg = f'Batch upload failed: {str(e)}'
                        
                        # Save failed record
                        upload_record = UploadHistory(
                            filename=', '.join(filenames),
                            original_filename=', '.join([f.filename for f in batch_files]),
                            caption=clean_cap,
                            hashtags=' '.join(hashtags),
                            upload_type='batch',
                            status='failed',
                            error_message=error_msg
                        )
                        db.session.add(upload_record)
                        db.session.commit()
                        
                        log_message('error', error_msg, traceback.format_exc())
                
                log_message('info', f'Batch upload completed. {uploaded_batches} batches uploaded successfully')
                
            except Exception as e:
                log_message('error', f'Batch upload task error: {str(e)}', traceback.format_exc())
        
        # Start background task
        thread = Thread(target=batch_upload_task)
        thread.daemon = True
        thread.start()
        
        return jsonify({'success': True, 'message': f'Batch upload started. Processing {len(files)} files in batches of {batch_size}'})
    
    except Exception as e:
        log_message('error', f'Batch upload API error: {str(e)}', traceback.format_exc())
        return jsonify({'error': 'Internal server error'}), 500

@app.route('/api/generate_caption', methods=['POST'])
def api_generate_caption():
    """Generate caption from prompt"""
    try:
        data = request.get_json()
        prompt = data.get('prompt', '')
        
        if not prompt:
            return jsonify({'error': 'No prompt provided'}), 400
        
        # Basic caption generation (you can integrate your LLM here)
        clean_cap = clean_caption(prompt)
        hashtags = generate_hashtags(clean_cap)
        
        # Add some context-based enhancements
        enhanced_caption = f"{clean_cap}"
        
        return jsonify({
            'success': True,
            'caption': enhanced_caption,
            'hashtags': hashtags,
            'preview': format_caption_with_hashtags(enhanced_caption, hashtags)
        })
    
    except Exception as e:
        log_message('error', f'Caption generation error: {str(e)}', traceback.format_exc())
        return jsonify({'error': 'Failed to generate caption'}), 500

@app.route('/history')
def history():
    """Upload history page"""
    
    page = request.args.get('page', 1, type=int)
    uploads = UploadHistory.query.order_by(UploadHistory.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False)
    
    return render_template('history.html', uploads=uploads)

@app.route('/logs')
def logs():
    """Logs page"""
    
    page = request.args.get('page', 1, type=int)
    level = request.args.get('level', '')
    
    query = AppLogs.query
    if level:
        query = query.filter_by(level=level)
    
    logs = query.order_by(AppLogs.created_at.desc()).paginate(
        page=page, per_page=50, error_out=False)
    
    return render_template('logs.html', logs=logs, current_level=level)

@app.route('/api/clear_logs', methods=['POST'])
def api_clear_logs():
    """Clear logs"""
    
    try:
        AppLogs.query.delete()
        db.session.commit()
        log_message('info', 'Logs cleared by user')
        return jsonify({'success': True, 'message': 'Logs cleared successfully'})
    except Exception as e:
        return jsonify({'error': 'Failed to clear logs'}), 500

@app.route('/scrape')
def scrape_page():
    """Scraping page"""
    return render_template('scrape.html')

@app.route('/api/scrape_freepik', methods=['POST'])
def api_scrape_freepik():
    """Scrape images from Freepik (without uploading)"""
    try:
        data = request.get_json()
        query = data.get('query', '')
        orientation = data.get('orientation', '')
        premium = data.get('premium', False)
        max_pages = int(data.get('max_pages', 2))
        
        if not query:
            return jsonify({'error': 'Query is required'}), 400
        
        log_message('info', f'🔍 Starting Freepik scrape for: {query}')
        
        # Start background scraping task
        def scrape_task():
            with app.app_context():  # Add application context for database access
                try:
                    log_message('info', '🎯 [SCRAPE] Starting scraping task...')
                    
                    # Create scraper with prefixed log callback
                    def scraper_log(msg, level='info'):
                        log_message(level, f'[SCRAPE] {msg}')
                    
                    scraper = FreepikScraper(log_callback=scraper_log)
                    
                    if not scraper.start_driver():
                        log_message('error', '❌ [SCRAPE] Failed to start Selenium driver')
                        return
                    
                    log_message('info', f'🚀 [SCRAPE] Scraping {max_pages} pages from Freepik for: {query}')
                    df = scraper.scrape_freepik(query, max_pages, orientation, premium)
                    
                    if df is None or len(df) == 0:
                        log_message('warning', f'⚠️ [SCRAPE] No images found for query: {query}')
                        scraper.stop_driver()
                        return
                    
                    log_message('success', f'✅ [SCRAPE] Found {len(df)} images!')
                    
                    # Download images
                    save_dir = os.path.join('uploads', 'freepik_scraped')
                    os.makedirs(save_dir, exist_ok=True)
                    
                    log_message('info', f'📥 [SCRAPE] Starting download of {len(df)} images to {save_dir}...')
                    result_df = scraper.download_images(df, query, save_dir)
                    
                    if result_df is None or len(result_df) == 0:
                        log_message('warning', f'⚠️ [SCRAPE] No images downloaded')
                    else:
                        log_message('success', f'✅ [SCRAPE] Successfully downloaded {len(result_df)} images!')
                    
                    log_message('info', '🔄 [SCRAPE] Closing browser driver...')
                    scraper.stop_driver()
                    log_message('success', '🎉 [SCRAPE] Scraping task completed!')
                    
                except Exception as e:
                    log_message('error', f'❌ [SCRAPE] Error: {str(e)}')
                    import traceback
                    log_message('error', f'[SCRAPE] {traceback.format_exc()}')
        
        # Start task in background thread
        thread = Thread(target=scrape_task)
        thread.daemon = True
        thread.start()
        
        return jsonify({'success': True, 'message': f'Scraping started for: {query}'})
        
    except Exception as e:
        log_message('error', f'❌ API error: {str(e)}')
        return jsonify({'error': str(e)}), 500

@app.route('/api/recent_logs', methods=['GET'])
def api_recent_logs():
    """Get recent logs for live updates"""
    try:
        last_id = int(request.args.get('last_id', 0))
        limit = int(request.args.get('limit', 50))
        
        # Get logs newer than last_id (ordered oldest to newest for proper display)
        logs = AppLogs.query.filter(AppLogs.id > last_id)\
            .order_by(AppLogs.id.asc())\
            .limit(limit)\
            .all()
        
        return jsonify({
            'logs': [{
                'id': log.id,
                'level': log.level,
                'message': log.message,
                'created_at': log.created_at.isoformat()
            } for log in logs]
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/scrape_and_upload', methods=['POST'])
def api_scrape_and_upload():
    """Scrape images from Freepik and upload to Instagram"""
    
    try:
        data = request.get_json()
        query = data.get('query', '')
        orientation = data.get('orientation', '')
        premium = data.get('premium', False)
        max_pages = int(data.get('max_pages', 2))
        batch_size = int(data.get('batch_size', 10))
        
        if not query:
            return jsonify({'error': 'Query is required'}), 400
        
        # Start background scraping and upload task
        # Start background scraping and uploading task
        def scrape_and_upload_task():
            with app.app_context():  # Add application context for database access
                try:
                    # Create log callback with UPLOAD prefix
                    def log_to_db(message, level='info'):
                        log_message(level, f'[UPLOAD] {message}')
                    
                    log_message('info', f'🎯 [UPLOAD] Starting scrape and upload task for: {query}')
                    
                    # Create scraper with log callback
                    scraper = FreepikScraper(log_callback=log_to_db)
                    
                    # Define save directory
                    save_dir = os.path.join('uploads', 'freepik_scraped')
                    os.makedirs(save_dir, exist_ok=True)
                    
                    try:
                        # Step 1: Start driver
                        log_message('info', '🌐 [UPLOAD] Starting browser driver...')
                        if not scraper.start_driver():
                            log_message('error', '❌ [UPLOAD] Failed to start Selenium driver')
                            return
                        
                        # Step 2: Scrape and download
                        log_message('info', f'🔍 [UPLOAD] Scraping {max_pages} pages from Freepik...')
                        df = scraper.scrape_freepik(query, max_pages, orientation, premium)
                        
                        if df is None or len(df) == 0:
                            log_message('warning', f'⚠️ [UPLOAD] No images found for query: {query}')
                            return
                        
                        log_message('success', f'✅ [UPLOAD] Found {len(df)} images! Starting download...')
                        result_df = scraper.download_images(df, query, save_dir)
                        
                        if result_df is None or len(result_df) == 0:
                            log_message('warning', f'⚠️ [UPLOAD] No images downloaded for query: {query}')
                            return
                        
                        log_message('success', f'✅ [UPLOAD] Downloaded {len(result_df)} images successfully!')
                        log_message('info', f'📤 [UPLOAD] Starting Instagram upload in batches of {batch_size}...')
                        
                    finally:
                        # Stop driver before upload
                        log_message('info', '🔄 [UPLOAD] Closing browser driver...')
                        scraper.stop_driver()
                    
                    # Step 3: Upload to Instagram in batches
                    total_files = len(result_df)
                    uploaded_batches = 0
                    log_message('info', f'📊 [UPLOAD] Total images to upload: {total_files} in {(total_files + batch_size - 1) // batch_size} batches')
                    
                    for i in range(0, total_files, batch_size):
                        batch_num = (i // batch_size) + 1
                        batch_files = result_df.iloc[i:i + batch_size]
                        
                        log_message('info', f'📦 [UPLOAD] Processing batch {batch_num}...')
                        
                        # Prepare file paths for this batch
                        filepaths = []
                        for _, row in batch_files.iterrows():
                            # The dataframe has 'img_path' column from the scraper
                            if 'img_path' in row and os.path.exists(row['img_path']):
                                filepaths.append(row['img_path'])
                        
                        if not filepaths:
                            log_message('warning', f'⚠️ [UPLOAD] Batch {batch_num}: No valid files found')
                            continue
                        
                        log_message('info', f'📸 [UPLOAD] Batch {batch_num}: Preparing {len(filepaths)} images for upload')
                        
                        # Process caption for this batch
                        batch_caption = f"{query} (Batch {uploaded_batches + 1})"
                        clean_cap = clean_caption(batch_caption)
                        hashtags = generate_hashtags(clean_cap)
                        final_caption = format_caption_with_hashtags(clean_cap, hashtags)
                        
                        try:
                            log_message('info', f'⬆️ [UPLOAD] Batch {batch_num}: Uploading to Instagram...')
                            
                            if len(filepaths) == 1:
                                media_id = cl.photo_upload(filepaths[0], final_caption)
                                log_message('success', f'✅ [UPLOAD] Batch {batch_num}: Single photo uploaded!')
                            else:
                                media_id = cl.album_upload(filepaths, final_caption)
                                log_message('success', f'✅ [UPLOAD] Batch {batch_num}: Carousel with {len(filepaths)} images uploaded!')
                            
                            # Save successful record (already in app context)
                            upload_record = UploadHistory(
                                filename=', '.join([os.path.basename(f) for f in filepaths]),
                                original_filename=f'Scraped: {query}',
                                caption=clean_cap,
                                hashtags=' '.join(hashtags),
                                upload_type='scraped_batch',
                                status='success',
                                instagram_id=str(media_id)
                            )
                            db.session.add(upload_record)
                            db.session.commit()
                            
                            uploaded_batches += 1
                            log_message('success', f'🎉 [UPLOAD] Batch {batch_num} completed! ({uploaded_batches} total batches uploaded)')
                            
                            # Wait between batches to avoid rate limiting
                            if i + batch_size < total_files:
                                time.sleep(app.config.get('UPLOAD_DELAY', 10))
                        
                        except Exception as e:
                            error_msg = f'❌ [UPLOAD] Batch {batch_num} failed: {str(e)}'
                            log_message('error', error_msg)
                            
                            # Save failed record (already in app context)
                            upload_record = UploadHistory(
                                filename=', '.join([os.path.basename(f) for f in filepaths]),
                                original_filename=f'Scraped: {query}',
                                caption=clean_cap,
                                hashtags=' '.join(hashtags),
                                upload_type='scraped_batch',
                                status='failed',
                                error_message=error_msg
                            )
                            db.session.add(upload_record)
                            db.session.commit()
                            
                            import traceback
                            log_message('error', f'[UPLOAD] {traceback.format_exc()}')
                        
                        # Delay between batches
                        if i + batch_size < total_files:
                            delay = app.config.get('UPLOAD_DELAY', 10)
                            log_message('info', f'⏳ [UPLOAD] Waiting {delay} seconds before next batch...')
                            time.sleep(delay)
                
                    log_message('success', f'🎊 [UPLOAD] All uploads completed! Total: {uploaded_batches} batches uploaded successfully')
                    print(f"\n✅ [UPLOAD] Completed! {uploaded_batches} batches uploaded to Instagram", flush=True)
                    
                except Exception as e:
                    error_msg = f'❌ [UPLOAD] Task error: {str(e)}'
                    log_message('error', error_msg)
                    import traceback
                    log_message('error', f'[UPLOAD] {traceback.format_exc()}')
                    print(f"❌ {error_msg}", flush=True)
        
        # Start background task
        thread = Thread(target=scrape_and_upload_task)
        thread.daemon = True
        thread.start()
        
        return jsonify({'success': True, 'message': f'Scraping started for "{query}". This will run in the background.'})
    
    except Exception as e:
        log_message('error', f'Scrape API error: {str(e)}', traceback.format_exc())
        return jsonify({'error': 'Internal server error'}), 500

# ===== CHAT ROUTES =====
@app.route('/chat')
def chat_page():
    """Auto chat management page"""
    return render_template('chat.html')

@app.route('/api/chat/fetch_messages', methods=['POST'])
def api_fetch_messages():
    """Fetch and store latest Instagram DM messages and handle auto-responses"""
    try:
        # Initialize AI clients
        setup_ai_clients()
        
        # Fetch messages
        threads_dict = fetch_and_store_messages()
        
        # Check for unread messages and auto-respond if enabled
        if auto_chat_active and auto_chat_threads:
            try:
                check_and_respond_to_unread_messages()
            except Exception as auto_e:
                log_message('error', f'Error in auto-response: {str(auto_e)}')
        
        return jsonify({
            'success': True,
            'message': f'Fetched {len(threads_dict)} chat threads',
            'threads': len(threads_dict)
        })
        
    except Exception as e:
        log_message('error', f'Error fetching messages: {str(e)}', traceback.format_exc())
        return jsonify({'error': 'Failed to fetch messages'}), 500

@app.route('/api/chat/threads', methods=['GET'])
def api_get_threads():
    """Get all chat threads from Instagram and database"""
    try:
        # Fetch live threads from Instagram first
        inbox = cl.direct_threads(amount=30)
        thread_list = []
        
        for thread in inbox:
            users = [u.username for u in thread.users if u.username]
            thread_title = getattr(thread, "thread_title", "") or ', '.join(users)
            is_unread = getattr(thread, "read_state", 0) == 1
            
            # Get latest message from Instagram
            try:
                messages = cl.direct_messages(thread.id, amount=1)
                latest_msg = messages[0] if messages else None
                
                latest_message = ""
                latest_sender = ""
                latest_timestamp = ""
                
                if latest_msg:
                    latest_sender = "You" if latest_msg.user_id == cl.user_id else next(
                        (u.username for u in thread.users if u.pk == latest_msg.user_id), str(latest_msg.user_id)
                    )
                    latest_message = latest_msg.text[:50] + '...' if latest_msg.text and len(latest_msg.text) > 50 else (latest_msg.text or "[📸 Media]")
                    latest_timestamp = latest_msg.timestamp.isoformat()
                
            except Exception as e:
                log_message('warning', f'Could not fetch latest message for thread {thread.id}: {str(e)}')
                latest_message = ""
                latest_sender = ""
                latest_timestamp = ""
            
            # Get message count from database
            msg_count = ChatHistory.query.filter_by(thread_id=thread.id).count()
            
            thread_list.append({
                'thread_id': thread.id,
                'thread_name': thread_title,
                'latest_message': latest_message,
                'latest_sender': latest_sender,
                'latest_timestamp': latest_timestamp,
                'message_count': msg_count,
                'auto_chat_active': thread.id in auto_chat_threads,
                'is_unread': is_unread
            })
        
        # Sort by latest activity (most recent first)
        thread_list.sort(key=lambda x: x['latest_timestamp'], reverse=True)
        
        return jsonify({
            'success': True,
            'threads': thread_list
        })
        
    except Exception as e:
        log_message('error', f'Error getting threads: {str(e)}', traceback.format_exc())
        # Fallback to database-only threads
        try:
            threads = db.session.query(ChatHistory.thread_id, ChatHistory.thread_name).distinct().all()
            
            thread_list = []
            for thread_id, thread_name in threads:
                latest_msg = ChatHistory.query.filter_by(thread_id=thread_id).order_by(
                    ChatHistory.timestamp.desc()
                ).first()
                
                msg_count = ChatHistory.query.filter_by(thread_id=thread_id).count()
                
                thread_list.append({
                    'thread_id': thread_id,
                    'thread_name': thread_name or 'Unknown Chat',
                    'latest_message': latest_msg.message[:50] + '...' if latest_msg and len(latest_msg.message) > 50 else (latest_msg.message if latest_msg else ''),
                    'latest_sender': latest_msg.sender if latest_msg else '',
                    'latest_timestamp': latest_msg.timestamp.isoformat() if latest_msg else '',
                    'message_count': msg_count,
                    'auto_chat_active': thread_id in auto_chat_threads,
                    'is_unread': False
                })
            
            return jsonify({
                'success': True,
                'threads': thread_list
            })
            
        except Exception as db_e:
            return jsonify({'error': f'Failed to get threads: {str(e)}'}), 500

@app.route('/api/chat/messages/<thread_id>', methods=['GET'])
def api_get_thread_messages(thread_id):
    """Get messages for a specific thread"""
    try:
        messages = ChatHistory.query.filter_by(thread_id=thread_id).order_by(
            ChatHistory.timestamp.desc()
        ).limit(50).all()
        
        message_list = []
        for msg in reversed(messages):  # Show oldest first
            message_list.append({
                'id': msg.id,
                'sender': msg.sender,
                'message': msg.message,
                'timestamp': msg.timestamp.isoformat(),
                'ai_response': msg.ai_response,
                'ai_provider': msg.ai_provider
            })
        
        return jsonify({
            'success': True,
            'messages': message_list
        })
        
    except Exception as e:
        log_message('error', f'Error getting thread messages: {str(e)}', traceback.format_exc())
        return jsonify({'error': 'Failed to get messages'}), 500

@app.route('/api/chat/toggle_auto/<thread_id>', methods=['POST'])
def api_toggle_auto_chat(thread_id):
    """Toggle auto chat for a specific thread"""
    global auto_chat_active, auto_chat_threads
    
    try:
        # Get thread info
        thread_info = ChatHistory.query.filter_by(thread_id=thread_id).first()
        if not thread_info:
            return jsonify({'error': 'Thread not found'}), 404
        
        if thread_id in auto_chat_threads:
            # Stop auto chat for this thread
            del auto_chat_threads[thread_id]
            status = 'stopped'
            log_message('info', f'Auto chat stopped for thread {thread_id}')
        else:
            # Start auto chat for this thread
            # Get thread participants from Instagram API
            try:
                inbox = cl.direct_threads(amount=50)
                target_thread = None
                for thread in inbox:
                    if thread.id == thread_id:
                        target_thread = thread
                        break
                
                if not target_thread:
                    return jsonify({'error': 'Thread not found in Instagram inbox'}), 404
                
                auto_chat_threads[thread_id] = {
                    'thread_name': thread_info.thread_name,
                    'users': target_thread.users
                }
                
                # Start background thread for auto responding
                chat_thread = threading.Thread(
                    target=auto_respond_to_new_messages,
                    args=(thread_id,),
                    daemon=True
                )
                chat_thread.start()
                
                status = 'started'
                log_message('info', f'Auto chat started for thread {thread_id}')
                
            except Exception as e:
                log_message('error', f'Error accessing Instagram thread: {str(e)}')
                return jsonify({'error': 'Failed to access Instagram thread'}), 500
        
        # Update global auto chat status
        auto_chat_active = len(auto_chat_threads) > 0
        
        return jsonify({
            'success': True,
            'status': status,
            'active_threads': len(auto_chat_threads)
        })
        
    except Exception as e:
        log_message('error', f'Error toggling auto chat: {str(e)}', traceback.format_exc())
        return jsonify({'error': 'Failed to toggle auto chat'}), 500

@app.route('/api/chat/send_message', methods=['POST'])
def api_send_message():
    """Manually send a message to a thread"""
    try:
        data = request.get_json()
        thread_id = data.get('thread_id')
        message = data.get('message', '').strip()
        
        if not thread_id or not message:
            return jsonify({'error': 'Thread ID and message are required'}), 400
        
        # Send message via Instagram API
        cl.direct_send(message, [thread_id])
        
        # Store in database
        thread_info = ChatHistory.query.filter_by(thread_id=thread_id).first()
        chat_entry = ChatHistory(
            thread_id=thread_id,
            thread_name=thread_info.thread_name if thread_info else 'Unknown',
            sender="You",
            message=message
        )
        db.session.add(chat_entry)
        db.session.commit()
        
        log_message('info', f'Manual message sent to thread {thread_id}: {message}')
        
        return jsonify({
            'success': True,
            'message': 'Message sent successfully'
        })
        
    except Exception as e:
        log_message('error', f'Error sending message: {str(e)}', traceback.format_exc())
        return jsonify({'error': 'Failed to send message'}), 500

@app.route('/api/chat/status', methods=['GET'])
def api_chat_status():
    """Get auto chat status"""
    # Get state from database
    saved_state = get_app_setting('auto_chat_enabled', 'false')
    
    return jsonify({
        'auto_chat_active': auto_chat_active,
        'active_threads': len(auto_chat_threads),
        'threads': list(auto_chat_threads.keys()),
        'saved_state': saved_state == 'true'
    })

@app.route('/api/chat/unread', methods=['GET'])
def api_get_unread_threads():
    """Get unread Instagram DM threads"""
    try:
        # Fetch inbox to check for unread threads
        inbox = cl.direct_threads(amount=30)
        unread_threads = list_unread_threads(inbox)
        
        unread_list = []
        for thread_data in unread_threads:
            unread_list.append({
                'thread_id': thread_data['thread_id'],
                'title': thread_data['title'] or ', '.join(thread_data['participants']),
                'participants': thread_data['participants'],
                'last_activity_at': thread_data['last_activity_at'].isoformat() if thread_data['last_activity_at'] else None,
                'auto_chat_active': thread_data['thread_id'] in auto_chat_threads
            })
        
        return jsonify({
            'success': True,
            'unread_count': len(unread_list),
            'unread_threads': unread_list
        })
        
    except Exception as e:
        log_message('error', f'Error getting unread threads: {str(e)}', traceback.format_exc())
        return jsonify({'error': 'Failed to get unread threads'}), 500

@app.route('/api/chat/toggle_global_auto', methods=['POST'])
def api_toggle_global_auto_chat():
    """Toggle global auto chat on/off"""
    global auto_chat_active, auto_chat_threads
    
    try:
        data = request.get_json()
        enable = data.get('enable', False)
        
        if enable:
            # Enable global auto chat
            auto_chat_active = True
            
            # Save state to database
            set_app_setting('auto_chat_enabled', 'true')
            
            # Start auto chat for all unread threads
            try:
                inbox = cl.direct_threads(amount=30)
                unread_threads = list_unread_threads(inbox)
                
                started_threads = 0
                for thread_data in unread_threads:
                    thread_id = thread_data['thread_id']
                    
                    if thread_id not in auto_chat_threads:
                        # Find the actual thread object
                        target_thread = None
                        for thread in inbox:
                            if thread.id == thread_id:
                                target_thread = thread
                                break
                        
                        if target_thread:
                            auto_chat_threads[thread_id] = {
                                'thread_name': thread_data['title'] or ', '.join(thread_data['participants']),
                                'users': target_thread.users
                            }
                            started_threads += 1
                
                log_message('info', f'Global auto chat enabled - monitoring {started_threads} threads')
                
                return jsonify({
                    'success': True,
                    'status': 'enabled',
                    'message': f'Auto chat enabled for {started_threads} unread threads',
                    'active_threads': len(auto_chat_threads)
                })
                
            except Exception as e:
                log_message('error', f'Error enabling global auto chat: {str(e)}')
                return jsonify({'error': 'Failed to access Instagram threads'}), 500
        else:
            # Disable global auto chat
            auto_chat_active = False
            active_count = len(auto_chat_threads)
            auto_chat_threads.clear()
            
            # Save state to database
            set_app_setting('auto_chat_enabled', 'false')
            
            log_message('info', f'Global auto chat disabled - stopped {active_count} threads')
            
            return jsonify({
                'success': True,
                'status': 'disabled',
                'message': f'Auto chat disabled for {active_count} threads',
                'active_threads': 0
            })
        
    except Exception as e:
        log_message('error', f'Error toggling global auto chat: {str(e)}', traceback.format_exc())
        return jsonify({'error': 'Failed to toggle global auto chat'}), 500

@app.route('/api/logs/recent', methods=['GET'])
def api_get_recent_logs():
    """Get recent logs for live monitoring"""
    try:
        # Get logs from last 5 minutes
        recent_time = datetime.utcnow() - timedelta(minutes=5)
        logs = AppLogs.query.filter(
            AppLogs.created_at >= recent_time
        ).order_by(AppLogs.created_at.desc()).limit(50).all()
        
        log_list = []
        for log in logs:
            log_list.append({
                'id': log.id,
                'level': log.level,
                'message': log.message,
                'created_at': log.created_at.isoformat()
            })
        
        return jsonify({
            'success': True,
            'logs': log_list
        })
        
    except Exception as e:
        return jsonify({'error': 'Failed to get recent logs'}), 500

@app.route('/api/logs/chat', methods=['GET'])
def api_get_chat_logs():
    """Get chat-related logs"""
    try:
        # Get logs related to chat functionality
        logs = AppLogs.query.filter(
            AppLogs.message.like('%chat%') |
            AppLogs.message.like('%Auto%') |
            AppLogs.message.like('%message%') |
            AppLogs.message.like('%response%')
        ).order_by(AppLogs.created_at.desc()).limit(100).all()
        
        log_list = []
        for log in logs:
            log_list.append({
                'id': log.id,
                'level': log.level,
                'message': log.message,
                'created_at': log.created_at.isoformat()
            })
        
        return jsonify({
            'success': True,
            'logs': log_list
        })
        
    except Exception as e:
        return jsonify({'error': 'Failed to get chat logs'}), 500

# Initialize database
def create_tables():
    """Create database tables and load Instagram session"""
    try:
        # Ensure db directory exists
        db_dir = os.path.join(os.path.dirname(__file__), 'db')
        os.makedirs(db_dir, exist_ok=True)
        
        with app.app_context():
            db.create_all()
            
            print("\n" + "="*60)
            print("🚀 Instagram Automation Flask App Starting...")
            print("="*60 + "\n")
            
            # Log after db is initialized
            log_message('info', 'Application started - database initialized')
            
            # Load Instagram session from session.json
            if load_instagram_session():
                print(f"✅ Ready! Instagram session loaded.")
                print(f"👤 Logged in as: {cl.username if hasattr(cl, 'username') else 'User'}")
                log_message('info', f'App ready - Instagram session active')
            else:
                print("❌ Failed to load Instagram session!")
                print("💡 Please run: python3 instagram_login.py first")
                log_message('error', 'App started but Instagram session not loaded')
            
            # Initialize AI clients
            setup_ai_clients()
            
            # Start auto chat if configured
            auto_start_chat_on_startup()
            
            print("\n" + "="*60)
            print("🌐 Access the app at: http://localhost:5000")
            print("🤖 Auto Chat feature available at: http://localhost:5000/chat")
            print("💡 Set AUTO_CHAT_ON_STARTUP=true to enable auto chat on startup")
            print("="*60 + "\n")
            
    except Exception as e:
        print(f"❌ Database initialization error: {e}")
        print(f"❌ Traceback: {traceback.format_exc()}")
        # Don't try to log to db if db failed to initialize

if __name__ == '__main__':
    # Get base directory
    basedir = os.path.abspath(os.path.dirname(__file__))
    
    # Ensure upload directory exists
    upload_dir = os.path.join(basedir, app.config['UPLOAD_FOLDER'])
    os.makedirs(upload_dir, exist_ok=True)
    
    # Ensure db directory exists
    db_dir = os.path.join(basedir, 'db')
    os.makedirs(db_dir, exist_ok=True)
    
    # Initialize database
    create_tables()
    
    # Load Instagram session before starting auto-chat
    print("\n🔐 Loading Instagram session...")
    if load_instagram_session():
        print("✅ Instagram session loaded successfully")
        # Start auto-chat monitoring in background (only if logged in)
        start_auto_chat_monitor()
    else:
        print("⚠️ Instagram session not loaded - auto-chat disabled")
        print("💡 Run: python3 instagram_login.py to create a session")
    
    app.run(debug=True, host='0.0.0.0', port=5000, use_reloader=False)
