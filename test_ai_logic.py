"""
Quick test to verify AI provider selection logic
"""
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Test the logic
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')

print("=" * 60)
print("AI Provider Configuration Check")
print("=" * 60)

print(f"\n📋 Environment Variables:")
print(f"   OPENAI_API_KEY: {'✅ Set' if OPENAI_API_KEY and OPENAI_API_KEY.strip() else '❌ Not Set'}")
print(f"   GEMINI_API_KEY: {'✅ Set' if GEMINI_API_KEY and GEMINI_API_KEY.strip() else '❌ Not Set'}")

# Simulate the auto-detection logic
HAS_OPENAI = True
HAS_GEMINI = True

openai_client = None
gemini_model = None

# OpenAI setup
if OPENAI_API_KEY and OPENAI_API_KEY.strip() and HAS_OPENAI:
    try:
        from openai import OpenAI
        openai_client = OpenAI(api_key=OPENAI_API_KEY)
        print("\n✅ OpenAI client would be initialized")
    except Exception as e:
        print(f"\n❌ OpenAI Error: {e}")
else:
    print("\n⚠️ OpenAI would NOT be initialized")

# Gemini setup
if GEMINI_API_KEY and GEMINI_API_KEY.strip() and HAS_GEMINI:
    try:
        import google.generativeai as genai
        genai.configure(api_key=GEMINI_API_KEY)
        gemini_model = genai.GenerativeModel('gemini-2.5-flash-preview-09-2025')
        print("✅ Gemini client would be initialized")
    except Exception as e:
        print(f"❌ Gemini Error: {e}")
else:
    print("⚠️ Gemini would NOT be initialized")

# Auto-detection logic
print("\n" + "=" * 60)
print("Auto-Detection Logic Test")
print("=" * 60)

provider = 'auto'
if provider == 'auto':
    if gemini_model is not None and HAS_GEMINI:
        selected = 'gemini'
    else:
        selected = 'openai'
    print(f"\n🎯 Selected Provider: {selected.upper()}")
    
print(f"\n📊 Summary:")
print(f"   OpenAI Client: {'✅ Available' if openai_client else '❌ Not Available'}")
print(f"   Gemini Model: {'✅ Available' if gemini_model else '❌ Not Available'}")
print(f"   Default Provider: {selected.upper()}")

print("\n" + "=" * 60)
