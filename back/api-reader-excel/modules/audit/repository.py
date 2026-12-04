from sqlalchemy.orm import Session

from modules.audit.catalog import DELETION_ACTIONS
from modules.audit.entities import DeletionRecord
from modules.audit.recorder import record_event
from modules.security.entities.account import Account


def record_permanent_deletion(
    db: Session, entity_type: str, entity_id: int | str, label: str, actor: Account
) -> None:
    """Deja constancia antes de borrar la fila: qué era, quién y cuándo.

    Va a ``deletion_log`` y, como acción, a la auditoría.
    """
    db.add(
        DeletionRecord(
            entity_type=entity_type,
            entity_id=str(entity_id),
            label=label[:255],
            deleted_by_user_id=actor.id,
            deleted_by_name=(actor.full_name or actor.username)[:200],
        )
    )
    record_event(
        db,
        DELETION_ACTIONS[entity_type],
        actor,
        target_type=entity_type,
        target_id=entity_id,
        target_label=label,
    )
