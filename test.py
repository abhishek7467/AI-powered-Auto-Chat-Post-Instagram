"""
Test script for OpenAI and Gemini API integration
"""
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')

# Test OpenAI
print("=" * 50)
print("Testing OpenAI API")
print("=" * 50)

try:
    from openai import OpenAI
    
    # Initialize client
    client = OpenAI(api_key=OPENAI_API_KEY)
    
    # Call the model
    response = client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are a friendly assistant."},
            {"role": "user", "content": "Say hello in a friendly way!"}
        ],
        max_tokens=50
    )
    
    # Print full response
    print("✅ OpenAI is working!")
    print(f"Response: {response.choices[0].message.content}")
    
except Exception as e:
    print(f"❌ OpenAI Error: {str(e)}")

# Test Gemini
print("\n" + "=" * 50)
print("Testing Gemini API")
print("=" * 50)

try:
    import google.generativeai as genai
    
    # Configure Gemini
    genai.configure(api_key=GEMINI_API_KEY)
    
    # Initialize model
    model = genai.GenerativeModel('gemini-2.5-flash-preview-09-2025')
    
    # Generate response
    response = model.generate_content("Say hello in a friendly way!")
    
    print("✅ Gemini is working!")
    print(f"Response: {response.text}")
    
except Exception as e:
    print(f"❌ Gemini Error: {str(e)}")
