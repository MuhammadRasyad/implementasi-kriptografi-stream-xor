import unittest

from crypto import decrypt, derive_key, encrypt


class CryptoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = derive_key("contoh-kunci-utama", b"0123456789abcdef")

    def test_roundtrip_unicode_and_multiple_blocks(self):
        for text in ("", "Catatan kuliah 🔐\n" * 100):
            self.assertEqual(decrypt(encrypt(text, self.key), self.key), text)

    def test_unique_nonce(self):
        self.assertNotEqual(encrypt("sama", self.key), encrypt("sama", self.key))

    def test_wrong_key_and_tampering(self):
        blob = encrypt("rahasia", self.key)
        for candidate, key in ((blob, b"x" * 32), (blob[:-1] + bytes([blob[-1] ^ 1]), self.key),
                               (blob[:20], self.key)):
            with self.assertRaises(ValueError):
                decrypt(candidate, key)


if __name__ == "__main__":
    unittest.main()
