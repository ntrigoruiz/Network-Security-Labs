
from datetime import datetime, timedelta, timezone
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa

# Create the server private key
key = rsa.generate_private_key(
    public_exponent=65537,
    key_size=2048
)

# Server identity
name = x509.Name([
    x509.NameAttribute(
        NameOID.COMMON_NAME, "server.netsec.lab"
    )
])

now = datetime.now(timezone.utc)

# Create a self-signed certificate
cert = (
    x509.CertificateBuilder()
    .subject_name(name)
    .issuer_name(name)
    .public_key(key.public_key())
    .serial_number(x509.random_serial_number())
    .not_valid_before(now - timedelta(minutes=5))
    .not_valid_after(now + timedelta(days=365))
    .add_extension(
        x509.SubjectAlternativeName([
            x509.DNSName("server.netsec.lab")
        ]),
        critical=False
    )
    .sign(key, hashes.SHA256())
)

# Save the private key
with open("server.key", "wb") as f:
    f.write(key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.TraditionalOpenSSL,
        encryption_algorithm=serialization.NoEncryption()
    ))

# Save the certificate
with open("server.crt", "wb") as f:
    f.write(cert.public_bytes(
        serialization.Encoding.PEM
    ))

print("Created server.key and server.crt")
