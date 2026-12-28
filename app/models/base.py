from datetime import date, datetime

from asyncpg.pgproto.pgproto import UUID  # pylint: disable=E0611
from tortoise import Model

SERIALIZABLE_TYPES = (str, int, list, tuple, dict, bool, set, type(None), float, UUID, datetime, date)


class BaseModel(Model):

    async def to_dict(self) -> dict:
        """The fields holding plain values. Enum fields are left out: add them where they are needed."""
        values = {key: getattr(self, key, None) for key in self._meta.fields_map}
        return {key: value for key, value in values.items() if type(value) in SERIALIZABLE_TYPES}
