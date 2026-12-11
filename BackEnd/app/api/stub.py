from fastapi import HTTPException, status


def not_implemented(ticket: str) -> HTTPException:
    """Raise from stub endpoints until the linked Jira ticket is done."""
    return HTTPException(status.HTTP_501_NOT_IMPLEMENTED, f"Not implemented yet ({ticket})")
