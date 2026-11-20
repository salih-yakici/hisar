"""YT3 kademe kuralı (saf): kapsama sırası, boş / dolu kullanır listesi, modül izni, etkin grupların açılması."""
import pytest

from hisar_core.resource_access import RESOURCES, Grants, Level, effective_groups, granted_level, level, use_groups

U, V, E, D = Level.USE, Level.VIEW, Level.EDIT, Level.DELETE
FULL = Grants(allowed=("satis",), view=("denetim",), edit=("studio",), delete=("sahipler",))


@pytest.mark.parametrize(("groups", "grants", "module", "expected"), [
    # kullanır listesi boş: kurumdaki herkes kullanır, yalnızca o gruplar görür / düzenler
    ((), Grants(), None, U),
    ((), Grants(view=("denetim",)), None, U),
    (("denetim",), Grants(view=("denetim",)), None, V),
    # dolu kullanır listesi: grup dışı yok, kesişen kullanır
    ((), Grants(allowed=("satis",)), None, None),
    (("ik",), FULL, None, None),
    (("satis",), FULL, None, U),
    # üst kademe kullanmayı kapsar (kullanır listesinde olmasa da)
    (("denetim",), FULL, None, V),
    (("studio",), FULL, None, E),
    (("sahipler",), FULL, None, D),
    # birden çok grup: en yükseği
    (("satis", "studio", "denetim"), FULL, None, E),
    # modül izni bütün kaynakları kapsar, kaynak bağı hiçbir zaman eksiltmez
    ((), Grants(allowed=("satis",)), U, U),             # content.view_all
    (("ik",), FULL, E, E),                              # *.manage
    (("sahipler",), FULL, E, D),                        # kaynak bağı ek yetki verir
    (("satis",), FULL, D, D),
])
def test_level_table(groups, grants, module, expected):
    assert level(groups, grants, module) == expected


def test_levels_are_ordered_by_inclusion():
    assert U < V < E < D


@pytest.mark.parametrize(("groups", "expected"), [
    ((), ()),
    (("finans",), ("finans",)),
    (("departman/finans/muhasebe",), ("departman", "departman/finans", "departman/finans/muhasebe")),
    # Keycloak tam yolu (baştaki /) atılır; çoklu ağaç, tekrar tekilleşir
    (("/departman/finans", "lokasyon/istanbul", "departman"),
     ("departman", "departman/finans", "lokasyon", "lokasyon/istanbul")),
    (("", "/", " proje/kule "), ("proje", "proje/kule")),
])
def test_effective_groups(groups, expected):
    assert effective_groups(groups) == expected
    assert effective_groups(expected) == expected        # tekrar uygulanabilir


def test_subgroup_member_uses_resource_opened_to_parent():
    grants = Grants(allowed=("departman/finans",))
    assert level(effective_groups(["departman/finans/muhasebe"]), grants) == U
    assert level(effective_groups(["departman"]), grants) is None            # üst grup alt gruba açılanı kullanmaz
    assert level(effective_groups(["departman/finansal"]), grants) is None   # önek değil, yol segmenti


def test_use_groups_union_for_chunk_acl():
    assert use_groups(Grants()) == ()
    assert use_groups(Grants(view=("denetim",))) == ()                       # kullanır boş: herkes
    assert use_groups(FULL) == ("satis", "denetim", "studio", "sahipler")


def test_registry_columns_follow_level_order():
    for resource in RESOURCES.values():
        assert resource.columns[0] == "allowed_groups"
        assert len(resource.columns) in (1, 4)
    assert RESOURCES["assistant"].columns == ("allowed_groups", "view_groups", "edit_groups", "delete_groups")


def test_granted_level_is_the_highest_level_reached_through_groups():
    """YT3 adım 8 (Kaynaklar): grup üzerinden en yüksek kademe ve onu veren gruplar; boş kullanır "herkes" bağ değil."""
    grants = Grants(allowed=("departman/finans",), view=("satis",), edit=("departman",))
    assert granted_level(("departman", "departman/finans"), grants) == (Level.EDIT, ("departman",))
    assert granted_level(("satis",), grants) == (Level.VIEW, ("satis",))
    assert granted_level(("ik",), Grants()) is None                    # herkese açık: grup bağı yok
