from django.contrib import messages
from django.contrib.auth import logout
from django.shortcuts import redirect


class SuspendedUserMiddleware:
    """Immediately end the session of an account that an admin suspended (BR-04).

    Without this a suspended user who is already logged in could keep using the site.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated and (user.is_suspended or not user.is_active):
            logout(request)
            messages.error(request, "Your account has been suspended. Please contact an administrator.")
            return redirect("accounts:login")
        return self.get_response(request)
