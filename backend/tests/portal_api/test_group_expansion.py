"""YT3 K4: etkin grupların açıldığı yerler — anahtar üst verisi (harness çağıranı, arama), görev sahibi, gömme oturumu."""
from uuid import uuid4

from apps.portal_api.views.embed import clean_groups
from hisar_core.identity import Role
from modules.platform.contract import ApiKeyIdentity, User


def test_key_metadata_groups_are_expanded_and_validated():
    """Harness çağıranı ve arama süzgeci anahtarın gruplarını etkin hâliyle okur (YT3 K4)."""
    identity = ApiKeyIdentity("k", uuid4(), "team", None,
                              {"user_groups": ["departman/finans", "Büyük", "/kotu", 5, "ik"]})
    assert identity.user_groups == ("departman", "departman/finans", "ik")


def test_task_owner_access_groups_expand_memberships():
    owner = User(uuid4(), uuid4(), "kc", "a@b.test", Role.MEMBER, ("lokasyon/istanbul",))
    assert owner.access_groups == ("lokasyon", "lokasyon/istanbul")


def test_embed_session_groups_are_paths_and_expanded():
    assert clean_groups(["Departman/Finans", "ik"]) == (("departman", "departman/finans", "ik"), True)
    assert clean_groups(None) == ((), False)
