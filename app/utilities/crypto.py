import base64

from app.framework.settings import CONFIG

from Crypto.Cipher import AES


def _bytes(value):
    return value.encode("utf-8") if isinstance(value, str) else value


class Crypto:

    PROVIDERS_DATA_ENCRYPTION = CONFIG.get("PROVIDERS", {}).get("ENCRYPTION")

    @classmethod
    def encrypt(cls, message):
        obj = AES.new(
            _bytes(cls.PROVIDERS_DATA_ENCRYPTION["KEY"]), AES.MODE_CFB, _bytes(cls.PROVIDERS_DATA_ENCRYPTION["AES_IV"])
        )
        ciphertext = obj.encrypt(_bytes(message))
        return str(base64.b64encode(ciphertext), 'utf-8')

    @classmethod
    def decrypt(cls, encrypted_message):
        obj = AES.new(
            _bytes(cls.PROVIDERS_DATA_ENCRYPTION["KEY"]), AES.MODE_CFB, _bytes(cls.PROVIDERS_DATA_ENCRYPTION["AES_IV"])
        )
        return obj.decrypt(base64.b64decode(encrypted_message)).decode('utf-8')
