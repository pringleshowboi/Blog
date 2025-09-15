from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from api import views as api_views

urlpatterns = [
    # Authentication & User Endpoints
    path('auth/token/', api_views.MyTokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('auth/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('auth/register/', api_views.RegisterView.as_view(), name='auth_register'),
    path('auth/profile/', api_views.ProfileView.as_view(), name='auth_profile'),
    path('auth/password-reset/', api_views.PasswordEmailVerify.as_view(), name='password_reset'),
    path('auth/password-change/', api_views.PasswordChangeView.as_view(), name='password_reset'),

    # Public Post Endpoints
    path('posts/', api_views.PostListAPIView.as_view(), name='post-list'),
    path('posts/<slug:slug>/', api_views.PostDetailAPIView.as_view(), name='post-detail'),
    path('posts/comment/', api_views.PostCommentAPIView.as_view(), name='post-comment'),
    path('posts/bookmark/', api_views.BookmarkPostAPIView.as_view(), name='post-bookmark'),

    # Categories Endpoints
    path('categories/', api_views.CategoryListAPIView.as_view(), name='category-list'),
    path('categories/<slug:category_slug>/posts/', api_views.PostCategoryListAPIView.as_view(), name='category-posts'),
    
    # Authenticated User Dashboard Endpoints
    path('dashboard/stats/', api_views.DashboardStats.as_view(), name='dashboard-stats'),
    path('dashboard/posts/', api_views.DashboardPostLists.as_view(), name='dashboard-post-list'),
    path('dashboard/posts/create/', api_views.DashboardPostCreateAPIView.as_view(), name='dashboard-post-create'),
    path('dashboard/posts/<int:pk>/', api_views.DashboardPostEditAPIView.as_view(), name='dashboard-post-detail'),
    path('dashboard/comments/', api_views.DashboardCommentLists.as_view(), name='dashboard-comment-list'),
    path('dashboard/comments/reply/', api_views.DashboardPostCommentAPIView.as_view(), name='dashboard-comment-reply'),
]