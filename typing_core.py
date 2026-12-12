"""Core logic: sentences, timing, scoring and saving. No web code lives here."""
import csv
import random
import time
import uuid
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path
from threading import Lock

BASE = Path(__file__).parent
SENTENCES_FILE = BASE / "sentences.txt"
ATTEMPTS_FILE = BASE / "attempts.csv"
LEVELS = ("easy", "medium", "hard")
MIN_ACCURACY = 80  # lower accuracy cannot set a best score
FIELDS = ["date", "level", "wpm", "accuracy", "seconds", "mistakes"]

_rounds = {}  # round id -> {"text", "level", "start"}
_lock = Lock()


def load_sentences():
    """Read sentences.txt into {level: [sentence, ...]}."""
    data = {level: [] for level in LEVELS}
    for line in SENTENCES_FILE.read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("#") or "|" not in line:
            continue
        level, text = line.split("|", 1)
        level, text = level.strip().lower(), text.strip()
        if level in data and text:
            data[level].append(text)
    return data


def new_round(level="easy", previous="", repeat=""):
    """Pick a random sentence (or repeat one when the user restarts)."""
    level = level if level in LEVELS else "easy"
    pool = load_sentences()[level]
    if not pool:
        raise ValueError(f"No '{level}' sentences found in sentences.txt")
    text = repeat if repeat in pool else random.choice([s for s in pool if s != previous] or pool)
    round_id = uuid.uuid4().hex
    with _lock:
        _rounds[round_id] = {"text": text, "level": level, "start": None}
        while len(_rounds) > 500:  # forget the oldest unfinished rounds
            _rounds.pop(next(iter(_rounds)))
    return {"id": round_id, "text": text, "level": level}


def start_round(round_id):
    """Start the clock (called on the first key press)."""
    with _lock:
        current = _rounds.get(round_id)
        if current is None:
            return False
        if current["start"] is None:
            current["start"] = time.perf_counter()
        return True


def calculate(target, typed, seconds):
    """WPM = (correct characters / 5) / minutes. Accuracy = correct / length."""
    blocks = SequenceMatcher(None, target, typed, autojunk=False).get_matching_blocks()
    correct = sum(block.size for block in blocks)
    length = max(len(target), len(typed), 1)
    minutes = max(seconds, 0.1) / 60
    return {
        "wpm": round((correct / 5) / minutes, 1),
        "accuracy": round(correct / length * 100, 1),
        "seconds": round(seconds, 2),
        "mistakes": length - correct,
    }


def finish_round(round_id, typed):
    """Stop the clock, score the attempt and save it."""
    end = time.perf_counter()
    with _lock:
        current = _rounds.get(round_id)
        if current is None or current["start"] is None or not typed.strip():
            return None
        del _rounds[round_id]
    result = calculate(current["text"], typed, end - current["start"])
    previous_best = best_wpm(load_attempts())
    row = {"date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
           "level": current["level"], **result}
    save_attempt(row)
    row["new_best"] = row["accuracy"] >= MIN_ACCURACY and row["wpm"] > previous_best
    return row


def save_attempt(row):
    with _lock:
        is_new = not ATTEMPTS_FILE.exists() or ATTEMPTS_FILE.stat().st_size == 0
        with ATTEMPTS_FILE.open("a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDS)
            if is_new:
                writer.writeheader()
            writer.writerow({key: row[key] for key in FIELDS})


def load_attempts():
    if not ATTEMPTS_FILE.exists():
        return []
    attempts = []
    with ATTEMPTS_FILE.open(newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            try:
                attempts.append({
                    "date": row["date"], "level": row["level"],
                    "wpm": float(row["wpm"]), "accuracy": float(row["accuracy"]),
                    "seconds": float(row["seconds"]), "mistakes": int(row["mistakes"]),
                })
            except (KeyError, TypeError, ValueError):
                continue  # skip damaged rows instead of crashing
    return attempts


def best_wpm(attempts):
    return max((a["wpm"] for a in attempts if a["accuracy"] >= MIN_ACCURACY), default=0)


def stats():
    attempts = load_attempts()
    count = len(attempts)
    return {
        "attempts": attempts[-50:],
        "count": count,
        "best": best_wpm(attempts),
        "average": round(sum(a["wpm"] for a in attempts) / count, 1) if count else 0,
        "accuracy": round(sum(a["accuracy"] for a in attempts) / count, 1) if count else 0,
    }


def clear_attempts():
    with _lock:
        ATTEMPTS_FILE.unlink(missing_ok=True)
