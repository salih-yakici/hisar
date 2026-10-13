"""`Job` yalnızca kimlik taşır (ANAYASA §2 altyapı tabloları); DBOS logları JSON standardında (§4.3)."""
import io
import json
import logging
import uuid

import pytest
from dbos._logger import init_logger

from hisar_core.jobs import Job
from hisar_core.log import configure_logging


def _job(*args) -> Job:
    return Job(app="hisar-ingest", queue="ingest", workflow="knowledge.ingest", job_id="ingest:x:1", args=args)


def test_job_args_are_ids_and_uuid_becomes_text():
    tenant = uuid.uuid4()
    assert _job(tenant, "doc-1", 3).args == (str(tenant), "doc-1", 3)


@pytest.mark.parametrize("bad", [{"metin": "içerik"}, ["a"], 1.5, True, b"x", None])
def test_job_refuses_anything_but_ids(bad):
    with pytest.raises(TypeError, match="yalnızca kimlik"):
        _job(bad)


@pytest.fixture
def restore_logging():
    root, dbos = logging.getLogger(), logging.getLogger("dbos")
    saved = (root.handlers[:], root.level, dbos.handlers[:], dbos.propagate)
    yield
    root.handlers[:], dbos.handlers[:] = saved[0], saved[2]
    root.setLevel(saved[1])
    dbos.propagate = saved[3]


def test_dbos_logs_go_through_the_json_handler(restore_logging):
    configure_logging("ingest-worker")
    init_logger()                                     # DBOS açılışta bunu çağırır: kendi düz metin handler'ı eklenmez
    dbos = logging.getLogger("dbos")
    assert dbos.handlers == logging.getLogger().handlers
    stream = io.StringIO()
    dbos.handlers[0].setStream(stream)
    dbos.info("DBOS launched!")
    line = json.loads(stream.getvalue())
    assert line["service"] == "ingest-worker" and line["logger"] == "dbos" and line["event"] == "DBOS launched!"
