import logging
from functools import partial

from django.db import transaction

logger = logging.getLogger("api.auditoria")


def registrar_evento(evento, *, actor_id, recurso_id):
    transaction.on_commit(partial(
        logger.info, "evento=%s actor_id=%s recurso_id=%s", evento, actor_id, recurso_id
    ))
