# Diet & Calorie Planner (NutriTrack)

A runnable local full-stack student project. It uses Python's standard library and SQLite, so no pip installation is required.

## Run on macOS / Windows / Linux
1. Install Python 3.9 or newer.
2. Unzip the project folder.
3. Open Terminal in the `diet_calorie_planner` folder.
4. Run: `python3 server.py` (Windows: `py server.py`)
5. Open http://127.0.0.1:8000 in a browser.
6. Create an account. Your database is created automatically in `diet_planner.db`.

Stop the server with Ctrl+C. Keep the server running while using the website.

## Features
- Account registration/login (PBKDF2 password hashing; demo in-memory sessions)
- Profile setup and Mifflin–St Jeor BMR / activity-adjusted TDEE estimate
- Goal-based calorie estimate (illustrative 15% deficit / 10% surplus)
- Food search from a seeded sample nutrition database
- Portion-based macro/calorie calculations and meal logging
- Custom food creation, delete log entries, daily dashboard and 7-day view
- SQLite persistence

## Important notes
- This is an educational prototype, not a clinical nutrition product.
- Nutrition values are approximate sample values per 100 g and should be verified before real-world use.
- The weekly chart shows logged food intake, not weight change.
- Sessions are held in server memory and expire when the server stops. For production, use HTTPS, secure persistent sessions, CSRF protection, rate limiting, robust validation, backups, and a maintained authentication framework.
- The calorie goal is a general estimate. It does not account for pregnancy, illness, medications, eating-disorder risk, or clinician-directed diets. Do not use it as medical advice.
