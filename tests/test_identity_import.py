import base64
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import pkcs7

from identity_store import import_identity, is_ready


def material():
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "Synthetic test identity")])
    now = datetime.now(UTC)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=1)).not_valid_after(now + timedelta(days=1))
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .sign(key, hashes.SHA256()))
    return {"certificate": base64.b64encode(pkcs7.serialize_certificates([cert], serialization.Encoding.DER)).decode(),
            "private_key": base64.b64encode(key.private_bytes(serialization.Encoding.DER,
                  serialization.PrivateFormat.PKCS8, serialization.NoEncryption())).decode()}


class IdentityTests(unittest.TestCase):
    def test_matching_identity_is_saved_privately(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            import_identity(root, material())
            self.assertTrue(is_ready(root))
            target = root / "identity/offline-mfi"
            self.assertEqual(target.stat().st_mode & 0o777, 0o700)
            self.assertTrue(all(p.stat().st_mode & 0o777 == 0o600 for p in target.iterdir()))

    def test_mismatched_key_is_rejected_before_writes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first, second = material(), material()
            with self.assertRaises(ValueError):
                import_identity(root, {**first, "private_key": second["private_key"]})
            self.assertFalse((root / "identity").exists())

    def test_existing_identity_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            import_identity(root, material())
            before = (root / "identity/offline-mfi/identity.pk8").read_bytes()
            with self.assertRaises(ValueError):
                import_identity(root, material())
            self.assertEqual((root / "identity/offline-mfi/identity.pk8").read_bytes(), before)

    def test_oversized_or_invalid_encoding_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for value in ({"certificate": "A" * 30000, "private_key": "x"},
                          {"certificate": "!", "private_key": "!"}):
                with self.assertRaises(ValueError):
                    import_identity(root, value)
            self.assertFalse((root / "identity").exists())
