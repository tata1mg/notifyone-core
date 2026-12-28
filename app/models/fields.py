import datetime

from tortoise.fields import DatetimeField


class NaiveDatetimeField(DatetimeField):
    """A TIMESTAMP column without a time zone. Aware values are stored as UTC."""
    skip_to_python_if_native = True

    class _db_postgres:
        SQL_TYPE = "TIMESTAMP"

    def to_python_value(self, value):
        return self._to_naive(super().to_python_value(value))

    def to_db_value(self, value, instance):
        return self._to_naive(super().to_db_value(value, instance))

    @staticmethod
    def _to_naive(value):
        if value is None or value.tzinfo is None:
            return value
        return value.astimezone(datetime.timezone.utc).replace(tzinfo=None)
