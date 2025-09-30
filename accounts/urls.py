from django.urls import path
from . import views

urlpatterns = [
    path('register/', views.RegisterView.as_view(), name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('profile/', views.profile_view, name='profile'),
    path('verify-email/<uuid:token>/', views.verify_email, name='verify_email'),
    path('setup-biometric/', views.setup_biometric, name='setup_biometric'),
    path('biometric-login/', views.biometric_login, name='biometric_login'),
]