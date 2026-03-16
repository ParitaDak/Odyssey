# QuickNotes – Notes Saving Site

A Flask-based notes app with a warm paper-and-ink theme. Create, edit, and delete notes that are saved to a SQLite database.

## Setup

1. Create a virtual environment (recommended):

   ```bash
   python3 -m venv venv
   source venv/bin/activate   # On Windows: venv\Scripts\activate
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Run the app:

   ```bash
   python app.py
   ```

4. Open [http://127.0.0.1:5000](http://127.0.0.1:5000) in your browser.

## Features

- Add notes with title and content
- Edit existing notes
- Delete notes with confirmation
- Notes stored in SQLite (`notes.db`)
- Warm, responsive theme
