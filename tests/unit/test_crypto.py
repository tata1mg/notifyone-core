"""Provider settings are stored encrypted, so a change of library must not change the result."""
import unittest
from unittest.mock import patch

from app.utilities.crypto import Crypto

SETTINGS = {"KEY": "0123456789abcdef", "AES_IV": "fedcba9876543210"}

# Produced by pycrypto 2.6.1, which earlier releases used.
STORED = {
    "secret-token": "eM/55wcTsgzBX5Tj",
    "रु ünï": "64bTYyfYr5cntUqk",
    "x" * 40: "c3WIfkwbQc9NlW+pC9ps4YfCd26XfRa1KB77SmI9WlkMJvHXGn+bkA==",
}


@patch.object(Crypto, "PROVIDERS_DATA_ENCRYPTION", SETTINGS)
class CryptoTest(unittest.TestCase):

    def test_matches_what_earlier_releases_stored(self):
        for plain, stored in STORED.items():
            with self.subTest(plain=plain):
                self.assertEqual(Crypto.encrypt(plain), stored)
                self.assertEqual(Crypto.decrypt(stored), plain)
