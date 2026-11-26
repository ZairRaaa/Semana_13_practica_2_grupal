from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from rest_framework.authentication import TokenAuthentication
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import AuthenticationFailed


def vencimiento(token):
    return token.created + timedelta(hours=settings.DRF_TOKEN_TTL_HOURS)


class TokenConExpiracion(TokenAuthentication):
    def authenticate_credentials(self, key):
        usuario, token = super().authenticate_credentials(key)
        if vencimiento(token) <= timezone.now():
            raise AuthenticationFailed("El token venció. Solicita uno nuevo.")
        return usuario, token


@transaction.atomic
def emitir_token(usuario):
    get_user_model().objects.select_for_update().get(pk=usuario.pk)
    token, creado = Token.objects.get_or_create(user=usuario)
    if not creado and vencimiento(token) <= timezone.now():
        token.delete()
        token = Token.objects.create(user=usuario)
    return token
