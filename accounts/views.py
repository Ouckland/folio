from django.shortcuts import redirect, render

# Create your views here.
from django.shortcuts import render
from django.urls import reverse
from allauth.socialaccount.providers.google.provider import GoogleProvider


def login_view(request):
    if request.user.is_authenticated:
        return redirect('libraries:dashboard')
    return render(request, 'accounts/login.html')
