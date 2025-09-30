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
    
    def validate(self, attrs):
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError("Amabanga ntabwo ahwanye")
        return attrs
    
    def create(self, validated_data):
        validated_data.pop('password_confirm')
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
            if not user.is_email_verified:
                raise serializers.ValidationError("Ugomba kwemeza email yawe mbere")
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
        if len(value) < 32:
            raise serializers.ValidationError("Urufunguzo rw'ibanga ntirukwiye")
        return value