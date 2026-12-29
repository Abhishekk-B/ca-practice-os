"""S3 pre-signed URL generator with local development mock fallback."""
import posixpath
import re
import uuid
from urllib.parse import urlencode

from django.conf import settings

_FILENAME_CLEAN_RE = re.compile(r"[^A-Za-z0-9._-]+")
MAX_PRESIGNED_EXPIRY_SECONDS = 300

_EXECUTABLE_SIGNATURES = (
    b"MZ",              # Windows PE/EXE/DLL
    b"\x7fELF",         # Linux ELF binary
    b"\xca\xfe\xba\xbe", # Mach-O universal / Java class
    b"\xfe\xed\xfa",    # Mach-O
    b"#!",              # Shell script shebang
)

_EXPECTED_MAGIC_PREFIXES: dict[str, tuple[bytes, ...]] = {
    "application/pdf": (b"%PDF-",),
    "image/png": (b"\x89PNG\r\n\x1a\n",),
    "image/jpeg": (b"\xff\xd8\xff",),
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": (b"PK\x03\x04",),
}


def validate_magic_bytes(*, file_bytes: bytes, content_type: str) -> tuple[bool, str]:
    """
    Validate leading magic bytes against claimed content_type and block executables.
    Returns (is_valid, reason).
    """
    if not file_bytes:
        return True, ""

    for sig in _EXECUTABLE_SIGNATURES:
        if file_bytes.startswith(sig):
            return False, "Executable or script file signature is forbidden."

    expected_prefixes = _EXPECTED_MAGIC_PREFIXES.get(content_type)
    if expected_prefixes is not None and not any(
        file_bytes.startswith(prefix) for prefix in expected_prefixes
    ):
        return False, f"File magic bytes do not match claimed content type '{content_type}'."

    return True, ""


def sanitize_filename(filename: str) -> str:
    """Strip path segments and unsafe characters from uploaded filenames."""
    base = posixpath.basename(filename.replace("\\", "/")).strip()
    cleaned = _FILENAME_CLEAN_RE.sub("_", base)
    return cleaned or "document.bin"


def build_quarantine_s3_key(
    *,
    client_org_id: str,
    fy: str,
    document_id: str,
    version_no: int,
    filename: str,
) -> str:
    """Generate a tenant-isolated quarantine object key."""
    safe_name = sanitize_filename(filename)
    safe_fy = _FILENAME_CLEAN_RE.sub("-", fy.strip()) or "unknown-fy"
    return f"quarantine/{client_org_id}/{safe_fy}/{document_id}/v{version_no}/{uuid.uuid4().hex}_{safe_name}"


def generate_presigned_put_url(
    *,
    s3_key: str,
    content_type: str,
    expires_in: int = MAX_PRESIGNED_EXPIRY_SECONDS,
) -> str:
    """Return a short-lived S3 pre-signed PUT URL or local dev mock URL."""
    ttl = min(expires_in, MAX_PRESIGNED_EXPIRY_SECONDS)
    backend_mode = getattr(settings, "DOCUMENT_STORAGE_BACKEND", "mock")

    if backend_mode == "s3":
        import boto3  # type: ignore[import-untyped]

        client = boto3.client(
            "s3",
            region_name=getattr(settings, "AWS_S3_REGION_NAME", "ap-south-1"),
            endpoint_url=getattr(settings, "AWS_S3_ENDPOINT_URL", None),
        )
        return client.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": settings.AWS_STORAGE_BUCKET_NAME,
                "Key": s3_key,
                "ContentType": content_type,
            },
            ExpiresIn=ttl,
        )

    base_url = getattr(settings, "MOCK_S3_BASE_URL", "https://mock-s3.local/ca-practice-os")
    query = urlencode({"method": "PUT", "content_type": content_type, "expires_in": ttl})
    return f"{base_url}/{s3_key}?{query}"


def generate_presigned_get_url(
    *,
    s3_key: str,
    filename: str,
    expires_in: int = MAX_PRESIGNED_EXPIRY_SECONDS,
) -> str:
    """Return a <= 5 minute pre-signed GET URL forcing Content-Disposition: attachment."""
    ttl = min(expires_in, MAX_PRESIGNED_EXPIRY_SECONDS)
    safe_name = sanitize_filename(filename)
    disposition = f'attachment; filename="{safe_name}"'
    backend_mode = getattr(settings, "DOCUMENT_STORAGE_BACKEND", "mock")

    if backend_mode == "s3":
        import boto3  # type: ignore[import-untyped]

        client = boto3.client(
            "s3",
            region_name=getattr(settings, "AWS_S3_REGION_NAME", "ap-south-1"),
            endpoint_url=getattr(settings, "AWS_S3_ENDPOINT_URL", None),
        )
        return client.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": settings.AWS_STORAGE_BUCKET_NAME,
                "Key": s3_key,
                "ResponseContentDisposition": disposition,
            },
            ExpiresIn=ttl,
        )

    base_url = getattr(settings, "MOCK_S3_BASE_URL", "https://mock-s3.local/ca-practice-os")
    query = urlencode(
        {
            "method": "GET",
            "response-content-disposition": disposition,
            "expires_in": ttl,
        }
    )
    return f"{base_url}/{s3_key}?{query}"
