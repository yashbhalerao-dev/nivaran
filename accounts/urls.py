from django.urls import path

from . import views

urlpatterns = [
    path("login/", views.login_view, name="login"),
    path("demo-login/", views.demo_login_view, name="demo_login"),
    path("signup/", views.signup_view, name="signup"),
    path("verify/", views.verify_view, name="verify"),
    path("logout/", views.logout_view, name="logout"),
]
