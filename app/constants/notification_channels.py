from app.constants.custom_enum import CustomEnum


class NotificationChannels(CustomEnum):
    EMAIL = 'email'
    SMS = 'sms'
    WHATSAPP = 'whatsapp'
    PUSH = 'push'
    SLACK = 'slack'

    def __str__(self) -> str:
        return self.value

    @classmethod
    def get_sent_to_for_channel(cls, channel, request_body) -> list:
        # For email, sms, and whatsapp only one send address is supported.
        send_address = list()
        if channel in [cls.EMAIL.value]:
            send_address = request_body.get('to', {}).get('email') or list()
            send_address = [send_address[0]] if send_address else list()
        elif channel in [cls.SMS.value, cls.WHATSAPP.value]:
            send_address = request_body.get('to', {}).get('mobile') or list()
            send_address = [send_address[0]] if send_address else list()
        elif channel in [cls.SLACK.value]:
            # A channel or user. Only one is supported.
            send_address = (request_body.get('to', {}).get('slack') or list())[:1]
        elif channel in [cls.PUSH.value]:
            send_address = request_body.get('to', {}).get('device') or list()
        return send_address

    @classmethod
    def get_source_identifier_for_event(cls, request_body):
        return request_body["source_identifier"]
