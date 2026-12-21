"""Requests to the cloud verify the server's TLS certificate.

The mocked cloud doesn't do TLS, so these tests serve the API over HTTPS on
localhost, with a self-signed certificate nothing trusts.
"""

from datetime import UTC, datetime, timedelta
from ipaddress import IPv4Address
import json
import ssl

from aiohttp import ClientConnectorCertificateError, ClientSession, web
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
import pytest

from custom_components.aqua_temp.cloud.api_profile import PROFILES_PATH, ApiProfile
from custom_components.aqua_temp.cloud.api_types import APIParam, APIType
from custom_components.aqua_temp.cloud.client import AquaTempAPI, Credentials

LOCALHOST = "127.0.0.1"


@pytest.fixture
def self_signed_certificate(tmp_path) -> ssl.SSLContext:
    """Server TLS context with a certificate valid for LOCALHOST, but signed by
    no authority, so the only thing wrong with it is that nobody trusts it."""
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, LOCALHOST)])
    now = datetime.now(UTC)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=1))
        .add_extension(
            x509.SubjectAlternativeName([x509.IPAddress(IPv4Address(LOCALHOST))]),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )
    certificate_file = tmp_path / "certificate.pem"
    key_file = tmp_path / "key.pem"
    certificate_file.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    key_file.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )

    context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    context.load_cert_chain(certificate_file, key_file)

    return context


@pytest.fixture
async def untrusted_cloud_url(self_signed_certificate, socket_enabled):
    """Base URL of an HTTPS server presenting the self-signed certificate.

    It serves no routes: a client that skipped verification would get as far as
    a 404, not a certificate error.
    """
    runner = web.AppRunner(web.Application())
    await runner.setup()
    site = web.TCPSite(runner, LOCALHOST, 0, ssl_context=self_signed_certificate)
    await site.start()
    port = runner.addresses[0][1]

    yield f"https://{LOCALHOST}:{port}/crmservice/api"

    await runner.cleanup()


@pytest.fixture
async def client_of_untrusted_cloud(untrusted_cloud_url, device_profiles):
    fields = json.loads((PROFILES_PATH / f"api.{APIType.AquaTemp}.json").read_text())
    untrusted_profile = ApiProfile(
        APIType.AquaTemp, fields | {str(APIParam.URL): untrusted_cloud_url}
    )

    async with ClientSession() as session:
        yield AquaTempAPI(
            session,
            Credentials(username="test@example.com", password="test-password"),
            untrusted_profile,
            device_profiles,
        )


async def test_login_fails_when_the_server_certificate_is_not_trusted(
    client_of_untrusted_cloud,
):
    with pytest.raises(ClientConnectorCertificateError):
        await client_of_untrusted_cloud.initialize(throw_error=True)
