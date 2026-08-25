"""Push notifications to the parent mobile app.

A stub, deliberately. P11 builds the app that registers device tokens, and until
it exists there is nothing to deliver to. What matters now is that the seam is
the right shape, so P11 plugs into it rather than reshaping the API.

**A push notification carries no clinical content.** It says "there is something
to look at" and names nothing else. Notification text appears on a lock screen,
in a notification shade, and in whatever backup the phone makes — none of which
is a place a child's assessment belongs. The app fetches the detail over an
authenticated connection once opened.

Same reasoning as the in-app notifications: the payload is message parameters,
not a rendered sentence, so the phone renders it in the family's own language.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from functools import lru_cache
from typing import Protocol

from lumasense_api.settings import get_settings
from lumasense_shared import NotificationType

logger = logging.getLogger("lumasense.push")

#: Message keys the mobile app knows how to render, per notification type. The
#: app holds the translations; the server sends only which message and its
#: parameters.
MESSAGE_KEYS: dict[NotificationType, str] = {
    NotificationType.RERECORD: "push.rerecord",
    NotificationType.FOLLOWUP_DUE: "push.followupDue",
    NotificationType.REPORT_READY: "push.reportReady",
    NotificationType.UPLOAD_RECEIVED: "push.uploadReceived",
}


@dataclass(frozen=True, slots=True)
class PushMessage:
    """One notification bound for a device."""

    device_token: str
    message_key: str
    #: Parameters only. Never a name, never a rating, never a diagnosis.
    params: dict[str, str]


class PushSender(Protocol):
    """What the API needs from a push transport."""

    @property
    def mode(self) -> str:
        """Which implementation this is.

        Returns:
            ``mock`` or ``real``.
        """
        ...

    def send(self, message: PushMessage) -> bool:
        """Deliver one notification.

        Args:
            message: what to send.

        Returns:
            True if the transport accepted it. Delivery is never guaranteed —
            the in-app notification is the durable record, and this is a nudge
            toward it.
        """
        ...


class MockPushSender:
    """Records notifications instead of sending them."""

    def __init__(self) -> None:
        self.sent: list[PushMessage] = []

    @property
    def mode(self) -> str:
        """Which implementation this is.

        Returns:
            Always ``mock``.
        """
        return "mock"

    def send(self, message: PushMessage) -> bool:
        """Record a notification.

        Args:
            message: what would have been sent.

        Returns:
            Always True.
        """
        self.sent.append(message)
        # Logged without the token: a device token identifies a family's phone.
        logger.info("push suppressed in mock mode: %s", message.message_key)
        return True


class FcmPushSender:
    """Firebase Cloud Messaging. Deployment only — P11 completes this.

    The transport is not implemented here because there is nothing to send to
    until the mobile app registers device tokens, and a half-written sender that
    silently drops messages is worse than one that says it is not ready.
    """

    def __init__(self, credentials_path: str) -> None:
        self._credentials_path = credentials_path

    @property
    def mode(self) -> str:
        """Which implementation this is.

        Returns:
            Always ``real``.
        """
        return "real"

    def send(self, message: PushMessage) -> bool:
        """Deliver via FCM.

        Args:
            message: what to send.

        Returns:
            False, always, until P11 wires the transport. Returning False rather
            than raising keeps a missing push from failing the clinical action
            that triggered it — the in-app notification is already written.
        """
        logger.warning("FCM sender is not implemented yet (P11); dropping %s", message.message_key)
        return False


@lru_cache(maxsize=1)
def get_push_sender() -> PushSender:
    """Return the configured push sender.

    Returns:
        The sender. ``mock`` unless real mode and credentials are both set —
        real mode without credentials falls back rather than failing, because a
        push is a convenience and the clinical record is not.
    """
    settings = get_settings()
    if settings.mode == "real" and settings.fcm_credentials_path:
        return FcmPushSender(settings.fcm_credentials_path)
    return MockPushSender()


__all__ = [
    "MESSAGE_KEYS",
    "FcmPushSender",
    "MockPushSender",
    "PushMessage",
    "PushSender",
    "get_push_sender",
]
