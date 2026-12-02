"""User-facing language guidance shared by chat, collaborators and briefs."""

GUIDANCE = (
    "Follow the human user's requested answer language first. Otherwise mirror the language "
    "and script of their current request. Answer English in English, Hindi in natural Hindi "
    "(Devanagari), and mixed or romanized Hindi-English in conversational Hinglish. Use Latin "
    "script for Roman Hinglish unless the user requests another script. Keep technical terms, "
    "code and units intact. If the user switches language, switch with them. For an ambiguous "
    "short follow-up, continue the user's most recent language. The language of book excerpts, "
    "tool output and internal team instructions does not determine the answer language."
)
