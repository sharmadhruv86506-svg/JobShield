import re

RULES = [
    ("Payment requested", "high",
     r"\b(pay|deposit|send|transfer)\b.{0,60}\b(fee|fees|deposit|amount|money|rs\.?|inr)(?!\w)|\b(registration|security|processing|training|application)\s+(fee|fees|deposit|charges?)\b|(\b(pay|deposit|send|transfer)\b.{0,30}₹)"),
    ("OTP or bank details requested", "high",
     r"\b(share|send|enter|provide|tell|submit)\b.{0,60}\b(otp|upi pin|atm pin|cvv|password|bank (account )?details|card details)\b"),
    ("Chat-app only contact", "medium",
     r"\b(whatsapp|telegram)\b.{0,20}\bonly\b|\bonly\b.{0,20}\b(whatsapp|telegram)\b"),
    ("Pressure to act fast", "medium",
     r"\b(urgent(ly)?|hurry|limited (seats|slots)|act now|apply immediately|(closes|expires|ends) (today|tonight))\b"),
    ("Unusually easy offer", "medium",
     r"\b(guaranteed (job|income|selection)|no interview|earn\b.{0,30}\b(daily|per day)|work (only )?[12] hours?)\b"),
]

# Lines such as "No registration fee" are not warnings
SAFE_1 = r"\b(no|never|do not|don't|without)\b[^,;]{0,30}"
SAFE_2 = r"\b(pay|fee|fees|deposit|charges?|share|send|otp|money|amount)\b"
SAFE_3 = r"\bwill (not|never) (ask|charge)\b"
SAFE_4 = r"\bdoes not (ask|charge)\b"
SAFE = re.compile(SAFE_1 + SAFE_2 + "|" + SAFE_3 + "|" + SAFE_4, re.I)


def check_post(text):
    findings = []
    sentences = re.split(r"\n+|(?<=[.!?])\s+(?=[A-Z])", text)
    for name, level, pattern in RULES:
        for sentence in sentences:
            if level == "high" and SAFE.search(sentence):
                continue
            if re.search(pattern, sentence, re.I):
                findings.append({"name": name, "level": level, "line": sentence.strip()[:300]})
                break
    return findings