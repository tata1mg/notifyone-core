from app.services.form.fields import (
    Collection,
    CollapseContainerConfig,
    TextInput,
    NumberInput,
    TextArea,
)
from app.services.form.fields.field_rule import Required


class SlackForm:

    @classmethod
    def get(cls):
        return Collection(
            name="slack",
            label="Slack",
            order=["description", "trigger_limit", "content"],
            components={
                "description": TextInput(name="description", label="Description", span=12),
                "trigger_limit": NumberInput(
                    name="trigger_limit",
                    label="Trigger Limit",
                    span=12,
                    rules=[Required],
                    tooltip="maximum number of times a particular event can be triggered for a particular order (set -1 for infinite times)",  # noqa
                ),
                "content": TextArea(name="content", label="Message", rules=[Required]),
            },
            collapseContainerConfig=CollapseContainerConfig(canCollapse=True),
            tooltip="The message text, or a JSON object with Slack blocks",
        )
