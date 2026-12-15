from fastapi import HTTPException, status


def field_validator(required_fields, attrs):
    """
    Validates the presence and validity of required fields.

    Args:
        required_fields (list): List of required field names.
        attrs (dict): Dictionary of field values to validate.

    Returns:
        dict: Validated field values.

    Raises:
        HTTPException: If fields are missing or contain `None` values.
    """
    if not isinstance(attrs, dict):
        return attrs

    missing = [field for field in required_fields if field not in attrs]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "Missing required fields",
                "details": [
                    {"field": field, "message": f"{field} is required"}
                    for field in missing
                ],
            },
        )

    for field in required_fields:
        value = attrs.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "message": "Invalid field value",
                    "details": [
                        {"field": field, "message": f"{field} must not be empty"}
                    ],
                },
            )

    return attrs
