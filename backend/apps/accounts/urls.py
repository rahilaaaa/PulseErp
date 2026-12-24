
from django.urls import path

from apps.accounts.controllers.email_verification import EmailVerificationView
from apps.accounts.controllers.registration import UserRegistrationView
from apps.accounts.controllers.login import LoginView
from apps.accounts.controllers.profile import CurrentUserView
from apps.accounts.controllers.token_refresh import CompanyTokenRefreshView
from apps.accounts.controllers.logout import LogoutView
from apps.accounts.controllers.csrf import CsrfTokenView
from apps.accounts.controllers.password_reset import (
    ForgotPasswordView,
    ResetPasswordView,
)
from apps.accounts.controllers.google_login import GoogleLoginView


app_name = "accounts"

urlpatterns = [
    path("register/", UserRegistrationView.as_view(), name="register"),
    path("verify-email/",EmailVerificationView.as_view(),name="verify-email"),
    path("login/", LoginView.as_view(), name="login"),
    path("me/", CurrentUserView.as_view(), name="me"),
    path("token/refresh/",CompanyTokenRefreshView.as_view(),name="token-refresh"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("csrf/", CsrfTokenView.as_view(), name="csrf"),
    path("password/forgot/",ForgotPasswordView.as_view(),name="password-forgot"),
    path("password/reset/",ResetPasswordView.as_view(),name="password-reset"),
    path("google/", GoogleLoginView.as_view(), name="google-login"),
]
