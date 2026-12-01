from __future__ import annotations

from collections import defaultdict, deque
import ipaddress
import logging
import threading
import time
import uuid

from fastapi import HTTPException, Request, status

from app.config import get_settings

logger = logging.getLogger(__name__)


def _ip_matches_trusted(direct_ip: str, trusted_entries: list[str]) -> bool:
    if direct_ip in trusted_entries:
        return True
    try:
        addr = ipaddress.ip_address(direct_ip)
    except ValueError:
        return False
    for entry in trusted_entries:
        try:
            if "/" in entry:
                if addr in ipaddress.ip_network(entry, strict=False):
                    return True
            elif addr == ipaddress.ip_address(entry):
                return True
        except ValueError:
            continue
    return False


def extract_client_ip(request: Request) -> str:
    """Yalnızca güvenilen ters vekil IP'lerinden/alt ağlarından gelen X-Forwarded-For başlığına güvenir."""
    direct_ip = request.client.host if request.client else "unknown"
    trusted = get_settings().trusted_proxy_ips
    if trusted and _ip_matches_trusted(direct_ip, trusted):
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            first_hop = forwarded.split(",")[0].strip()
            if first_hop:
                return first_hop
    return direct_ip


class SlidingWindowRateLimiter:
    """Thread-safe kayan pencere hız sınırlayıcı; REDIS_URL varsa dağıtık Redis destekler."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._redis_client_cache: object | None = None
        self._redis_url_cache: str | None = None

    def _get_redis_client(self):
        url = get_settings().redis_url
        if not url:
            return None
        if self._redis_client_cache is not None and self._redis_url_cache == url:
            return self._redis_client_cache
        try:
            import redis  # type: ignore[import-not-found]

            client = redis.Redis.from_url(url, socket_connect_timeout=1.5, socket_timeout=1.5)
            self._redis_client_cache = client
            self._redis_url_cache = url
            return client
        except Exception as exc:
            logger.debug("Redis modülü veya bağlantısı kullanılamıyor; bellek içi sınırlayıcıya dönüldü: %s", exc)
            return None

    def _check_memory(self, key: str, *, limit: int, window_seconds: int) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._buckets[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Çok fazla istek gönderildi. Lütfen kısa bir süre sonra tekrar deneyin.",
                )
            bucket.append(now)

    def check(self, key: str, *, limit: int, window_seconds: int) -> None:
        client = self._get_redis_client()
        if client is not None:
            redis_key = f"kpss_rl:{key}"
            now_ms = int(time.time() * 1000)
            cutoff_ms = now_ms - window_seconds * 1000
            member = f"{now_ms}:{uuid.uuid4().hex[:8]}"
            try:
                pipe = client.pipeline()
                pipe.zremrangebyscore(redis_key, 0, cutoff_ms)
                pipe.zcard(redis_key)
                _, current_count = pipe.execute()
                if int(current_count) >= limit:
                    raise HTTPException(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        detail="Çok fazla istek gönderildi. Lütfen kısa bir süre sonra tekrar deneyin.",
                    )
                pipe2 = client.pipeline()
                pipe2.zadd(redis_key, {member: now_ms})
                pipe2.expire(redis_key, window_seconds + 5)
                pipe2.execute()
                return
            except HTTPException:
                raise
            except Exception as exc:
                logger.warning("Redis rate-limiter hatası, bellek içi yedeğe düşülüyor: %s", exc)

        self._check_memory(key, limit=limit, window_seconds=window_seconds)

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()
        client = self._get_redis_client()
        if client is not None:
            try:
                for k in client.scan_iter("kpss_rl:*"):
                    client.delete(k)
            except Exception:
                pass


rate_limiter = SlidingWindowRateLimiter()


def make_rate_limit_dependency(scope: str, *, limit: int, window_seconds: int):
    def _dependency(request: Request) -> None:
        if not get_settings().rate_limit_enabled:
            return
        client_ip = extract_client_ip(request)
        rate_limiter.check(f"{scope}:{client_ip}", limit=limit, window_seconds=window_seconds)

    return _dependency
