from app.core.exceptions import ValidationAppError


def validate_positive(value: float, field_name: str) -> float:
    if value <= 0:
        raise ValidationAppError(f"{field_name} must be greater than zero")
    return value


def validate_non_negative(value: float, field_name: str) -> float:
    if value < 0:
        raise ValidationAppError(f"{field_name} must not be negative")
    return value
