"""Short, local wake-phrase recognition using the installed Vosk model."""
import re

# Alternate spellings reflect the same pronunciation in the English recognizer.
PHRASES = ("hey nexora", "hey next aura", "hey necks aura", "hey next or a")


def matches(text):
    return " ".join(re.findall(r"[a-z]+", text.lower())) in PHRASES
