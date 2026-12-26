# YouTube Video Summary

Flask app that summarises YouTube videos (basic or Gemini AI).

Render settings
- Build: `pip install -r requirements.txt`
- Start: `gunicorn app:app --timeout 300`
- Environment variables: `GEMINI_API_KEY` (optional: `APP_PASSWORD`, `DAILY_LIMIT`)
