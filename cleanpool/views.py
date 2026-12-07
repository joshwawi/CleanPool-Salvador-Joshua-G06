from django.shortcuts import render


def csrf_failure(request, reason=""):
    """Friendly page instead of Django's technical CSRF error."""
    return render(request, "403_csrf.html", status=403)
