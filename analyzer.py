import os

import joblib

from rules import check_post

MODEL_PATH = os.path.join(os.path.dirname(__file__), "model.joblib")
model = joblib.load(MODEL_PATH) if os.path.exists(MODEL_PATH) else None


def analyze(text):
    findings = check_post(text)

    # ML result (the model learned from full posts, so very short text is skipped)
    suspicious = False
    if model is None:
        ml_result = "Not available (model file missing)"
    elif len(text.split()) < 30:
        ml_result = "Not used (text has fewer than 30 words)"
    else:
        suspicious = bool(model.predict([text])[0] == 1)
        ml_result = "Suspicious pattern" if suspicious else "No suspicious pattern detected"

    # Final risk is decided by fixed rules
    has_high = any(item["level"] == "high" for item in findings)
    if has_high or (suspicious and findings):
        risk = "High Risk"
    elif suspicious or findings:
        risk = "Medium Risk"
    elif model is None or ml_result.startswith("Not used"):
        risk = "Not enough information"
    else:
        risk = "Low Risk"

    return {"risk": risk, "ml": ml_result, "findings": findings}