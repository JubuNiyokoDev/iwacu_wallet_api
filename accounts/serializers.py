from rest_framework import serializers
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from .models import User, EmailVerification

class UserRegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, validators=[validate_password])
    password_confirm = serializers.CharField(write_only=True)
    
    class Meta:
        model = User
        fields = ('email', 'username', 'password', 'password_confirm')
    
    def validate_email(self, value):
        # Vérifier si l'email existe déjà avec un compte vérifié
        existing_user = User.objects.filter(email=value).first()
        if existing_user and existing_user.is_email_verified:
            raise serializers.ValidationError("Email irasanzwe ikoreshwa")
        return value
    
    def validate(self, attrs):
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError("Amabanga ntabwo ahwanye")
        return attrs
    
    def create(self, validated_data):
        validated_data.pop('password_confirm')
        email = validated_data['email']
        
        # Supprimer l'ancien compte non vérifié s'il existe
        existing_user = User.objects.filter(email=email, is_email_verified=False).first()
        if existing_user:
            existing_user.delete()
        
        user = User.objects.create_user(**validated_data)
        return user

class UserLoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField()
    
    def validate(self, attrs):
        email = attrs.get('email')
        password = attrs.get('password')
        
        if email and password:
            user = authenticate(username=email, password=password)
            if not user:
                raise serializers.ValidationError("Email canke ijambo ry'ibanga ntibikwiye")
            attrs['user'] = user
        return attrs

class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ('id', 'email', 'username', 'is_email_verified', 'biometric_enabled', 'created_at')
        read_only_fields = ('id', 'email', 'is_email_verified', 'created_at')

class EmailVerificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmailVerification
        fields = ('token',)

class BiometricSetupSerializer(serializers.Serializer):
    public_key = serializers.CharField()
    
    def validate_public_key(self, value):
        # Validation basique de la clé publique biométrique
        if len(value) < 10:
            raise serializers.ValidationError("Urufunguzo rw'ibanga ntirukwiye")
        return value