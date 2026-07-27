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
    if not all(field in attrs for field in required_fields):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "Missing fields",
                "expected_fields": required_fields,
            },
        )

    for field in required_fields:
        value = attrs.get(field)
        if value is None or not value.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "message": "None values",
                    "expected_fields": "None values are not allowed for fields",
                },
            )
        attrs[field] = value.strip()

    return attrs
