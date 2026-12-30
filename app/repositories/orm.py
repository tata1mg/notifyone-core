"""The queries the repositories run."""
from tortoise import Tortoise

DEFAULT_LIMIT = 100


class ORMWrapper:

    @classmethod
    async def get_by_filters(cls, model, filters, order_by=None, limit=DEFAULT_LIMIT, offset=0, only=None):
        queryset = model.filter(**filters)
        if order_by:
            queryset = queryset.order_by(order_by)
        if limit:
            queryset = queryset.limit(limit)
        if offset:
            queryset = queryset.offset(offset)
        if only:
            queryset = queryset.only(*only)
        return await queryset

    @classmethod
    async def get_by_filters_count(cls, model, filters):
        return await model.filter(**filters).count()

    @classmethod
    async def create(cls, model, payload):
        return await model.create(**payload)

    @classmethod
    async def update_with_filters(cls, row, model, payload, where_clause=None):
        """Update the rows matching where_clause or, without one, the row given."""
        if where_clause:
            await model.filter(**where_clause).update(**payload)
        else:
            for key, value in payload.items():
                setattr(row, key, value)
            await row.save()

    @classmethod
    async def raw_sql(cls, query, values: list = None):
        """Anything taken from a request goes in values, written in the query as $1, $2, ..."""
        return await Tortoise.get_connection("default").execute_query_dict(query, values)
