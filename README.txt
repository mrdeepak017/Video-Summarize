YOUTUBE VIDEO SUMMARY PROJECT

Files
  youtube_summary.py     Basic summary (picks sentences). No API key.
  youtube_ai_summary.py  AI summary (writes new sentences). Needs a free Gemini key.
  requirements.txt       Libraries needed.

Setup
  1. Install Python from python.org
  2. Extract this zip file.
  3. Open Command Prompt in the extracted folder.
  4. pip install -r requirements.txt

Run basic version
  python youtube_summary.py

Run AI version
  1. Get a key: https://aistudio.google.com/apikey
  2. Open api_key.txt, replace PASTE_YOUR_KEY_HERE with your key, save.
     Do not share api_key.txt or include it when you submit the project.
  3. python youtube_ai_summary.py

Notes
  - The video must have English captions.
  - Never share your API key.
  - Free tier: Google can use what you send to improve its products.
  - AI can make mistakes. Check important points with the video.
