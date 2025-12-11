from rest_framework import status, generics, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.authtoken.models import Token
from django.contrib.auth import authenticate
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone
from datetime import timedelta
from .models import User, EmailVerification, LoginAttempt, PasswordResetToken
from .serializers import (
    UserRegistrationSerializer,
    UserLoginSerializer,
    UserProfileSerializer,
    EmailVerificationSerializer,
    BiometricSetupSerializer,
)
import uuid


class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = UserRegistrationSerializer
    permission_classes = [permissions.AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        # Créer un token de vérification email
        verification = EmailVerification.objects.create(user=user)

        # Envoyer l'email de vérification
        self.send_verification_email(user, verification.token)

        return Response(
            {
                "message": "Konti yawe yarakozwe. Reba email yawe kugira ngo uyemeze.",
                "user_id": user.id,
            },
            status=status.HTTP_201_CREATED,
        )

    def send_verification_email(self, user, token):
        try:
            subject = "Emeza email yawe - IwacuTech Wallet"
            message = f"""
Muraho {user.username},

Kanda kuri link ikurikira kugira ngo wemeze email yawe:
http://192.168.43.117:8000/api/auth/verify-email/{token}/

Murakoze,
IwacuTech Team
"""
            send_mail(subject, message, settings.EMAIL_HOST_USER, [user.email])
        except Exception as e:
            # Log l'erreur mais ne pas faire échouer l'enregistrement
            print(f"Erreur envoi email: {e}")


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def login_view(request):
    email = request.data.get("email")
    password = request.data.get("password")

    if not email or not password:
        return Response(
            {"error": "Email n'ijambo ry'ibanga birakenewe"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    # Vérifier si l'utilisateur existe
    try:
        user = User.objects.get(email=email)

        # Vérifier le mot de passe
        if not user.check_password(password):
            # Mauvais mot de passe
            LoginAttempt.objects.create(
                user=user,
                ip_address=request.META.get("REMOTE_ADDR", ""),
                success=False,
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )
            return Response(
                {"error": "Email canke ijambo ry'ibanga ntibikwiye"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Mot de passe correct, vérifier si l'email est vérifié
        if not user.is_email_verified:
            return Response(
                {
                    "error": "Email ntiyemejwe",
                    "error_code": "EMAIL_NOT_VERIFIED",
                    "email": user.email,
                    "message": "Konti yawe ntiyemejwe. Dushaka kohereza email y'ubwemezwa?",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Tout est correct, connecter l'utilisateur
        LoginAttempt.objects.create(
            user=user,
            ip_address=request.META.get("REMOTE_ADDR", ""),
            success=True,
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )

        # Créer ou récupérer le token
        token, created = Token.objects.get_or_create(user=user)

        return Response(
            {
                "token": token.key,
                "user": UserProfileSerializer(user).data,
                "message": "Winjiye neza",
            }
        )

    except User.DoesNotExist:
        # Utilisateur n'existe pas
        return Response(
            {"error": "Email canke ijambo ry'ibanga ntibikwiye"},
            status=status.HTTP_400_BAD_REQUEST,
        )


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def verify_email(request, token):
    try:
        verification = EmailVerification.objects.get(token=token, is_used=False)
        user = verification.user

        user.is_email_verified = True
        user.save()

        verification.is_used = True
        verification.save()

        return Response({"message": "Email yawe yemejwe neza!"})
    except EmailVerification.DoesNotExist:
        return Response(
            {"error": "Token ntikwiye canke yarakoreshejwe"},
            status=status.HTTP_400_BAD_REQUEST,
        )


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def setup_biometric(request):
    serializer = BiometricSetupSerializer(data=request.data)
    if serializer.is_valid():
        user = request.user
        user.biometric_public_key = serializer.validated_data["public_key"]
        user.biometric_enabled = True
        user.save()

        return Response({"message": "Biometric yashyizweho neza"})
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def biometric_login(request):
    public_key = request.data.get("public_key")
    signature = request.data.get("signature")

    if not public_key or not signature:
        return Response(
            {"error": "Public key na signature birakenewe"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        user = User.objects.get(biometric_public_key=public_key, biometric_enabled=True)

        # Ici vous devriez vérifier la signature biométrique
        # Pour la démo, on accepte toute signature non vide
        if signature:
            token, created = Token.objects.get_or_create(user=user)

            LoginAttempt.objects.create(
                user=user,
                ip_address=request.META.get("REMOTE_ADDR", ""),
                success=True,
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )

            return Response(
                {
                    "token": token.key,
                    "user": UserProfileSerializer(user).data,
                    "message": "Winjiye ukoresheje biometric",
                }
            )
    except User.DoesNotExist:
        pass

    return Response({"error": "Biometric ntikwiye"}, status=status.HTTP_400_BAD_REQUEST)


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def profile_view(request):
    serializer = UserProfileSerializer(request.user)
    return Response(serializer.data)


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def resend_verification_email(request):

    email = request.data.get("email")
    if not email:
        return Response(
            {"error": "Email irakenewe"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        user = User.objects.get(email=email)
        if user.is_email_verified:
            return Response(
                {"error": "Email yawe yemejwe"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Vérifier le cooldown de 5 minutes
        last_verification = (
            EmailVerification.objects.filter(user=user).order_by("-last_sent").first()
        )
        if last_verification:
            time_since_last = timezone.now() - last_verification.last_sent
            cooldown_minutes = 5
            if time_since_last < timedelta(minutes=cooldown_minutes):
                remaining_seconds = (
                    timedelta(minutes=cooldown_minutes) - time_since_last
                ).total_seconds()
                remaining_minutes = int(remaining_seconds // 60)
                remaining_secs = int(remaining_seconds % 60)
                return Response(
                    {
                        "error": f"Email y'ubwemezwa yarakoherejwe. Tegereza iminota {remaining_minutes} n'amasegonda {remaining_secs}"
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        # Créer un nouveau token de vérification
        verification = EmailVerification.objects.create(user=user)

        # Envoyer l'email
        try:
            subject = "Emeza email yawe - IwacuTech Wallet"
            message = f"""
Muraho {user.username},

Kanda kuri link ikurikira kugira ngo wemeze email yawe:
http://192.168.43.117:8000/api/auth/verify-email/{verification.token}/

Murakoze,
IwacuTech Team
"""
            send_mail(subject, message, settings.EMAIL_HOST_USER, [user.email])
        except Exception as e:
            return Response(
                {"error": "Ikosa mu kohereza email. Reba email yawe niba ari nziza."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return Response({"message": "Email y'ubwemezwa yarakoherejwe"})
    except User.DoesNotExist:
        return Response(
            {"error": "Email ntibashije kubona"},
            status=status.HTTP_404_NOT_FOUND,
        )


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def check_email_status(request):
    email = request.data.get("email")
    if not email:
        return Response(
            {"error": "Email irakenewe"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        user = User.objects.get(email=email)
        return Response(
            {
                "email_verified": user.is_email_verified,
                "email": user.email,
            }
        )
    except User.DoesNotExist:
        return Response(
            {"error": "Email ntibashije kubona"},
            status=status.HTTP_404_NOT_FOUND,
        )


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def forgot_password(request):
    email = request.data.get("email")
    if not email:
        return Response(
            {"error": "Email irakenewe"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        user = User.objects.get(email=email)

        # Créer un token de réinitialisation
        reset_token = PasswordResetToken.objects.create(user=user)

        # Envoyer l'email
        try:
            subject = "Hindura ijambo ry'ibanga - IwacuTech Wallet"
            message = f"""
Muraho {user.username},

Kanda kuri link ikurikira kugira ngo uhindure ijambo ry'ibanga:
http://192.168.43.117:8000/api/auth/reset-password/{reset_token.token}/

Link izarangira mu isaha 1.

Murakoze,
IwacuTech Team
"""
            send_mail(subject, message, settings.EMAIL_HOST_USER, [user.email])
        except Exception as e:
            return Response(
                {"error": "Ikosa mu kohereza email"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return Response(
            {"message": "Email yo guhindura ijambo ry'ibanga yarakoherejwe"}
        )
    except User.DoesNotExist:
        # Ne pas révéler si l'email existe ou non
        return Response(
            {"message": "Email yo guhindura ijambo ry'ibanga yarakoherejwe"}
        )


from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator


@csrf_exempt
@api_view(["GET", "POST"])
@permission_classes([permissions.AllowAny])
def reset_password(request, token):
    if request.method == "GET":
        # Vérifier si le token est valide
        try:
            reset_token = PasswordResetToken.objects.get(token=token, is_used=False)
            if reset_token.is_expired():
                return Response(
                    {"error": "Token yarangiye. Saba token nshya"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            # Retourner une page HTML améliorée
            html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <title>IwacuTech Wallet - Hindura ijambo ry'ibanga</title>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body {{ font-family: Arial, sans-serif; max-width: 400px; margin: 30px auto; padding: 20px; background: #f5f5f5; }}
        .container {{ background: white; padding: 30px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
        .header {{ text-align: center; margin-bottom: 30px; }}
        .logo {{ width: 60px; height: 60px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); border-radius: 15px; margin: 0 auto 15px; display: flex; align-items: center; justify-content: center; color: white; font-size: 24px; }}
        h1 {{ color: #333; margin: 0; font-size: 24px; }}
        h2 {{ color: #666; margin: 5px 0 0 0; font-size: 16px; font-weight: normal; }}
        .form-group {{ margin-bottom: 20px; position: relative; }}
        label {{ display: block; margin-bottom: 8px; font-weight: bold; color: #333; }}
        input {{ width: 100%; padding: 12px; border: 2px solid #ddd; border-radius: 8px; font-size: 16px; box-sizing: border-box; }}
        input:focus {{ border-color: #667eea; outline: none; }}
        .password-field {{ position: relative; }}
        .eye-icon {{ position: absolute; right: 12px; top: 50%; transform: translateY(-50%); cursor: pointer; color: #666; font-size: 18px; }}
        button {{ width: 100%; padding: 15px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; border: none; border-radius: 8px; cursor: pointer; font-size: 16px; font-weight: bold; }}
        button:hover {{ opacity: 0.9; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <div class="logo">💳</div>
            <h1>IwacuTech Wallet</h1>
            <h2>Hindura ijambo ry'ibanga</h2>
        </div>
        
        <form method="POST" action="">
            <div class="form-group">
                <label>Ijambo ry'ibanga rishya:</label>
                <div class="password-field">
                    <input type="password" id="newPassword" name="new_password" required minlength="6" placeholder="Byibura inyuguti 6">
                    <span class="eye-icon" onclick="togglePassword('newPassword')">👁️</span>
                </div>
            </div>
            
            <div class="form-group">
                <label>Emeza ijambo ry'ibanga:</label>
                <div class="password-field">
                    <input type="password" id="confirmPassword" name="confirm_password" required minlength="6" placeholder="Ongera wandike ijambo ry'ibanga">
                    <span class="eye-icon" onclick="togglePassword('confirmPassword')">👁️</span>
                </div>
            </div>
            
            <button type="submit">Hindura ijambo ry'ibanga</button>
        </form>
    </div>
    
    <script>
        function togglePassword(fieldId) {{
            const field = document.getElementById(fieldId);
            const eyeIcon = field.nextElementSibling;
            
            if (field.type === 'password') {{
                field.type = 'text';
                eyeIcon.textContent = '🙈';
            }} else {{
                field.type = 'password';
                eyeIcon.textContent = '👁️';
            }}
        }}
    </script>
</body>
</html>
            """
            from django.http import HttpResponse

            return HttpResponse(html_content)
        except PasswordResetToken.DoesNotExist:
            from django.http import HttpResponse

            return HttpResponse(
                """
<!DOCTYPE html>
<html>
<head>
    <title>Token ntikwiye - IwacuTech Wallet</title>
    <meta charset="utf-8">
    <style>
        body {{ font-family: Arial, sans-serif; text-align: center; margin-top: 100px; }}
        .error {{ color: #dc3545; font-size: 18px; }}
    </style>
</head>
<body>
    <div class="error">
        <h2>❌ Token ntikwiye canke yarakoreshejwe</h2>
        <p>Saba email nshya yo guhindura ijambo ry'ibanga</p>
    </div>
</body>
</html>
            """
            )

    # POST request
    if hasattr(request, "data") and request.data:
        new_password = request.data.get("new_password")
        confirm_password = request.data.get("confirm_password")
    else:
        new_password = request.POST.get("new_password")
        confirm_password = request.POST.get("confirm_password")

    if not new_password or not confirm_password:
        from django.http import HttpResponse

        return HttpResponse("<h2>Uzuza byose</h2>")

    if new_password != confirm_password:
        from django.http import HttpResponse

        return HttpResponse("<h2>Amagambo y'ibanga ntabwo ahura</h2>")

    if len(new_password) < 6:
        from django.http import HttpResponse

        return HttpResponse(
            "<h2>Ijambo ry'ibanga rigomba kuba rifise byibura inyuguti 6</h2>"
        )

    try:
        reset_token = PasswordResetToken.objects.get(token=token, is_used=False)

        if reset_token.is_expired():
            from django.http import HttpResponse

            return HttpResponse("<h2>Token yarangiye. Saba token nshya</h2>")

        user = reset_token.user
        user.set_password(new_password)
        user.save()

        reset_token.is_used = True
        reset_token.save()

        from django.http import HttpResponse

        return HttpResponse(
            """
<!DOCTYPE html>
<html>
<head>
    <title>IwacuTech Wallet - Byakunze!</title>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body {{ font-family: Arial, sans-serif; max-width: 400px; margin: 50px auto; padding: 20px; background: #f5f5f5; }}
        .container {{ background: white; padding: 40px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); text-align: center; }}
        .logo {{ width: 80px; height: 80px; background: linear-gradient(135deg, #28a745 0%, #20c997 100%); border-radius: 20px; margin: 0 auto 20px; display: flex; align-items: center; justify-content: center; color: white; font-size: 40px; }}
        .success {{ color: #28a745; }}
        h1 {{ margin: 0 0 10px 0; }}
        p {{ color: #666; margin: 20px 0; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="logo">✅</div>
        <div class="success">
            <h1>Byakunze!</h1>
            <p>Ijambo ry'ibanga ryahinduwe neza!</p>
            <p>Garuka muri app yawe ukinjire n'ijambo ry'ibanga rishya</p>
        </div>
    </div>
</body>
</html>
        """
        )
    except PasswordResetToken.DoesNotExist:
        from django.http import HttpResponse

        return HttpResponse("<h2>Token ntikwiye canke yarakoreshejwe</h2>")


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def logout_view(request):
    try:
        request.user.auth_token.delete()
        return Response({"message": "Wasohokeje neza"})
    except:
        return Response({"message": "Wasohokeje neza"})
