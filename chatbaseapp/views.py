from django.http import (HttpResponse, JsonResponse)
from django.shortcuts import render
from django.contrib.auth import logout, login, authenticate
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from .models import (User, Verification)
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
        return redirect('/chatpage')
    except jwt.ExpiredSignatureError:
        message = 'Your verification link is expired. Please sign up again'
        return render(request, 'index.html', {'error': message, 'google_client_id': GOOGLE_CLIENT_ID})
    except jwt.InvalidTokenError:
        # Handle invalid token
        message = 'Your verification link is invalid. Please sign up again'
        return render(request, 'index.html', {'error': message, 'google_client_id': GOOGLE_CLIENT_ID})


# Google Login.
def google_login(request):
    if request.method == 'POST':
        body = json.loads(request.body.decode())
        email = body.get('email')
        # Check if username already exists
        user = None
        to = '/chatpage'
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
        login(request, user)
        return JsonResponse({'success': 'Google login succeeded', 'to': to}, status=200)
    return JsonResponse({'error': 'Invalid request.'}, status=400)


# Log out
def log_out(request):
    logout(request)
    return redirect('/')


# index page
def index(request):
    # print('promotion', get_promotion_code())
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')
        # Check if username already exists
        if User.objects.filter(email=email).exists():
            user = authenticate(username=email, password=password)
            print(user)
            if user:
                login(request, user)
                return redirect('/chatpage', {'username': email})
            else:
                error_message = "Invalid email or password"
                return render(request, 'index.html', {'error':error_message, 'google_client_id': GOOGLE_CLIENT_ID})
        # send confirm mail
        token = generate_jwt_token(email, password)
        sent = send_verify_mail(email, token)
        print('sent', sent)
        verification = Verification(email = email, password= password)
        verification.save()

        message = f"Account activation link sent to your email address: {email}. Please follow the link inside to continue."
        
        return render(request, 'index.html', {'info':message, 'google_client_id': GOOGLE_CLIENT_ID})
    return render(request, 'index.html', {'google_client_id': GOOGLE_CLIENT_ID})


# chat page
@login_required
def chat_page(request):
    initial_question = '''
        create only 3 questions I can ask you to help me to understand the the Residential Tenancy Act of British Columbia. 
        do numbering questions e.g. 1.xxx, 2.yyy. 
        I don't need any other answers.
    '''
    questions: str = get_answer(initial_question, request.user.id, save=False)
    chat_history_path = os.path.join(settings.MEDIA_ROOT, str(request.user.id), 'history.json')
    chats = []
    if os.path.exists(chat_history_path):
        with open(chat_history_path) as json_file:
        # Read the JSON data from the file
            chats = json.load(json_file)
    if not os.path.exists(os.path.join(settings.MEDIA_ROOT, str(request.user.id))):
        os.makedirs(os.path.join(settings.MEDIA_ROOT, str(request.user.id)))
    for chat in chats:
        # chat['answer'] = chat['answer'].replace('\n', '<br>')
        chat['answer'] = chat['answer']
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
  