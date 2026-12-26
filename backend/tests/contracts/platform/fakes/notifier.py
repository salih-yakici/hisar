"""platform sözleşme sahtesi: `FakeNotifier` (paket: `tests/contracts/platform/fakes/__init__.py`)."""
from __future__ import annotations


class FakeNotifier:
    def __init__(self, broken: bool = False) -> None:
        self.sent: list[tuple[str, str]] = []
        self.signups: list[tuple[str, str, str, str]] = []
        self.broken = broken
        self.jobs: list[str] = []

    def for_job(self, job_id: str) -> FakeNotifier:
        self.jobs.append(job_id)
        return self

    async def change_requested(self, to, tenant_name, kind_label, target_label, requester):
        self.__dict__.setdefault("changes", []).append(("requested", to, kind_label, target_label))

    async def change_decided(self, to, tenant_name, kind_label, target_label, approved, note):
        self.__dict__.setdefault("changes", []).append(("approved" if approved else "rejected", to, kind_label,
                                                        target_label))

    async def restore_notice(self, to, tenant_name, assistant_name, version):
        self.__dict__.setdefault("changes", []).append(("restore", to, assistant_name, version))

    async def task_notice(self, to, tenant_name, task_id, kind):
        self.__dict__.setdefault("tasks", []).append((to, task_id, kind))

    async def task_digest(self, to, tenant_name, writes, failed, lowered):
        self.__dict__.setdefault("digests", []).append((to, writes, failed, lowered))

    async def task_result(self, to, tenant_name, task_id, task_name, text, truncated):
        self.__dict__.setdefault("results", []).append((to, task_id, text, truncated))

    async def signup_received(self, to: str, tenant_name: str, slug: str, requester_domain: str) -> None:
        if self.broken:
            raise OSError("SMTP yok")
        self.signups.append((to, tenant_name, slug, requester_domain))

    async def tenant_approved(self, email: str, tenant_name: str) -> None:
        if self.broken:
            raise OSError("SMTP yok")
        self.sent.append((email, tenant_name))
