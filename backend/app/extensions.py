from typing import Protocol


class Webhook(Protocol):
    def receive(self, organization_id: str, event: dict) -> None: ...


class Salesforce(Protocol):
    def customer(self, organization_id: str, external_id: str) -> dict: ...


class Confluence(Protocol):
    def publish(self, organization_id: str, version_id: str) -> str: ...
