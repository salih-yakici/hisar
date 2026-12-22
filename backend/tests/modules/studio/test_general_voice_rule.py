"""Genel sohbet görüşmesi sesinin saklanan biçimi (GSS teslim düzeltmesi): kurum sesi kimliği kanonik UUID, hazır ses
adı aynen — bilet ve ses listesi kanonik kimlikle karşılaştırır."""
from uuid import UUID

import pytest

from modules.studio.domain.settings import canonical_voice

ID = UUID("d5c5e826-0518-4af9-be3b-b6b4980f787e")      # sabit: test kimlikleri koşudan koşuya aynı (ci_parts)


@pytest.mark.parametrize("given", [str(ID), str(ID).upper(), ID.hex, ID.hex.upper(), f"{{{ID}}}", f"urn:uuid:{ID}"])
def test_clone_ids_are_stored_canonical(given):
    assert canonical_voice(given) == str(ID)


@pytest.mark.parametrize("name", ["duru", "ebru", "default", "yok"])
def test_preset_names_are_kept(name):
    assert canonical_voice(name) == name
