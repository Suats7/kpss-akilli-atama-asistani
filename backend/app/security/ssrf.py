from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlsplit


class SSRFBlockedError(ValueError):
    """İzin verilmeyen veya iç ağa yönlenen URL engellendi."""


ALLOWED_OFFICIAL_EXACT_HOSTS: frozenset[str] = frozenset(
    {
        "osym.gov.tr",
        "www.osym.gov.tr",
        "ais.osym.gov.tr",
        "kariyerkapisi.gov.tr",
        "www.kariyerkapisi.gov.tr",
        "kariyerkapisi.cbiko.gov.tr",
        "isealimkariyerkapisi.cbiko.gov.tr",
        "resmigazete.gov.tr",
        "www.resmigazete.gov.tr",
        "iskur.gov.tr",
        "www.iskur.gov.tr",
        "esube.iskur.gov.tr",
        "kamuilan.sbb.gov.tr",
        "www.sbb.gov.tr",
        "www.yok.gov.tr",
        "www.csb.gov.tr",
        "www.tbb.gov.tr",
    }
)

ALLOWED_OFFICIAL_SUFFIXES: tuple[str, ...] = (".gov.tr", ".edu.tr", ".bel.tr")


def _is_forbidden_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        return _is_forbidden_ip(ip.ipv4_mapped)
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
        or not ip.is_global
    )


def is_allowed_official_host(hostname: str) -> bool:
    host = hostname.strip().lower().rstrip(".")
    if not host:
        return False
    # Ham IP literal adreslerini doğrudan reddet
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        pass

    if host in ALLOWED_OFFICIAL_EXACT_HOSTS:
        return True
    return any(host.endswith(suffix) and len(host) > len(suffix) for suffix in ALLOWED_OFFICIAL_SUFFIXES)


def validate_official_url(url: str, *, resolve_dns: bool = True) -> str:
    """Resmî kaynak URL'sini şema, port, alan adı izin listesi ve DNS IP güvenliği açısından doğrular."""
    if not url or not isinstance(url, str):
        raise SSRFBlockedError("Geçersiz veya boş URL.")

    cleaned = url.strip()
    if any(ch.isspace() and ch != " " for ch in cleaned) or "\x00" in cleaned:
        raise SSRFBlockedError("URL içinde yasak kontrol karakteri bulundu.")

    parts = urlsplit(cleaned)
    if parts.scheme.lower() != "https":
        raise SSRFBlockedError("Yalnızca HTTPS protokolüne izin verilir.")
    if parts.username or parts.password:
        raise SSRFBlockedError("URL içinde kimlik bilgisi (userinfo) kullanılamaz.")
    if parts.port not in (None, 443):
        raise SSRFBlockedError("Yalnızca standart 443 HTTPS portuna izin verilir.")

    hostname = (parts.hostname or "").strip().lower().rstrip(".")
    if not is_allowed_official_host(hostname):
        raise SSRFBlockedError(f"Alan adı resmî izin listesinde değil: {hostname or 'boş'}")

    if resolve_dns:
        try:
            addr_info = socket.getaddrinfo(hostname, 443, type=socket.SOCK_STREAM)
        except socket.gaierror as exc:
            raise SSRFBlockedError(f"Alan adı DNS üzerinden çözümlenemedi: {hostname}") from exc

        if not addr_info:
            raise SSRFBlockedError(f"DNS kaydı bulunamadı: {hostname}")

        for entry in addr_info:
            sockaddr = entry[4]
            if not sockaddr:
                continue
            raw_ip = str(sockaddr[0]).split("%")[0]
            ip_obj = ipaddress.ip_address(raw_ip)
            if _is_forbidden_ip(ip_obj):
                raise SSRFBlockedError(f"Yasaklı iç ağ/özel IP hedefi engellendi: {raw_ip}")

    return cleaned
