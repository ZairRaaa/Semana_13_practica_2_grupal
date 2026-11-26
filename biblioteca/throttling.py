import logging

from rest_framework.throttling import AnonRateThrottle, UserRateThrottle

logger = logging.getLogger(__name__)


class BibliotecaAnonThrottle(AnonRateThrottle):
    scope = "biblioteca_anon"

    def throttle_failure(self):
        logger.warning("Límite de solicitudes alcanzado (%s)", self.scope)
        return super().throttle_failure()


class BibliotecaUserThrottle(UserRateThrottle):
    scope = "biblioteca_user"

    def get_cache_key(self, request, view):
        if not request.user.is_authenticated:
            return None
        return super().get_cache_key(request, view)

    def throttle_failure(self):
        logger.warning("Límite de solicitudes alcanzado (%s)", self.scope)
        return super().throttle_failure()


class BibliotecaBurstThrottle(UserRateThrottle):
    scope = "biblioteca_burst"

    def throttle_failure(self):
        logger.warning("Límite de solicitudes alcanzado (%s)", self.scope)
        return super().throttle_failure()
