from enum import Enum


class CustomEnum(Enum):
    @classmethod
    def get_enum(cls, value):
        """The member with this value, or None."""
        for member in cls:
            if value == member.value:
                return member
        return None

    @classmethod
    def get_all_values(cls):
        return [member.value for member in cls]
