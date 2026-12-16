from rest_framework.exceptions import ValidationError, PermissionDenied

DNE = "Do Not Engage"


def require_manual_change(previous, proposed, reason):
    if previous != proposed and DNE in (previous, proposed) and not reason:
        raise ValidationError({"detail": "Give a reason for changing Do Not Engage."})


def require_new_business(customer):
    """Call at execution for automated outreach, new opportunities and new work."""
    if customer.status == DNE or hasattr(customer, "retirement"):
        raise PermissionDenied("This customer is restricted. Existing obligations remain accessible.")
