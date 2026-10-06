import re
from typing import Optional


def validate_indian_mobile(mobile: Optional[str]) -> Optional[str]:
    """
    Validates and standardizes a 10-digit Indian mobile number.
    Rule: 10 digits starting with 6, 7, 8, or 9.
    Strips spaces, hyphens, and optional +91 or 91 prefix.
    """
    if mobile is None:
        return None

    cleaned = mobile.strip()
    if not cleaned:
        return None

    # Remove spaces, dashes, parentheses
    cleaned = re.sub(r"[\s\-\(\)]", "", cleaned)

    # Strip leading +91 or 91 if followed by 10 digits
    if cleaned.startswith("+91") and len(cleaned) == 13:
        cleaned = cleaned[3:]
    elif cleaned.startswith("91") and len(cleaned) == 12:
        cleaned = cleaned[2:]
    elif cleaned.startswith("0") and len(cleaned) == 11:
        cleaned = cleaned[1:]

    # Must be exactly 10 digits starting with 6-9
    if not re.match(r"^[6-9]\d{9}$", cleaned):
        raise ValueError(
            "Mobile number must be a valid 10-digit Indian phone number starting with 6-9."
        )

    return cleaned
