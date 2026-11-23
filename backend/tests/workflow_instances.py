"""İş akışı örnekleri testte (ADR-096): üretimde süreç başına sınıf başına tek örnek, `launch`'tan önce kurulur. Test
süreci DBOS'u defalarca açar ve aynı sınıfın örneğini her testte kendi sahteleriyle yeniden kurar; DBOS aynı adla
ikinci örneği reddeder. Eski kayıt burada, yalnızca testte silinir (üretim kodu DBOS'un kayıt defterine dayanmaz)."""
from __future__ import annotations

from typing import Any

from dbos import DBOSConfiguredInstance
from dbos._dbos import _get_or_create_dbos_registry
from dbos._registrations import get_class_info

from hisar_core.durable import INSTANCE_NAME


def fresh[T: DBOSConfiguredInstance](cls: type[T], *args: Any) -> T:
    info = get_class_info(cls)
    assert info is not None, f"{cls.__name__} @DBOS.dbos_class değil"
    _get_or_create_dbos_registry().instance_info_map.pop(f"{info.registered_name}/{INSTANCE_NAME}", None)
    return cls(*args)


def registered(cls: type[DBOSConfiguredInstance]) -> object | None:
    """Kayıtlı örnek (launch'tan önce kurulduğunun ölçümü)."""
    info = get_class_info(cls)
    assert info is not None
    return _get_or_create_dbos_registry().instance_info_map.get(f"{info.registered_name}/{INSTANCE_NAME}")
