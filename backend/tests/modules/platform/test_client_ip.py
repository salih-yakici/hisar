"""1. tur Ö6: IPv6 adresleri /64 ağına göre kovalanır (adres değiştirerek sınır atlatılamaz)."""
from modules.platform.domain.client_ip import rate_bucket


def test_ipv6_shares_a_slash64_bucket_ipv4_per_address():
    assert rate_bucket("2001:db8:1:2::1") == rate_bucket("2001:db8:1:2:ffff:ffff:ffff:fffe") == "2001:db8:1:2::/64"
    assert rate_bucket("2001:db8:1:3::1") != rate_bucket("2001:db8:1:2::1")
    assert rate_bucket("203.0.113.7") == "203.0.113.7"
    assert rate_bucket("::ffff:203.0.113.7") == "203.0.113.7"
    assert rate_bucket("unknown") == "unknown"
