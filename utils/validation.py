from typing import Tuple


def validate_field_value(value: str, field_type: str, field_label: str) -> Tuple[bool, str]:
    if field_type == "number":
        try:
            num = float(value.strip())
            if num < 0:
                return False, f"**{field_label}** must be a positive number."
        except ValueError:
            return False, f"**{field_label}** must be a valid number."

    if len(value) > 1024:
        return False, f"**{field_label}** is too long (max 1024 characters)."

    return True, ""


def sanitize_value(value: str, field_type: str) -> str:
    trimmed = value.strip()
    if field_type == "number":
        try:
            return str(float(trimmed))
        except ValueError:
            return trimmed
    return trimmed
