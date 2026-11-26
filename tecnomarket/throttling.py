import logging

from rest_framework.throttling import AnonRateThrottle, UserRateThrottle

logger = logging.getLogger(__name__)


class RegistroLimite:
    def throttle_failure(self):
        logger.warning("Límite de solicitudes alcanzado (%s)", self.scope)
        return super().throttle_failure()


class CatalogoAnonThrottle(RegistroLimite, AnonRateThrottle):
    scope = "tienda_anon"


class CatalogoUserThrottle(RegistroLimite, UserRateThrottle):
    scope = "tienda_user"

    def get_cache_key(self, request, view):
        if not request.user.is_authenticated:
            return None
        return super().get_cache_key(request, view)


class SearchThrottle(RegistroLimite, UserRateThrottle):
    scope = "tienda_search"

    def get_cache_key(self, request, view):
        if not request.query_params.get("search", "").strip():
            return None
        return super().get_cache_key(request, view)


class CheckoutThrottle(RegistroLimite, UserRateThrottle):
    scope = "tienda_checkout"
