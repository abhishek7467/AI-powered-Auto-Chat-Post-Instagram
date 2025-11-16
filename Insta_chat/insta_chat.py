#!/usr/bin/env python3
"""
Instagram Auto-Chat Bot
Monitors Instagram DMs and auto-replies using Google Gemini AI

Usage:
    python3 insta_chat.py
"""

import os
import sys
import time
import random
from datetime import datetime
from dotenv import load_dotenv

# Add parent directory to path for imports
parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(parent_dir)

# Load environment variables
load_dotenv()

# Import instagram_login after adding parent to path
from instagram_login import login_ins

# Import Instagram client
from instagrapi import Client

# Import AI libraries
try:
    from openai import OpenAI
    HAS_OPENAI = True
except ImportError:
    print("⚠️ openai not installed")
    print("💡 Run: pip install openai")
    HAS_OPENAI = False

try:
    import google.generativeai as genai
    HAS_GEMINI = True
except ImportError:
    print("⚠️ google-generativeai not installed")
    print("💡 Run: pip install google-generativeai")
    HAS_GEMINI = False

# Configuration
OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY')
GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY')
SESSION_FILE = os.path.join(parent_dir, "instagram_session", "session.json")
CHECK_INTERVAL = 5  # seconds between checking for new messages
MAX_CONTEXT_MESSAGES = 14  # number of messages to use for AI context

# Global AI clients
openai_client = None
gemini_model = None


class InstagramAutoChat:
    """Instagram Auto-Chat Bot with AI responses"""
    
    def __init__(self):
        self.cl = None
        self.running = False
        self.processed_messages = set()  # Track processed messages to avoid duplicates
        
    def initialize_client(self):
        """Initialize Instagram client and load session"""
        print("="*80)
        print("🤖 INSTAGRAM AUTO-CHAT BOT")
        print("="*80)
        
        # Initialize Instagram client
        self.cl = login_ins()
        return self.cl is not None
    
    def initialize_ai_clients(self):
        """Initialize OpenAI and Gemini AI clients"""
        global openai_client, gemini_model
        has_any = False
        
        # Initialize OpenAI
        if HAS_OPENAI and OPENAI_API_KEY and OPENAI_API_KEY.strip():
            try:
                openai_client = OpenAI(api_key=OPENAI_API_KEY)
                # Test the connection
                test_response = openai_client.chat.completions.create(
                    model="gpt-3.5-turbo",
                    messages=[{"role": "user", "content": "Hi"}],
                    max_tokens=5
                )
                print("✅ OpenAI (ChatGPT) configured successfully")
                has_any = True
            except Exception as e:
                print(f"❌ OpenAI configuration error: {e}")
                openai_client = None
        else:
            if not HAS_OPENAI:
                print("⚠️ OpenAI library not available")
            else:
                print("⚠️ OPENAI_API_KEY not found in environment")
                print("💡 Add it to your .env file: OPENAI_API_KEY=your_key_here")
        
        # Initialize Gemini
        if HAS_GEMINI and GEMINI_API_KEY and GEMINI_API_KEY.strip():
            try:
                genai.configure(api_key=GEMINI_API_KEY)
                # Test the connection
                gemini_model = genai.GenerativeModel('gemini-2.5-flash-preview-09-2025')
                print("✅ Gemini AI configured successfully")
                has_any = True
            except Exception as e:
                print(f"❌ Gemini configuration error: {e}")
                gemini_model = None
        else:
            if not HAS_GEMINI:
                print("⚠️ Gemini library not available")
            else:
                print("⚠️ GEMINI_API_KEY not found in environment")
                print("💡 Add it to your .env file: GEMINI_API_KEY=your_key_here")
        
        if not has_any:
            print("⚠️ No AI providers available - will use fallback responses")
        
        return has_any
    
    def generate_ai_response(self, message, conversation_history, sender_name):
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
            provider = 'openai' if (openai_client is not None and HAS_OPENAI) else 'gemini'
            print(f"  🎯 Using AI provider: {provider.upper()}")
            
            # Try OpenAI first
            if provider == 'openai' and openai_client is not None and HAS_OPENAI:
                try:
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
                        return ai_text
                    else:
                        raise Exception("Empty response from OpenAI")
                except Exception as e:
                    print(f"    ⚠️ OpenAI error: {e}, trying Gemini...")
                    provider = 'gemini'
            
            # Try Gemini (either as primary choice or fallback)
            if provider == 'gemini' and gemini_model is not None and HAS_GEMINI:
                try:
                    response = gemini_model.generate_content(prompt)
                    ai_text = response.text.strip() if response and response.text else ""
                    if ai_text:
                        return ai_text
                    else:
                        raise Exception("Empty response from Gemini")
                except Exception as e:
                    print(f"    ⚠️ Gemini error: {e}")
                    raise
                    
        except Exception as e:
            print(f"    ⚠️ AI generation error: {e}")
        
        # Return fallback response if all AI methods fail
        fallback_responses = [
            f"Hi {sender_name}! Thanks for your message. I'll get back to you soon! 😊",
            "That's interesting! Tell me more 😊",
            "Haha nice! What's up with you today?",
            "Cool! I'm just chilling. You?",
            "Awesome! How's your day going?",
            "Nice to hear from you! What are you up to?",
            "That sounds good! I'm doing well too 😄"
        ]
        print(f"  🎲 Using fallback response")
        return random.choice(fallback_responses)
    
    def process_unread_messages(self):
        """Check and respond to unread messages"""
        try:
            # Fetch unread threads
            unread_threads = self.cl.direct_threads(amount=20, selected_filter="unread")
            
            if not unread_threads:
                return 0
            
            print(f"\n{'='*80}")
            print(f"🔔 [{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Found {len(unread_threads)} unread thread(s)")
            print(f"{'='*80}")
            
            processed_count = 0
            
            for i, thread in enumerate(unread_threads, 1):
                thread_id = thread.id
                participants = [u.username for u in thread.users]
                thread_title = thread.thread_title or ', '.join(participants)
                
                print(f"\n💬 Thread {i}/{len(unread_threads)}: {thread_title}")
                print(f"🆔 ID: {thread_id}")
                print("-" * 60)
                
                try:
                    # Fetch messages
                    messages = thread.messages or self.cl.direct_messages(thread_id, amount=MAX_CONTEXT_MESSAGES)
                    
                    if not messages:
                        print("  ⚠️ No messages found")
                        continue
                    
                    latest_msg = messages[0]
                    
                    # Skip if you sent the last message
                    if latest_msg.is_sent_by_viewer:
                        print("  ⏭️ Skipping (you sent the last message)")
                        continue
                    
                    # Skip if no text
                    if not latest_msg.text:
                        print("  ⏭️ Skipping (no text in message)")
                        continue
                    
                    # Create unique message ID to track processed messages
                    msg_id = f"{thread_id}_{latest_msg.id}"
                    if msg_id in self.processed_messages:
                        print("  ⏭️ Already processed this message")
                        continue
                    
                    # Get sender info
                    sender = next(
                        (u.username for u in thread.users if u.pk == latest_msg.user_id),
                        str(latest_msg.user_id)
                    )
                    
                    message_text = latest_msg.text
                    timestamp = latest_msg.timestamp.strftime("%Y-%m-%d %H:%M:%S")
                    
                    print(f"  📩 From: {sender}")
                    print(f"  ⏰ Time: {timestamp}")
                    print(f"  💬 Message: {message_text[:100]}{'...' if len(message_text) > 100 else ''}")
                    
                    # Build conversation history
                    print(f"  📚 Building context from last {MAX_CONTEXT_MESSAGES} messages...")
                    all_messages = self.cl.direct_messages(thread_id, amount=MAX_CONTEXT_MESSAGES)
                    
                    conv_history = []
                    for msg in reversed(all_messages):
                        if msg.text:
                            msg_sender = "You" if msg.is_sent_by_viewer else sender
                            conv_history.append({
                                "sender": msg_sender,
                                "message": msg.text
                            })
                    
                    print(f"  📝 Using {len(conv_history)} messages for context")
                    
                    # Generate AI response
                    print(f"  🤖 Generating AI response...")
                    ai_reply = self.generate_ai_response(message_text, conv_history, sender)
                    
                    print(f"  ✅ AI Response: {ai_reply[:150]}{'...' if len(ai_reply) > 150 else ''}")
                    
                    # Send reply
                    self.cl.direct_send(text=ai_reply, thread_ids=[thread_id])
                    print(f"  📤 Sent response to {sender}")
                    
                    # Mark as seen
                    self.cl.direct_send_seen(thread_id)
                    print(f"  👁️ Marked as read")
                    
                    # Track this message as processed
                    self.processed_messages.add(msg_id)
                    processed_count += 1
                    
                    # Small delay between responses
                    time.sleep(2)
                    
                except Exception as e:
                    print(f"  ❌ Error processing thread: {e}")
                    continue
            
            return processed_count
            
        except Exception as e:
            print(f"❌ Error checking messages: {e}")
            return 0
    
    def run(self):
        """Main loop - continuously check for messages"""
        # Initialize
        if not self.initialize_client():
            return
        
        has_ai = self.initialize_ai_clients()
        
        # Show AI status
        ai_status = []
        if openai_client:
            ai_status.append("✅ OpenAI")
        if gemini_model:
            ai_status.append("✅ Gemini")
        if not ai_status:
            ai_status.append("⚠️ Fallback Mode")
        
        print(f"\n{'='*80}")
        print(f"🚀 AUTO-CHAT BOT STARTED")
        print(f"{'='*80}")
        print(f"⏱️  Check interval: {CHECK_INTERVAL} seconds")
        print(f"📚 Context messages: {MAX_CONTEXT_MESSAGES}")
        print(f"🤖 AI Status: {' | '.join(ai_status)}")
        print(f"{'='*80}")
        print(f"💡 Press Ctrl+C to stop\n")
        
        self.running = True
        check_count = 0
        
        try:
            while self.running:
                check_count += 1
                print(f"🔍 Check #{check_count} - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
                
                processed = self.process_unread_messages()
                
                if processed > 0:
                    print(f"\n✅ Processed {processed} message(s)")
                else:
                    print("📭 No unread messages")
                
                print(f"⏳ Sleeping for {CHECK_INTERVAL} seconds...")
                print("-" * 80)
                time.sleep(CHECK_INTERVAL)
                
        except KeyboardInterrupt:
            print(f"\n\n{'='*80}")
            print("🛑 STOPPING AUTO-CHAT BOT")
            print(f"{'='*80}")
            print(f"✅ Processed {len(self.processed_messages)} unique messages")
            print(f"✅ Completed {check_count} checks")
            print("👋 Goodbye!")
            self.running = False


def main():
    """Main entry point"""
    bot = InstagramAutoChat()
    bot.run()


if __name__ == "__main__":
    main()
