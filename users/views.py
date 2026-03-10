# users/views.py
from django.views import View
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.http import HttpResponse
from django.contrib import messages
from django.utils import timezone
from datetime import timedelta
from .models import LoginAttempt
from users.services import write_audit_log


class LoginView(View):
    template_name = "users/login.html"

    def get(self, request):
        if request.user.is_authenticated:
            return redirect("dashboard")
        return render(request, self.template_name)

    def post(self, request):
        username = request.POST.get("username")
        password = request.POST.get("password")
        ip = request.META.get("REMOTE_ADDR")

        # login attempt limit
        window_time = timezone.now() - timedelta(minutes=10)
        attempts = LoginAttempt.objects.filter(
            username=username, ip_address=ip, created_at__gte=window_time
        ).count()
        if attempts >= 5:
            context = {"error": "Too many attempts. Wait 10 minutes."}
            return render(request, "users/partials/login_form.html", context)

        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            request.session.set_expiry(900)  # 15 min timeout
            write_audit_log(user, "LOGIN", f"User logged in from {ip}")

            # HTMX uchun JS redirect
            if request.headers.get("HX-Request"):
                return HttpResponse('<script>window.location.href="/dashboard/"</script>')

            return redirect("dashboard")

        # save failed attempt
        LoginAttempt.objects.create(username=username, ip_address=ip)
        context = {"error": "Invalid username or password."}
        return render(request, "users/partials/login_form.html", context)

class LogoutView(View):
    def get(self, request):
        logout(request)
        return redirect("login")