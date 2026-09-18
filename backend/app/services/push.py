"""Push delivery (design E6).

FCM needs a Firebase project, a service-account key and device tokens from a native app.
None exist yet (the mother app is a web app for the demo), so delivery is logged, not sent.
The doctor dashboard does not depend on push: its inbox polls every 15 s.
"""

import logging
import uuid

from app.core.config import get_settings
from app.models.enums import UserType

logger = logging.getLogger(__name__)


def send(user_type: UserType, user_id: uuid.UUID, title: str, body: str) -> bool:
    """Returns True only if a push was actually delivered."""
    if not get_settings().fcm_credentials_file:
        logger.info(
            "push_skipped_not_configured",
            extra={"user_type": user_type.value, "user_id": str(user_id), "title": title},
        )
        return False
    # FCM delivery is not implemented; configuring credentials alone must not look like it is.
    logger.warning("push_not_implemented", extra={"user_type": user_type.value})
    return False
