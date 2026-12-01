"""Шифрование системной информации и хранение ключа подписи."""
import json
import os

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from common import b64, canonical, private_dir, state_root, unb64, valid_section, write_private

FORMAT = "ITMO-TIMP-LAB3-v1"
CIPHER = "AES-256-GCM"
KDF = "scrypt-n32768-r8-p1"
AAD = FORMAT.encode("ascii")


def derive_key(password, salt):
    return Scrypt(salt=salt, length=32, n=2**15, r=8, p=1).derive(password.encode("utf-8"))


def encrypt_info(info, password):
    salt = os.urandom(16)
    nonce = os.urandom(12)
    encrypted = AESGCM(derive_key(password, salt)).encrypt(nonce, canonical(info), AAD)
    return canonical({
        "format": FORMAT,
        "cipher": CIPHER,
        "kdf": KDF,
        "salt": b64(salt),
        "nonce": b64(nonce),
        "ciphertext": b64(encrypted),
    })


def decrypt_info(data, password):
    obj = json.loads(data)
    if (obj["format"], obj["cipher"], obj["kdf"]) != (FORMAT, CIPHER, KDF):
        raise ValueError("Неизвестный формат sys.tat")
    key = derive_key(password, unb64(obj["salt"]))
    plaintext = AESGCM(key).decrypt(unb64(obj["nonce"]), unb64(obj["ciphertext"]), AAD)
    return json.loads(plaintext)


def signing_key(section, password, rollback):
    path = state_root() / "keys" / (valid_section(section) + ".pem")
    private_dir(path.parent)
    secret = password.encode("utf-8")
    if path.exists():
        return serialization.load_pem_private_key(path.read_bytes(), secret)
    key = Ed25519PrivateKey.generate()
    write_private(path, key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.BestAvailableEncryption(secret),
    ))
    rollback.callback(path.unlink)
    return key
