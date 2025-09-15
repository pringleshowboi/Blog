from django.shortcuts import render
from django.http import JsonResponse, Http404
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.db.models import Sum
# Restframework
from rest_framework import status
from rest_framework.decorators import api_view, APIView
from rest_framework.response import Response
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.exceptions import ValidationError

from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from datetime import datetime

# Others
import json
import random

# Custom Imports
from api import serializer as api_serializer
from api import models as api_models

class MyTokenObtainPairView(TokenObtainPairView):
    serializer_class = api_serializer.MyTokenObtainPairSerializer

class RegisterView(generics.CreateAPIView):
    queryset = api_models.User.objects.all()
    permission_classes = (AllowAny,)
    serializer_class = api_serializer.UserSerializer

class ProfileView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = api_serializer.ProfileSerializer

    def get_object(self):
        return self.request.user.profile

def generate_numeric_otp(length=7):
    otp = ''.join([str(random.randint(0, 9)) for _ in range(length)])
    return otp

class PasswordEmailVerify(generics.CreateAPIView):
    permission_classes = (AllowAny,)
    serializer_class = api_serializer.UserSerializer

    def create(self, request, *args, **kwargs):
        try:
            email = request.data['email']
            user = api_models.User.objects.get(email=email)
        except (api_models.User.DoesNotExist, KeyError):
            return Response({"message": "User with this email does not exist."}, status=status.HTTP_400_BAD_REQUEST)

        token = default_token_generator.make_token(user)
        user.save()

        uidb64 = urlsafe_base64_encode(force_bytes(user.pk))
        link = f"http://localhost:5173/create-new-password?uidb64={uidb64}&token={token}"

        merge_data = {
            'link': link,
            'username': user.username,
        }
        subject = "Password Reset Request"
        text_body = render_to_string("email/password_reset.txt", merge_data)
        html_body = render_to_string("email/password_reset.html", merge_data)

        msg = EmailMultiAlternatives(
            subject=subject, from_email=settings.FROM_EMAIL,
            to=[user.email], body=text_body
        )
        msg.attach_alternative(html_body, "text/html")
        msg.send()

        return Response({"message": "Password reset email sent"}, status=status.HTTP_200_OK)

class PasswordChangeView(generics.CreateAPIView):
    permission_classes = (AllowAny,)
    serializer_class = api_serializer.UserSerializer

    def create(self, request, *args, **kwargs):
        payload = request.data
        uidb64 = payload.get('uidb64')
        token = payload.get('token')
        password = payload.get('password')

        try:
            uid = force_str(urlsafe_base64_decode(uidb64))
            user = api_models.User.objects.get(pk=uid)
        except (TypeError, ValueError, OverflowError, api_models.User.DoesNotExist):
            return Response({"message": "Invalid password reset link"}, status=status.HTTP_400_BAD_REQUEST)

        if not default_token_generator.check_token(user, token):
            return Response({"message": "Invalid or expired token"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            user.set_password(password)
            user.save()
            return Response({"message": "Password Changed Successfully"}, status=status.HTTP_201_CREATED)
        except ValidationError as e:
            return Response({"password": list(e.messages)}, status=status.HTTP_400_BAD_REQUEST)

class CategoryListAPIView(generics.ListAPIView):
    serializer_class = api_serializer.CategorySerializer
    permission_classes = [AllowAny]
    queryset = api_models.Category.objects.all()

class PostCategoryListAPIView(generics.ListAPIView):
    serializer_class = api_serializer.PostSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        category_slug = self.kwargs.get('category_slug')
        try:
            category = api_models.Category.objects.get(slug=category_slug)
            return api_models.Post.objects.filter(category=category, status="Active")
        except api_models.Category.DoesNotExist:
            return api_models.Post.objects.none()

class PostListAPIView(generics.ListAPIView):
    serializer_class = api_serializer.PostSerializer
    permission_classes = [AllowAny]
    queryset = api_models.Post.objects.filter(status="Active").order_by("-id")
    
class PostDetailAPIView(generics.RetrieveAPIView):
    serializer_class = api_serializer.PostSerializer
    permission_classes = [AllowAny]
    lookup_field = 'slug'
    queryset = api_models.Post.objects.filter(status="Active")

    def retrieve(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
        except Http404:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        
        instance.view += 1
        instance.save()
        serializer = self.get_serializer(instance)
        return Response(serializer.data)
        
class PostCommentAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'post_id': openapi.Schema(type=openapi.TYPE_INTEGER),
                'content': openapi.Schema(type=openapi.TYPE_STRING),
            }
        )
    )
    def post(self, request):
        post_id = request.data.get('post_id')
        content = request.data.get('content')
        user = request.user

        try:
            post = api_models.Post.objects.get(id=post_id)
        except api_models.Post.DoesNotExist:
            return Response({"message": "Post not found"}, status=status.HTTP_404_NOT_FOUND)

        api_models.Comment.objects.create(
            post=post,
            user=user,
            content=content,
        )

        return Response({"message": "Commented Sent"}, status=status.HTTP_201_CREATED)

class BookmarkPostAPIView(APIView):
    permission_classes = [IsAuthenticated]
    
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={'post_id': openapi.Schema(type=openapi.TYPE_INTEGER)}
        )
    )
    def post(self, request):
        user = request.user
        post_id = request.data.get('post_id')

        try:
            post = api_models.Post.objects.get(id=post_id)
        except api_models.Post.DoesNotExist:
            return Response({"message": "Post not found"}, status=status.HTTP_404_NOT_FOUND)

        bookmark = api_models.Bookmark.objects.filter(post=post, user=user).first()
        if bookmark:
            bookmark.delete()
            return Response({"message": "Post Un-Bookmarked"}, status=status.HTTP_200_OK)
        else:
            api_models.Bookmark.objects.create(
                user=user,
                post=post
            )
            return Response({"message": "Post Bookmarked"}, status=status.HTTP_201_CREATED)

class DashboardStats(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        user = self.request.user
        
        # 'likes' and 'total_likes' have been removed
        views = api_models.Post.objects.filter(user=user).aggregate(view=Sum("view"))['view'] or 0
        posts = api_models.Post.objects.filter(user=user).count()
        bookmarks = api_models.Bookmark.objects.filter(user=user).count()

        data = {
            "views": views,
            "posts": posts,
            "bookmarks": bookmarks,
        }
        return Response(data, status=status.HTTP_200_OK)


class DashboardPostLists(generics.ListAPIView):
    serializer_class = api_serializer.PostSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return api_models.Post.objects.none()

        user = self.request.user
        return api_models.Post.objects.filter(user=user).order_by("-id")

class DashboardCommentLists(generics.ListAPIView):
    serializer_class = api_serializer.CommentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return api_models.Comment.objects.none()
            
        user = self.request.user
        return api_models.Comment.objects.filter(post__user=user).order_by("-id")

class DashboardPostCommentAPIView(APIView):
    permission_classes = [IsAuthenticated]
    
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'comment_id': openapi.Schema(type=openapi.TYPE_INTEGER),
                'reply': openapi.Schema(type=openapi.TYPE_STRING),
            }
        )
    )
    def post(self, request):
        comment_id = request.data.get('comment_id')
        reply = request.data.get('reply')
        user = request.user

        try:
            comment = api_models.Comment.objects.get(id=comment_id, post__user=user)
            comment.reply = reply
            comment.save()
            return Response({"message": "Comment Response Sent"}, status=status.HTTP_201_CREATED)
        except api_models.Comment.DoesNotExist:
            return Response({"message": "Comment not found or not owned by user"}, status=status.HTTP_404_NOT_FOUND)

class DashboardPostCreateAPIView(generics.CreateAPIView):
    serializer_class = api_serializer.PostSerializer
    permission_classes = [IsAuthenticated]
    
    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

class DashboardPostEditAPIView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = api_serializer.PostSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = 'pk'

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return api_models.Post.objects.none()
            
        return api_models.Post.objects.filter(user=self.request.user)