# Typing Speed Test (PY-077, Batch B-28)

## Run
    pip install -r requirements.txt
    python app.py
Then open http://localhost:5001  (stop with Ctrl+C). Needs Python 3.10 or newer.

## Files
- app.py          FastHTML page and routes
- typing_core.py  sentences, timing (time module), scoring, saving
- script.js       buttons, live highlighting, progress chart
- style.css       design, dark and light themes
- sentences.txt   sentences, one per line as level|sentence
- attempts.csv    created automatically after your first test

## Scoring
- WPM = (correct characters / 5) / minutes
- Accuracy = correct characters / the longer of sentence and typed text
- The best score only counts attempts with at least 80% accuracy
- Correct characters are matched with difflib, so one skipped letter does not
  mark the rest of the sentence wrong in the final score. The live colouring
  is position by position, so it can look stricter while you type.
