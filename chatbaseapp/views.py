from django.http import (HttpResponse, JsonResponse)
from django.shortcuts import render
from django.contrib.auth import logout, login, authenticate
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from .models import (Document, User, Billing, Product, Chat, Verification)
import os
from datetime import datetime
from django.conf import settings
from dotenv import load_dotenv
import json
import datetime
import shutil
import json
import stripe
import jwt

from .utils import *

load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
GOOGLE_CLIENT_ID = os.getenv('GOOGLE_CLIENT_ID')
PORKBUN_USERNAME = os.getenv("PORKBUN_USERNAME")
PORKBUN_PASSWORD = os.getenv('PORKBUN_PASSWORD')
EMAIL_ADDRESS = os.getenv('EMAIL_ADDRESS')


# Log in.
def login_view(request):
    error_message = ""
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')
        user = authenticate(username=email, password=password)
        print(user)
        if user:
            login(request, user)
            # replace home with your app's home page url
            url = request.POST.get('redirect')
            return redirect(url if url else '/', {'username': email})
        else:
            error_message = "Invalid email or password"
            return render(request, 'auth-login-cover.html', {'error':error_message})
    next_url = request.GET.get('next')
    redirect_url = next_url if next_url else '/'
    return render(request, 'auth-login-cover.html', {'redirect':redirect_url, 'google_client_id': GOOGLE_CLIENT_ID})


# Register.
def register_view(request):
    error_message = ""
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')
        # Check if username already exists
        if User.objects.filter(email=email).exists():
            return render(request, 'auth-register-cover.html', {"error": "Email already exists"})
        # send confirm mail
        token = generate_jwt_token(email, password)
        send_verify_mail(email, token)
        verification = Verification(email = email, password= password)
        verification.save()

        message = f"Account activation link sent to your email address: {email} <br>Please follow the link inside to continue."
        
        return render(request, 'verify.html', {'message': message, 'verification_id':verification.id})
    return render(request, 'auth-register-cover.html', {'api': OPENAI_API_KEY})


# verify email
def verify_email(request, token):
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=['HS256'])
        email = payload['email']
        password = payload['password']
        user = None
        if not User.objects.filter(email=email).exists():
            user = User.objects.create_user(username=email, email=email, password=password)
            # Additional steps if needed
            first_name = request.POST.get('first_name')
            last_name = request.POST.get('last_name')
            user.first_name = first_name if first_name else ''
            user.last_name = last_name if last_name else ''

            # Save the user object
            user.save()
        else:
            user = User.objects.get(email=email)
        login(request, user)
        return redirect('/pricing')
    except jwt.ExpiredSignatureError:
        message = 'Your verification link is expiered. Please sign up again'
        return render(request, 'verify.html', {'message': message})
    except jwt.InvalidTokenError:
        # Handle invalid token
        message = 'Your verification link is invalid. Please sign up again'
        return render(request, 'verify.html', {'message': message})
    

# Google Login.
def google_login(request):
    if request.method == 'POST':
        body = json.loads(request.body.decode())
        email = body.get('email')
        # Check if username already exists
        user = None
        to = '/documents'
        if User.objects.filter(email=email).exists():
            user = User.objects.get(email=email)
        else:
            # Create a new user instance
            user = User.objects.create_user(username=email, email=email, password=email)
            # Additional steps if needed
            first_name = request.POST.get('first_name')
            last_name = request.POST.get('last_name')
            user.first_name = first_name if first_name else ''
            user.last_name = last_name if last_name else ''

            # Save the user object
            user.save()
            to = 'pricing'
        login(request, user)
        return JsonResponse({'success': 'Google login successeed', 'to':to}, status=200)
    return JsonResponse({'error': 'Invalid request.'}, status=400)


# Log out
def log_out(request):
    logout(request)
    return redirect('/')


# index page
def index(request):
    # print('promotion', get_promotion_code())
    return render(request, 'index.html')



# chat page
@login_required
def chat_page(request):
    initial_question = '''
        create only 3 questions I can ask you to help me to know summary, purpose and information of this pdf. do numbering questions e.g. 1.xxx, 2.yyy. 
        I don't need any other answers.
    '''
    questions: str = get_answer(initial_question, request.user.id, save=False)
    chat_history_path = os.path.join(settings.MEDIA_ROOT, str(request.user.id), 'history.json')
    chats = []
    if os.path.exists(chat_history_path):
        with open(chat_history_path) as json_file:
        # Read the JSON data from the file
            chats = json.load(json_file)
    for chat in chats:
        chat['answer'] = chat['answer'].replace('\n', '<br>')
        chat['sent'] = datetime.datetime.fromisoformat(chat['sent'])
        chat['received'] = datetime.datetime.fromisoformat(chat['received'])
    return render(request, 'app-chat.html', {'chats':chats, 'questions':questions.split('<br>')})


# handle chat
def chat(request):
    question = request.POST.get('question')
    response = get_answer(question, request.user.id)
    return HttpResponse(response)


# delete all chat history
@login_required
def delete_history(request):
    chat_history_path = os.path.join(settings.MEDIA_ROOT, str(request.user.id), 'history.json')
    if os.path.exists(chat_history_path):
        os.remove(chat_history_path)

    return JsonResponse({"message":"Success"})
  