from tortoise import fields
from app.models.fields import NaiveDatetimeField
from app.models.base import BaseModel
from app.constants import DatabaseTables


class SlackContentDBModel(BaseModel):
    class Meta:
        table = DatabaseTables.SLACK_CONTENT.value

    id = fields.BigIntField(pk=True)
    event_id = fields.BigIntField(unique=True)
    content = fields.TextField()
    updated_by = fields.CharField(max_length=100)
    created = NaiveDatetimeField(auto_now=True)
    updated = NaiveDatetimeField(auto_now=True)
