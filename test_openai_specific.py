"""
Test OpenAI specifically with the same format as generate_ai_response function
"""
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

print("=" * 70)
print("Testing OpenAI Integration (matching app.py logic)")
print("=" * 70)

# Import and setup
try:
    from openai import OpenAI
    HAS_OPENAI = True
except ImportError:
    HAS_OPENAI = False
    print("❌ OpenAI library not installed")
    exit(1)

OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')

if not OPENAI_API_KEY or not OPENAI_API_KEY.strip():
    print("❌ OPENAI_API_KEY not set in .env file")
    exit(1)

print(f"\n✅ OpenAI library imported")
print(f"✅ API Key loaded from .env")

# Initialize client (same as in app.py)
try:
    openai_client = OpenAI(api_key=OPENAI_API_KEY)
    print(f"✅ OpenAI client initialized")
except Exception as e:
    print(f"❌ Failed to initialize OpenAI client: {e}")
    exit(1)

# Test with a simple message (same logic as in generate_ai_response)
test_message = "Okay so let's start the trip plan continue?"
conversation_history = [
    {"sender": "User", "message": "Hey, want to go on a trip?"},
    {"sender": "Bot", "message": "Sure! Where do you want to go?"},
]

# Build context (same as in app.py)
context = "\n".join([f"{h['sender']}: {h['message']}" for h in conversation_history[-5:]])

prompt = f"""You are having a casual, friendly conversation on Instagram Direct Messages. 
Keep responses natural, engaging, and conversational. Avoid being too formal.
Chat rules:
DO not call bhai just refer to the user by their first name if known or call it accordingly chat messages.
Try to give the response is the same language which is used by the user in the message.

Previous conversation:
{context}

Latest message: {test_message}

Respond in a friendly, casual way (max 100 words):"""

print(f"\n📝 Test Message: {test_message}")
print(f"📚 Context Messages: {len(conversation_history)}")
print(f"\n🔄 Calling OpenAI API...")

# Make the API call (exact same code as in app.py)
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
    
    print(f"\n✅ OpenAI API call successful!")
    print(f"\n🤖 AI Response:")
    print(f"{'=' * 70}")
    print(ai_text)
    print(f"{'=' * 70}")
    
    if ai_text:
        print(f"\n✅ Response generated successfully!")
        print(f"📊 Response length: {len(ai_text)} characters")
    else:
        print(f"\n⚠️ Response is empty!")
        
except Exception as e:
    print(f"\n❌ OpenAI API Error: {str(e)}")
    import traceback
    traceback.print_exc()

print("\n" + "=" * 70)
print("Test Complete!")
print("=" * 70)
