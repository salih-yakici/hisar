"""YT3 adım 8: kişinin Erişim sekmesi › Kaynaklar (saf) — doğrudan gruplar üst yollarıyla açılır, kayıt başına grup
üzerinden en yüksek kademe; grubu geçmeyen kayıt düşer."""
from hisar_core.resource_access import GrantedRecord, Grants, Level
from modules.platform.domain.access import resource_access


def test_resources_open_parent_paths_and_drop_unrelated_records():
    grants = Grants(allowed=("departman/finans",), view=("satis",), edit=("departman",))
    found = resource_access(["departman/finans/muhasebe"], [GrantedRecord("assistant", "a1", "Bütçe", grants),
                                                            GrantedRecord("voice", "v1", "Ses", Grants(("ik",)))])
    assert [(r.kind, r.id, r.name, r.level, r.via) for r in found] == [
        ("assistant", "a1", "Bütçe", Level.EDIT, ("departman",))]
