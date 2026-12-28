import asyncio
import hashlib
import inspect
import json
import logging
from functools import wraps

logger = logging.getLogger()


def redis_cache_decorator_custom(redis_manager_class, expire_time=0, timeouts: dict=None):
    def wrapped(func):
        cls_name = inspect.getmodule(func).__name__ if inspect.getmodule(func) else ''

        def get_digest_key(args: tuple, kwargs: dict) -> str:
            redis_key = json.dumps({'func': func.__name__, 'args': str(args), 'kwargs': kwargs, 'func_cls': cls_name}, sort_keys=True)
            return hashlib.md5(redis_key.encode('utf-8')).hexdigest()

        @wraps(func)
        async def apply_cache(*args, **kwargs):
            # The first argument is the class, which is not part of the key.
            digest_key = get_digest_key(args[1:], kwargs)

            get_timeout = timeouts['get'] if timeouts and 'get' in timeouts else 5
            set_timeout = timeouts['set'] if timeouts and 'set' in timeouts else 5

            try:
                result = await asyncio.wait_for(redis_manager_class.get_key(digest_key), timeout=get_timeout)
            except asyncio.TimeoutError:
                result = None
            except Exception as e:
                result = None

            if result is not None:
                return json.loads(result)

            result = await func(*args, **kwargs)

            if not result :
                return result
            try:
                await asyncio.wait_for(redis_manager_class.set_key(digest_key, json.dumps(result), expire=expire_time), timeout=set_timeout)
            except Exception as e:
                pass
            return result

        async def forget(*args):
            """Drops the cached result of a call, once the data behind it has changed."""
            try:
                await asyncio.wait_for(redis_manager_class.delete(get_digest_key(args, {})), timeout=5)
            except Exception as e:
                # The result still expires by itself.
                logger.warning('Could not clear the cache of {}: {}'.format(func.__name__, e))

        apply_cache.forget = forget
        return apply_cache
    return wrapped
