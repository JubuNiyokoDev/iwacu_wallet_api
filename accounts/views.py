from rest_framework import status, generics, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.authtoken.models import Token
from django.contrib.auth import authenticate
from django.core.mail import send_mail
from django.conf import settings
from .models import User, EmailVerification, LoginAttempt
from .serializers import (
    UserRegistrationSerializer, UserLoginSerializer, 
    UserProfileSerializer, EmailVerificationSerializer,
    BiometricSetupSerializer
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
        
        return Response({
            'message': 'Konti yawe yarakozwe. Reba email yawe kugira ngo uyemeze.',
            'user_id': user.id
        }, status=status.HTTP_201_CREATED)
    
    def send_verification_email(self, user, token):
        subject = 'Emeza email yawe - IwacuTech Wallet'
        message = f'''
        Muraho {user.username},
        
        Kanda kuri link ikurikira kugira ngo wemeze email yawe:
        http://localhost:8000/api/auth/verify-email/{token}/
        
        Murakoze,
        IwacuTech Team
        '''
        send_mail(subject, message, settings.EMAIL_HOST_USER, [user.email])

@api_view(['POST'])
@permission_classes([permissions.AllowAny])
def login_view(request):
    serializer = UserLoginSerializer(data=request.data)
    if serializer.is_valid():
        user = serializer.validated_data['user']
        
        # Enregistrer la tentative de connexion
        LoginAttempt.objects.create(
            user=user,
            ip_address=request.META.get('REMOTE_ADDR', ''),
            success=True,
            user_agent=request.META.get('HTTP_USER_AGENT', '')
        )
        
        # Créer ou récupérer le token
        token, created = Token.objects.get_or_create(user=user)
        
        return Response({
            'token': token.key,
            'user': UserProfileSerializer(user).data,
            'message': 'Winjiye neza'
        })
    
    # Enregistrer la tentative échouée
    email = request.data.get('email')
    if email:
        try:
            user = User.objects.get(email=email)
            LoginAttempt.objects.create(
                user=user,
                ip_address=request.META.get('REMOTE_ADDR', ''),
                success=False,
                user_agent=request.META.get('HTTP_USER_AGENT', '')
            )
        except User.DoesNotExist:
            pass
    
    return Response({
        'error': 'Email canke ijambo ry\'ibanga ntibikwiye'
    }, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
def verify_email(request, token):
    try:
        verification = EmailVerification.objects.get(token=token, is_used=False)
        user = verification.user
        
        user.is_email_verified = True
        user.save()
        
        verification.is_used = True
        verification.save()
        
        return Response({
            'message': 'Email yawe yemejwe neza!'
        })
    except EmailVerification.DoesNotExist:
        return Response({
            'error': 'Token ntikwiye canke yarakoreshejwe'
        }, status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def setup_biometric(request):
    serializer = BiometricSetupSerializer(data=request.data)
    if serializer.is_valid():
        user = request.user
        user.biometric_public_key = serializer.validated_data['public_key']
        user.biometric_enabled = True
        user.save()
        
        return Response({
            'message': 'Biometric yashyizweho neza'
        })
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@permission_classes([permissions.AllowAny])
def biometric_login(request):
    public_key = request.data.get('public_key')
    signature = request.data.get('signature')
    
    if not public_key or not signature:
        return Response({
            'error': 'Public key na signature birakenewe'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    try:
        user = User.objects.get(biometric_public_key=public_key, biometric_enabled=True)
        
        # Ici vous devriez vérifier la signature biométrique
        # Pour la démo, on accepte toute signature non vide
        if signature:
            token, created = Token.objects.get_or_create(user=user)
            
            LoginAttempt.objects.create(
                user=user,
                ip_address=request.META.get('REMOTE_ADDR', ''),
                success=True,
                user_agent=request.META.get('HTTP_USER_AGENT', '')
            )
            
            return Response({
                'token': token.key,
                'user': UserProfileSerializer(user).data,
                'message': 'Winjiye ukoresheje biometric'
            })
    except User.DoesNotExist:
        pass
    
    return Response({
        'error': 'Biometric ntikwiye'
    }, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def profile_view(request):
    serializer = UserProfileSerializer(request.user)
    return Response(serializer.data)

@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def logout_view(request):
    try:
        request.user.auth_token.delete()
        return Response({'message': 'Wasohokeje neza'})
    except:
        return Response({'message': 'Wasohokeje neza'})