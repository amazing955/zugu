from django.urls import path

from .views import (
    UserRegistrationView,
    PhoneVerificationRequestView,
    ZuguLoginView,
    CurrentUserView,
    UpdateProfileView,
    ChangePasswordView,
    TokenRefreshView,
    LogoutView,
    GoogleAuthView,
)

urlpatterns = [
    path('phone-verification/request/', PhoneVerificationRequestView.as_view(), name='phone-verification-request'),
    path(
        'register/', UserRegistrationView.as_view(),  name='user-register'),

    path('login/', ZuguLoginView.as_view(), name='user-login'),
    path('google/', GoogleAuthView.as_view(), name='google-auth'),

    path('me/', CurrentUserView.as_view(), name='current-user'),

     path('profile/update/', UpdateProfileView.as_view(), name='update-profile'),

     path('change-password/', ChangePasswordView.as_view(), name='change-password'),

     path('token/refresh/', TokenRefreshView.as_view(), name='token-refresh'),

     path('logout/', LogoutView.as_view(), name='logout'),
]