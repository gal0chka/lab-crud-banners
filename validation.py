from database import BANNER_FIELDS


MAX_SQLITE_INTEGER = 2**63 - 1
TEXT_LIMITS = {"title": 200, "product_name": 100}
REQUIRED_FIELDS = ("title", "product_name", "price_kopecks")
DEFAULTS = {"discount_percent": None, "is_active": True}


class ValidationError(ValueError):
    def __init__(self, details: list[str]):
        super().__init__("Validation failed")
        self.details = details


def validate_banner(payload, *, partial: bool = False) -> dict:
    if not isinstance(payload, dict):
        raise ValidationError(["Передайте данные баннера в виде JSON-объекта."])

    errors = [f"Неизвестное поле: {field}." for field in payload if field not in BANNER_FIELDS]
    if partial:
        values = {}
        if not payload:
            errors.append("Укажите хотя бы одно поле для изменения.")
    else:
        values = DEFAULTS.copy()
        errors.extend(
            f"Поле {field} обязательно для заполнения."
            for field in REQUIRED_FIELDS
            if field not in payload
        )

    for field in BANNER_FIELDS:
        if field in payload:
            try:
                values[field] = validate_field(field, payload[field])
            except ValueError as error:
                errors.append(str(error))

    if errors:
        raise ValidationError(errors)
    return values


def validate_field(field: str, value):
    if field in TEXT_LIMITS:
        if not isinstance(value, str):
            raise ValueError(f"Поле {field} должно быть строкой.")
        value = value.strip()
        limit = TEXT_LIMITS[field]
        if not 1 <= len(value) <= limit:
            raise ValueError(f"Поле {field} должно содержать от 1 до {limit} символов.")
        try:
            value.encode("utf-8")
        except UnicodeEncodeError:
            raise ValueError(f"Поле {field} содержит недопустимые символы.") from None
        if "\x00" in value:
            raise ValueError(f"Поле {field} содержит недопустимые символы.")
        return value

    if field == "price_kopecks":
        if type(value) is not int or not 0 <= value <= MAX_SQLITE_INTEGER:
            raise ValueError("Цена должна быть неотрицательным целым числом копеек в диапазоне SQLite.")
    elif field == "discount_percent":
        if value is None:
            return None
        if type(value) is not int or not 0 <= value <= 100:
            raise ValueError("Скидка должна быть целым числом от 0 до 100 или null.")
        return value or None
    elif type(value) is not bool:
        raise ValueError("Активность баннера должна иметь значение true или false.")
    return value
