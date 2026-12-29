"""JSON values in Redis, under <service>:<group>:<key>."""
import aioredis
import ujson

from app.framework.settings import CONFIG

_client = None


def _get_client():
    global _client
    if _client is None:
        hosts = CONFIG["REDIS_CACHE_HOSTS"].values()
        host = next(host for host in hosts if host.get("LABEL", "global") == "global")
        _client = aioredis.from_url("redis://{}:{}".format(host.get("REDIS_HOST", "localhost"),
                                                        host.get("REDIS_PORT", 6379)), decode_responses=True)
    return _client


class RedisCache:
    _service_prefix = "service"
    _key_prefix = "base"
    _expire_in_sec = None

    @classmethod
    def prefixed_key(cls, key: str) -> str:
        return ":".join((cls._service_prefix, cls._key_prefix, key))

    @classmethod
    async def set(cls, key, value, expire=None):
        await _get_client().set(cls.prefixed_key(key), ujson.dumps(value), ex=expire or cls._expire_in_sec)

    @classmethod
    async def delete(cls, key):
        await _get_client().delete(cls.prefixed_key(key))

    @classmethod
    async def get(cls, key):
        value = await _get_client().get(cls.prefixed_key(key))
        return ujson.loads(value) if value else value
