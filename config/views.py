from django.shortcuts import render


def home(request):
    return render(request, 'marketing/home.html')


def how_it_works(request):
    return render(request, 'marketing/how_it_works.html')


def about(request):
    return render(request, 'marketing/about.html')
