"""voice sözleşme sahtesi: `FakeJobs` (paket: `tests/contracts/voice/fakes/__init__.py`)."""
from __future__ import annotations


class FakeJobs:
    def __init__(self):
        self.jobs: list = []

    async def enqueue(self, job):
        self.jobs.append(job)
