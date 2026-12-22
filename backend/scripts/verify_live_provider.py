"""Explicit, non-production provider probe. Never sends patient data or messages."""
import argparse
import os
import sys
from pathlib import Path
from urllib.parse import quote

import httpx

backend = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(backend / "src"))
os.chdir(backend)

from app.core.config import settings  # noqa: E402
from app.services.clinical_ai import (  # noqa: E402
    _build_prompt, _generate_gemini, _generate_groq, _validate_summary,
)
from app.services.otp_delivery import _twilio_request_auth  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=("gemini", "groq", "brevo", "twilio"), required=True)
    parser.add_argument("--live", action="store_true", help="Allow a real provider request")
    args = parser.parse_args()
    if not args.live or settings.app_env == "production":
        parser.error("Use --live with a development or test configuration only.")
    try:
        if args.provider in ("gemini", "groq"):
            key = settings.gemini_api_key if args.provider == "gemini" else settings.groq_api_key
            if not key or not key.get_secret_value().strip():
                raise ValueError("Provider key is not configured.")
            prompt = _build_prompt({
                "Chief Complaint": "Fictional test visit.",
                "Patient Symptoms": "No symptoms documented.",
                "Examination Findings": "No findings documented.",
                "Doctor's Assessment": "No diagnosis documented.",
                "Treatment Plan": "No treatment documented.",
                "Follow-up Recommendations": "No follow-up documented.",
            })
            generate = _generate_gemini if args.provider == "gemini" else _generate_groq
            _validate_summary(generate(prompt))
        elif args.provider == "brevo":
            key = settings.brevo_api_key
            if not key or not key.get_secret_value().strip():
                raise ValueError("Provider key is not configured.")
            response = httpx.get("https://api.brevo.com/v3/account",
                                 headers={"api-key": key.get_secret_value()}, timeout=10)
            response.raise_for_status()
        else:
            auth, sid = _twilio_request_auth()
            response = httpx.get(f"https://verify.twilio.com/v2/Services/{quote(sid, safe='')}",
                                 auth=auth, timeout=10)
            response.raise_for_status()
    except Exception as exc:
        # Provider response bodies and exception strings can contain sensitive data.
        status = getattr(getattr(exc, "response", None), "status_code", None)
        print(f"{args.provider}: FAILED ({type(exc).__name__}" + (f", HTTP {status}" if status else "") + ")")
        return 1
    print(f"{args.provider}: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
