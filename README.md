# 🚀 Instagram Automation Flask Web Application

A complete, production-ready web application for Instagram automation using Flask and instagrapi with **AI-powered Auto Chat** feature, Freepik web scraping, and batch image posting capabilities.

---

## 📋 Table of Contents
- [Features](#-features)
- [Prerequisites](#-prerequisites)
- [Installation & Setup](#-installation--setup)
- [Initial Instagram Authentication](#-initial-instagram-authentication-required)
- [How to Run](#-how-to-run)
- [Usage Guide](#-usage-guide)
- [Project Structure](#-project-structure)
- [Troubleshooting](#-troubleshooting)
- [API Configuration](#-api-configuration)

---

## ✨ Features

### 🔐 **Instagram Authentication**
- Secure login with Instagram credentials
- Session management (save/load session.json)
- Automatic session restoration
- OTP/2FA support for secure authentication

### 📸 **Image Upload & Posting**
- Single image upload
- Carousel posts (2-10 images)
- Batch upload with configurable sizes
- Freepik web scraping integration for automatic image downloads

### 🤖 **AI Auto Chat**
- Automatic response to Instagram DMs using OpenAI GPT & Google Gemini
- **Monitors PRIMARY inbox** - Bot responds to users in Instagram primary messages
- Chats automatically appear in the PRIMARY folder for better visibility
- Global auto chat toggle - enable/disable for all unread threads at once
- Automatic message fetching every 2 seconds when auto chat is active
- Toggle auto-chat per individual thread
- Smart conversation context awareness
- Fallback responses when AI APIs are unavailable
- Auto-start functionality on application startup (configurable)
- Real-time chat thread monitoring
- **Standalone chat mode** for independent operation
- Engages with users naturally in their primary Instagram inbox

### 🎨 **Smart Caption Generation**
- Automatic caption cleaning
- Stopword removal
- Auto-generated hashtags (max 25)
- Custom caption support

### 📊 **Advanced Features**
- Upload history with filtering
- Real-time application logs
- Error handling and retry logic
- Background batch processing
- Progress tracking
- Jupyter notebooks for testing and experimentation

### 💻 **Modern UI**
- Bootstrap 5 responsive design
- Instagram-inspired color scheme
- Real-time progress indicators
- Mobile-friendly interface

---

## 🔧 Prerequisites

Before you begin, ensure you have the following installed:

- **Python 3.8 or higher**
- **pip** (Python package manager)
- **Git** (for cloning repository)
- **Virtual environment** (recommended)
- **Instagram Account** with valid credentials
- **Optional:** OpenAI API key and/or Google Gemini API key (for AI chat features) https://aistudio.google.com/api-keys

---

## 📦 Installation & Setup

### Step 1: Clone the Repository (if applicable)
```bash
cd /path/to/your/project
# If you haven't cloned yet, clone the repository
# git clone https://github.com/abhishek7467/AI-powered-Auto-Chat-Post-Instagram.git
cd instagram_flask_app
```

### Step 2: Create and Activate Virtual Environment
```bash
# Create virtual environment
python3 -m venv venv

# Activate virtual environment
# On Linux/Mac:
source venv/bin/activate

# On Windows:
venv\Scripts\activate
```

### Step 3: Install Dependencies
```bash
# Install all required packages
pip install -r requirements.txt
```

This will install:
- Flask (web framework)
- instagrapi (Instagram API)
- SQLAlchemy (database)
- Selenium (web scraping)
- Pillow (image processing)
- OpenAI & Google Gemini (AI chat)
- NLTK (natural language processing)
- And more...

### Step 4: Download NLTK Data (Required for caption processing)
```bash
python3 -c "import nltk; nltk.download('stopwords'); nltk.download('punkt')"
```

### Step 5: Create Required Directories
The application will create these automatically, but you can create them manually:
```bash
mkdir -p uploads/freepik_scraped
mkdir -p instagram_session
mkdir -p instance
mkdir -p db
```

---

## 🔑 Initial Instagram Authentication (REQUIRED)

**⚠️ IMPORTANT: You MUST run this before using any other feature!**

Before running the Flask app or any chat features, you need to authenticate with Instagram:

```bash
python3 instagram_login.py
```

### What to expect:
1. You'll see: `🚀 Instagram Session Generator`

![alt text](first_session_generation_1.png)

2. It will prompt: `Enter code (6 digits) for photo.sphere.pixels (ChallengeChoice.EMAIL):`

3. **Check your Instagram email** for a 6-digit verification code
4. **Enter the code** (e.g., `435407`)
5. Wait 5 seconds for code verification
6. On success, you'll see:
   - ✅ Session saved!
   - 👤 User: photo.sphere.pixels
   - ✅ Session saved to: instagram_session/session.json
   - ✅ You can now run the Flask app: python3 app.py

![alt text](image.png)

### Session File:
- The session is saved in: `instagram_session/session.json`
- This file is used by all features (Flask app, chat bot, notebooks)
- You only need to login once (unless session expires)
- **Keep this file secure** - it contains your authentication tokens

---

## 🚀 How to Run

After completing the initial authentication, you can run the application in multiple modes:

### Option 1: Full Flask Web Application (with UI)
```bash
python3 app.py
```
Access the web interface at: **http://localhost:5000**

**Available Pages:**
- `/` - Home page
- `/login` - Instagram login page
- `/upload` - Upload and post images
- `/chat` - AI Auto Chat interface
- `/history` - View upload history
- `/logs` - View application logs
- `/scrape` - Freepik scraping interface

### Option 2: Independent AI Chat Bot (No Web UI)
Run the standalone chat bot for automated DM responses in PRIMARY inbox:
```bash
python3 Insta_chat/insta_chat.py
```

**Features:**
- **Monitors Instagram PRIMARY inbox** - All conversations in primary folder
- Chats with users automatically in PRIMARY messages
- Auto-replies using Google Gemini AI
- Runs independently without Flask
- Checks for new messages every 5 seconds
- Maintains conversation context
- Users receive responses in their PRIMARY Instagram chats

### Option 3: Jupyter Notebooks
For testing and experimentation:

**Chat Options Notebook:**
```bash
jupyter notebook chat_options.ipynb
```

**Freepik Web Scraping Notebook:**
```bash
jupyter notebook freepick_web_scraping.ipynb
```

---

## 📖 Usage Guide

### 1. Login to Instagram (Web UI)
- Go to http://localhost:5000/login
- Enter your Instagram username and password
- Session will be saved automatically

### 2. Upload Images
**Single Image Upload:**
- Navigate to `/upload`
- Select an image
- Add caption (optional)
- Click "Upload"

**Carousel Posts:**
- Select 2-10 images
- Add caption
- Upload as carousel

**Batch Upload:**
- Upload multiple images
- Configure batch size
- System will post automatically with delays

### 3. AI Auto Chat

**Important:** The bot monitors and responds to messages in your **Instagram PRIMARY inbox**. This means:
- ✅ Users chatting with you will appear in your PRIMARY folder
- ✅ Bot responses are sent as PRIMARY messages
- ✅ Better visibility and engagement with your audience
- ✅ Professional conversation management

**Setup (Optional):**
```bash
# Set API keys as environment variables
export GEMINI_API_KEY="your-gemini-api-key"
export OPENAI_API_KEY="your-openai-api-key"
```

**Using Web Interface:**
- Go to `/chat`
- Bot monitors **PRIMARY inbox messages** automatically
- Toggle "Enable Auto Chat" for global control
- Or toggle individual threads
- Messages are checked every 2 seconds
- AI responds automatically to unread messages in PRIMARY folder
- Conversations remain in PRIMARY for easy access

**Using Standalone Bot For Auto Chat:**
- Run: `python3 Insta_chat/insta_chat.py`
- Bot monitors PRIMARY inbox independently
- Automatically responds to users in PRIMARY messages
- Bot runs in terminal
- Press Ctrl+C to stop

**How It Works:**
1. Users send messages to your Instagram (appear in PRIMARY)
2. Bot detects new messages in PRIMARY inbox
3. AI generates contextual responses
4. Bot replies automatically in PRIMARY conversation
5. All chats stay organized in PRIMARY folder

### 4. Freepik Web Scraping
- Navigate to `/scrape`
- Enter search keywords
- Select number of images to download
- Images saved in `uploads/freepik_scraped/`
- Can be used directly for Instagram posts

### 5. View History
- Go to `/history`
- Filter by date range
- View all uploaded posts
- Track batch operations

### 6. Monitor Logs
- Go to `/logs`
- View real-time application logs
- Debug issues
- Track operations

---

## 📁 Project Structure

```
instagram_flask_app/
├── app.py                          # Main Flask application
├── instagram_login.py              # Initial Instagram authentication script
├── requirements.txt                # Python dependencies
├── README.md                       # This file
├── config/
│   ├── config.py                   # Configuration settings
├── Insta_chat/
│   ├── insta_chat.py              # Standalone AI chat bot
│   └── requirements.txt            # Chat bot dependencies
├── scraper/
│   └── freepik_scraper.py         # Freepik web scraping module
├── templates/                      # HTML templates
│   ├── base.html
│   ├── index.html
│   ├── login.html
│   ├── upload.html
│   ├── chat.html
│   ├── history.html
│   ├── logs.html
│   └── scrape.html
├── static/
│   └── styles.css                  # Custom CSS styles
├── instagram_session/
│   └── session.json               # Instagram session (created after login)
├── uploads/                        # Uploaded images storage
│   └── freepik_scraped/           # Scraped images from Freepik
├── instance/                       # Flask instance folder
├── db/                            # Database files
├── chat_options.ipynb             # Jupyter notebook for chat testing
└── freepick_web_scraping.ipynb   # Jupyter notebook for scraping testing
```

---

## 🔍 Troubleshooting

### Common Issues and Solutions

#### 1. "No session file found. Logging in..."
**Solution:** Run `python3 instagram_login.py` first to create the session.

#### 2. "Challenge required" or "Two-factor authentication"
**Solution:** 
- Check your email for Instagram verification code
- Enter the 6-digit code when prompted
- Make sure you're using the correct Instagram account

#### 3. "Session expired"
**Solution:** Delete `instagram_session/session.json` and run `python3 instagram_login.py` again.

#### 4. "ModuleNotFoundError"
**Solution:** 
```bash
# Make sure you're in the virtual environment
source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install -r requirements.txt
```

#### 5. AI Chat not responding
**Solution:**
- Verify API keys are set: `echo $GEMINI_API_KEY`
- Check if the API key is valid
- Ensure you have internet connection
- The bot falls back to generic responses if AI is unavailable

#### 6. Images not uploading
**Solution:**
- Check image format (JPG, PNG supported)
- Verify image size (Instagram limits: max 1080px width)
- Ensure proper file permissions in `uploads/` directory
- Check disk space

#### 7. Database locked errors
**Solution:**
- The app has automatic retry logic
- If persists, delete `instance/app.db` and restart
- Database will be recreated automatically

#### 8. Freepik scraper not working
**Solution:**
- Ensure Selenium and webdriver-manager are installed
- Check internet connection
- Freepik might have changed their website structure (check logs)
- Try different search keywords

#### 9. Port 5000 already in use
**Solution:**
```bash
# Find and kill the process using port 5000
lsof -ti:5000 | xargs kill -9

# Or change the port in app.py:
# app.run(debug=True, port=5001)
```

#### 10. Jupyter notebooks won't start
**Solution:**
```bash
pip install jupyter notebook
jupyter notebook
```

---

## 🔐 API Configuration

### Google Gemini API (for AI Chat)

1. **Get API Key:**
   - Go to https://makersuite.google.com/app/apikey
   - Create a new API key
   - Copy the key

2. **Set Environment Variable:**
   ```bash
   # Linux/Mac (temporary - current session only)
   export GEMINI_API_KEY="your-api-key-here"
   
   # Linux/Mac (permanent - add to ~/.bashrc or ~/.zshrc)
   echo 'export GEMINI_API_KEY="your-api-key-here"' >> ~/.bashrc
   source ~/.bashrc
   
   # Windows (temporary)
   set GEMINI_API_KEY=your-api-key-here
   
   # Windows (permanent)
   setx GEMINI_API_KEY "your-api-key-here"
   ```

3. **Or use .env file:**
   Create a `.env` file in the project root:
   ```bash
   GEMINI_API_KEY=your-api-key-here
   ```

### OpenAI API (Alternative for AI Chat)

1. **Get API Key:**
   - Go to https://platform.openai.com/api-keys
   - Create a new secret key
   - Copy the key

2. **Set Environment Variable:**
   ```bash
   # Linux/Mac
   export OPENAI_API_KEY="your-openai-api-key"
   
   # Windows
   set OPENAI_API_KEY=your-openai-api-key
   ```

3. **Or add to .env file:**
   ```bash
   OPENAI_API_KEY=your-openai-api-key
   ```

### Flask Configuration

You can also configure Flask settings in `.env`:
```bash
SECRET_KEY=your-super-secret-key-change-this
DATABASE_URL=sqlite:///db/app.db
FLASK_ENV=development
FLASK_DEBUG=1
OPENAI_API_KEY=your-openai-api-key
GEMINI_API_KEY=your-google-gemini-api-key
AUTO_CHAT_ON_STARTUP=false
```

**Note:** AI API keys are optional. The app works without them, but AI chat features will be disabled.

---

## 📝 Quick Start Summary

**Complete Setup in 5 Steps:**

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Download NLTK data
python3 -c "import nltk; nltk.download('stopwords'); nltk.download('punkt')"

# 3. ⚠️ REQUIRED: Login to Instagram (handles OTP)
python3 instagram_login.py
# Follow prompts, enter OTP from email

# 4. Run the Flask app with UI
python3 app.py
# Visit http://localhost:5000

# OR run standalone chat bot
python3 Insta_chat/insta_chat.py

# OR run Jupyter notebooks
jupyter notebook chat_options.ipynb
# or
jupyter notebook freepick_web_scraping.ipynb
```

---

## 🎯 Feature Highlights

### Auto Chat Features
- **PRIMARY Inbox Monitoring:** Bot chats with users in Instagram PRIMARY messages
- **Web Interface:** http://localhost:5000/chat
- **Standalone Mode:** `python3 Insta_chat/insta_chat.py`
- **Global Control:** Enable/disable all threads at once
- **Individual Control:** Toggle specific conversations
- **Auto-Start:** Configure in `.env` for startup automation
- **Smart AI:** Context-aware responses using OpenAI/Gemini
- **Organized Conversations:** All chats remain in PRIMARY folder for easy management

### Web Scraping
- **Freepik Integration:** Download images by keyword
- **Bulk Download:** Multiple images at once
- **Auto Organization:** Saves with CSV metadata
- **Direct Upload:** Use scraped images for Instagram posts

### Batch Processing
- **Smart Delays:** Avoid Instagram rate limits
- **Progress Tracking:** Real-time status updates
- **Error Handling:** Automatic retry on failures
- **History Logging:** Track all operations

---

## 🚦 Running Different Modes

| Mode | Command | Purpose |
|------|---------|---------|
| **Web UI (Full App)** | `python3 app.py` | Complete web interface with all features |
| **Independent Chat Bot** | `python3 Insta_chat/insta_chat.py` | Standalone DM auto-responder |
| **Chat Notebook** | `jupyter notebook chat_options.ipynb` | Test and experiment with chat features |
| **Scraper Notebook** | `jupyter notebook freepick_web_scraping.ipynb` | Test web scraping functionality |
| **Initial Login** | `python3 instagram_login.py` | First-time authentication (required) |

---

## 📊 Database Schema

The app uses SQLite with the following tables:

### UploadHistory
- `id` - Primary key
- `filename` - Uploaded filename
- `caption` - Post caption
- `media_type` - Single/Carousel/Batch
- `status` - Success/Failed
- `timestamp` - Upload time
- `error_message` - Error details (if failed)

### AppLog
- `id` - Primary key
- `level` - Log level (INFO/ERROR/WARNING)
- `message` - Log message
- `timestamp` - Log time

---

## 🔒 Security Notes

⚠️ **Important Security Considerations:**

1. **Session File:**
   - `instagram_session/session.json` contains authentication tokens
   - Keep it secure and never commit to version control
   - Add to `.gitignore`

2. **API Keys:**
   - Never commit `.env` file with API keys
   - Use environment variables for production
   - Rotate keys regularly

3. **Instagram Account:**
   - Use app-specific passwords if available
   - Enable 2FA for additional security
   - Monitor login activity

4. **Rate Limits:**
   - Instagram has strict rate limits
   - Use batch delays (30-60 seconds recommended)
   - Avoid excessive API calls

5. **Production Deployment:**
   - Change SECRET_KEY in production
   - Use HTTPS
   - Set `FLASK_ENV=production`
   - Configure proper firewall rules

---

## 📚 Dependencies

### Core Dependencies
- **Flask** - Web framework
- **instagrapi** - Instagram private API
- **SQLAlchemy** - Database ORM
- **Pillow** - Image processing

### Scraping & Automation
- **Selenium** - Web scraping
- **webdriver-manager** - Browser driver management
- **pandas** - Data handling

### AI & NLP
- **openai** - OpenAI GPT integration
- **google-generativeai** - Google Gemini AI
- **nltk** - Natural language processing

### Utilities
- **python-dotenv** - Environment variables
- **requests** - HTTP library
- **Werkzeug** - WSGI utilities

---

## 🤝 Contributing

Contributions are welcome! Here's how you can help:

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test thoroughly
5. Submit a pull request

---

## 📄 License

This project is for educational purposes. Make sure to comply with:
- Instagram's Terms of Service
- Freepik's Terms of Use
- OpenAI & Google API Terms
- Local data protection laws

---

## ⚠️ Disclaimer

- This tool is for educational purposes only
- Use responsibly and respect Instagram's terms of service
- Excessive automation may lead to account restrictions
- The developers are not responsible for any misuse
- Always use appropriate delays between actions
- Monitor your account activity regularly

---

## 📞 Support & Help

### Common Questions

**Q: Do I need AI API keys to use the app?**
A: No, AI keys are only needed for the Auto Chat feature. All other features work without them.

**Q: Where do the bot conversations appear on Instagram?**
A: The bot monitors and responds to messages in your **Instagram PRIMARY inbox**. All conversations with users will appear in your PRIMARY folder, making it easy to manage and track important conversations.

**Q: Can I run multiple instances?**
A: Not recommended. Instagram may flag multiple simultaneous logins.

**Q: How often should I post?**
A: Follow Instagram's best practices: 1-3 posts per day with proper delays.

**Q: What image formats are supported?**
A: JPG, JPEG, and PNG. Images are auto-resized for Instagram requirements.

**Q: Can I schedule posts?**
A: Currently, no scheduling feature. Posts are immediate or batched with delays.

**Q: Is this safe for my Instagram account?**
A: Use responsibly with appropriate delays. Excessive automation can trigger Instagram's spam detection.

---

## 🔧 Advanced Configuration

### Custom Delays
Edit `config/config.py`:
```python
BATCH_UPLOAD_DELAY = 60  # seconds between batch uploads
CAROUSEL_DELAY = 30       # seconds between carousel items
```

### Caption Settings
```python
MAX_HASHTAGS = 25        # maximum hashtags per post
MIN_CAPTION_LENGTH = 10  # minimum caption length
```

### Chat Settings
```python
CHECK_INTERVAL = 5       # seconds between DM checks
MAX_CONTEXT_MESSAGES = 14  # conversation context length
```

---

## 🎓 Learning Resources

- **Instagram API:** https://github.com/adw0rd/instagrapi
- **Flask Documentation:** https://flask.palletsprojects.com/
- **OpenAI API:** https://platform.openai.com/docs
- **Google Gemini:** https://ai.google.dev/docs
- **Selenium:** https://selenium-python.readthedocs.io/

---

## 🔄 Version History

### Current Version: 2.0
- ✅ AI Auto Chat integration
- ✅ Standalone chat bot
- ✅ Freepik web scraping
- ✅ Batch upload improvements
- ✅ Enhanced error handling
- ✅ Jupyter notebook support
- ✅ Comprehensive documentation

---

## ✨ Future Enhancements

- [ ] Post scheduling system
- [ ] Instagram Stories support
- [ ] Reel upload functionality
- [ ] Analytics dashboard
- [ ] Multi-account support
- [ ] Custom AI training
- [ ] Mobile responsive improvements
- [ ] Docker containerization

---

**Made with ❤️ for Instagram automation enthusiasts**

For questions, issues, or feature requests, please open an issue in the repository.

---

**Last Updated:** November 2025