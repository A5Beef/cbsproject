from django.http import HttpResponseForbidden
from django.shortcuts import render, redirect, get_object_or_404
from .models import Message, Thread, Post
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.views import LoginView
from django.contrib import messages
from django.core.cache import cache
from django.db.models import Q
from django.db import connection
from django.conf import settings
from .encryption import encrypt_message, get_message_content
import logging

security_logger = logging.getLogger("security")


def home(request):
    threads = Thread.objects.all().order_by("-created_at")

    return render(request, "board/home.html", {
        "threads": threads
    })

def register(request):
    if request.method == "POST":
        form = UserCreationForm(request.POST)

        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("home")
    else:
        form = UserCreationForm()

    return render(request, "board/register.html", {
        "form": form
    })

@login_required
def create_thread(request):
    if request.method == "POST":
        title = request.POST.get("title")

        if title:
            thread = Thread.objects.create(
                title=title,
                author=request.user
            )
            return redirect("thread_detail", thread_id=thread.id)

    return render(request, "board/create_thread.html")

def thread_detail(request, thread_id):
    thread = get_object_or_404(Thread, id=thread_id)

    return render(request, "board/thread_detail.html", {
        "thread": thread
    })

@login_required
def create_reply(request, thread_id):
    thread = get_object_or_404(Thread, id=thread_id)

    if request.method == "POST":
        content = request.POST.get("content")

        if content:
            Post.objects.create(
                thread=thread,
                author=request.user,
                content=content
            )
            
    return redirect("thread_detail", thread_id=thread.id)

@login_required
def edit_post(request, thread_id, post_id):
    thread = get_object_or_404(Thread, id=thread_id)
    post = get_object_or_404(
        Post,
        id=post_id,
        thread=thread,
        )

    #A01 - Broken Access Control
    if settings.VULNERABLE_ACCESS_CONTROL:
        # Vulnerable, no ownership check.
        pass
    else:
        # Secure, only post author can edit post
        if post.author != request.user:

            #A09 - Logging
            if settings.VULNERABLE_LOGGING:
                #Vulnerable, unauthorized access attempts are not logged
                pass
            else:
                #Secure, records unauthorized access attempts
                security_logger.warning(
                    "User %s attempted to edit post %d by another user in thread %d",
                    request.user.username,
                    post.id,
                    thread.id
                )

            return HttpResponseForbidden("You are not allowed to edit this post.")
    
    if request.method == "POST":
        content = request.POST.get("content")

        if content:
            post.content = content
            post.save()
            return redirect("thread_detail", thread_id=thread.id)

    return render(request, "board/edit_post.html", {
        "thread": thread,
        "post": post
    })

@login_required
def delete_post(request, thread_id, post_id):
    thread = get_object_or_404(Thread, id=thread_id)
    post = get_object_or_404(
        Post,
        id=post_id,
        thread=thread,
        )
 
    #A01 - Broken Access Control
    if settings.VULNERABLE_ACCESS_CONTROL:
        # Vulnerable, no ownership check.
        pass
    else:
        # Secure, only post author can delete post
        if post.author != request.user:

            #A09 - Logging
            if settings.VULNERABLE_LOGGING:
                #Vulnerable, unauthorized access attempts are not logged
                pass
            else:
                #Secure, records unauthorized access attempts
                security_logger.warning(
                    "User %s attempted to delete post %d by another user in thread %d",
                    request.user.username,
                    post.id,
                    thread.id
                )

            return HttpResponseForbidden("You are not allowed to delete this post.")

    if request.method == "POST":
        post.delete()
        return redirect("thread_detail", thread_id=thread.id)

    return render(request, "board/delete_post.html", {
        "thread": thread,
        "post": post
    })

@login_required
def inbox(request):
    messages = Message.objects.filter(recipient=request.user).order_by("-created_at")

    for message in messages:
        message.decrypted_content = get_message_content(message)

    return render(request, "board/inbox.html", {
        "messages": messages
    })

@login_required
def sent_messages(request):
    messages = Message.objects.filter(sender=request.user).order_by("-created_at")

    for message in messages:
        message.decrypted_content = get_message_content(message)

    return render(request, "board/sent_messages.html", {
        "messages": messages
    })

@login_required
def send_message(request):
    if request.method == "POST":
        recipient_id = request.POST.get("recipient")
        content = request.POST.get("content")

        if recipient_id and content:
            recipient = get_object_or_404(User, id=recipient_id)

            #A02 - Cryptographic Failures
            if settings.VULNERABLE_ENCRYPTION:
                #Vulnerable, messages are stored in plaintext
                pass
            else:
                #Secure, messages are encrypted before storage
                content = encrypt_message(content)

            Message.objects.create(
                sender=request.user,
                recipient=recipient,
                content=content,
                is_encrypted=not settings.VULNERABLE_ENCRYPTION
            )

            return redirect("sent_messages")

    users = User.objects.exclude(id=request.user.id)

    return render(request, "board/send_message.html", {
        "users": users
    })

@login_required
def message_detail(request, message_id):
    message = get_object_or_404(
        Message.objects.filter(
        Q(sender=request.user) | Q(recipient=request.user)
        ),
        id=message_id
    )

    message.decrypted_content = get_message_content(message)

    conversation_partner = (
        message.recipient
        if message.sender == request.user
        else message.sender
    )
    conversation = Message.objects.filter(
        Q(sender=request.user, recipient=conversation_partner)
        | Q(sender=conversation_partner, recipient=request.user)
    ).order_by("created_at")

    for conversation_message in conversation:
        conversation_message.decrypted_content = get_message_content(
            conversation_message
        )


    return render(request, "board/message_detail.html", {
        "message": message,
        "conversation": conversation,
        "conversation_partner": conversation_partner
    })

def search_threads(request):
    search_query = request.GET.get("q", "")
    threads = Thread.objects.none()

    if search_query:
        if settings.VULNERABLE_SEARCH:
            # Vulnerable implementation: SQL injection
            sql = (
                "SELECT * FROM board_thread " 
                "WHERE title LIKE '%" + search_query + "%'"
            )

            with connection.cursor() as cursor:
                cursor.execute(sql)
                thread_ids = [row[0] for row in cursor.fetchall()]
            
            threads = Thread.objects.filter(id__in=thread_ids)

        else:
            # Secure implementation: Django ORM
            threads = Thread.objects.filter(title__icontains=search_query)
            

    return render(request, "board/search.html", {
        "threads": threads,
        "query": search_query
    })


class CustomLoginView(LoginView):

    def form_valid(self, form):
        username = form.cleaned_data.get("username")
        cache.delete(f"login_attempts_{username}")
        return super().form_valid(form)

    def form_invalid(self, form):
        username = self.request.POST.get("username", "")

        # A07: Authentication failure
        if not settings.VULNERABLE_AUTH:
            # Secure implementation: Rate limiting
            cache_key = f"login_attempts_{username}"
            attempts = cache.get(cache_key, 0) + 1
            cache.set(cache_key, attempts, timeout=300)

            # Secure, counts failed login attempts, caps at 5. 5 min cooldown
            if attempts >= 5:
                messages.error(
                    self.request,
                    "Too many failed login attempts. Try again in 5 minutes."
                )

        # A09: Security logging failure
        if settings.VULNERABLE_LOGGING:
            # Vulnerable, failed login attempts are not logged
            pass
        else:
            # Secure, records failed login attempts
            security_logger.warning(
                "Failed login attempt for username: %s", username
            )

        return super().form_invalid(form)

    def post(self, request, *args, **kwargs):
        if not settings.VULNERABLE_AUTH:
            username = request.POST.get("username", "")
            attempts = cache.get(f"login_attempts_{username}", 0)

            if attempts >= 5:
                messages.error(
                    request,
                    "Too many failed login attempts. Try again in 5 minutes."
                )
                return self.render_to_response(self.get_context_data())

        return super().post(request, *args, **kwargs)