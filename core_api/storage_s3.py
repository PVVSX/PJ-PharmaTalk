"""
S3-compatible object storage for PharmaLog audio files (Tigris by default).

Why S3 and not the Firebase SDK: every provider in this class speaks the same API, so moving
between Tigris, Backblaze B2, Cloudflare R2, a self-hosted MinIO or AWS is an env change, not
a code change. Firebase Storage stays untouched in firebase_config.py for Firestore use.

Switches (PHARMALOG_DISABLE_STORAGE is deliberately separate from PHARMALOG_DISABLE_CLOUD, so
medical records can stay off Firestore while the pharmacist is still allowed to back up audio):
    PHARMALOG_DISABLE_STORAGE = 1 -> every upload refused
                              = 0 -> uploads allowed
                            unset -> follow PHARMALOG_DISABLE_CLOUD
Credentials come from the environment, or from .tigris_credentials in the project root.

Uploading is ALWAYS an explicit pharmacist action (docs/PLAN_CLOUD_UPLOAD.md section 1 and
chapter 3.9 of the report). Nothing in this module may be called from the processing pipeline.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

ROOT = Path(__file__).resolve().parent.parent
CREDENTIALS_FILE = ROOT / ".tigris_credentials"
_REQUIRED = ("PHARMALOG_S3_ENDPOINT", "PHARMALOG_S3_BUCKET", "PHARMALOG_S3_KEY", "PHARMALOG_S3_SECRET")


def _load_credentials_file() -> Dict[str, str]:
    """Read KEY=VALUE lines from .tigris_credentials. The environment always wins."""
    out: Dict[str, str] = {}
    try:
        for line in CREDENTIALS_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            out[k.strip()] = v.strip()
    except OSError:
        pass
    return out


def _setting(name: str, default: str = "") -> str:
    v = os.environ.get(name, "").strip()
    return v or _load_credentials_file().get(name, default).strip()


def storage_disabled() -> bool:
    v = os.environ.get("PHARMALOG_DISABLE_STORAGE", "").strip().lower()
    if v in ("1", "true", "yes"):
        return True
    if v in ("0", "false", "no"):
        return False
    from firebase_config import cloud_disabled  # unset -> follow the Firestore switch
    return cloud_disabled()


def storage_configured() -> bool:
    return all(_setting(k) for k in _REQUIRED)


def storage_status() -> Dict[str, Any]:
    """What the Settings page and /health show. Never returns the secret."""
    return {
        "enabled": not storage_disabled() and storage_configured(),
        "disabled": storage_disabled(),
        "configured": storage_configured(),
        "endpoint": _setting("PHARMALOG_S3_ENDPOINT"),
        "bucket": _setting("PHARMALOG_S3_BUCKET"),
        "missing": [k for k in _REQUIRED if not _setting(k)],
    }


def _client():
    try:
        import boto3
        from botocore.client import Config
    except ImportError as exc:
        raise RuntimeError("ยังไม่ได้ติดตั้งแพ็กเกจ boto3 (pip install boto3)") from exc
    return boto3.client(
        "s3",
        endpoint_url=_setting("PHARMALOG_S3_ENDPOINT"),
        aws_access_key_id=_setting("PHARMALOG_S3_KEY"),
        aws_secret_access_key=_setting("PHARMALOG_S3_SECRET"),
        region_name=_setting("PHARMALOG_S3_REGION", "auto"),
        config=Config(s3={"addressing_style": "virtual"}, retries={"max_attempts": 2}),
    )


def build_key(filename: str, when: Optional[datetime] = None) -> str:
    """recordings/<YYYY-MM>/<filename> so a month's recordings can be found and expired together."""
    when = when or datetime.now(timezone.utc)
    return f"recordings/{when:%Y-%m}/{os.path.basename(filename)}"


def upload_audio(local_path: str, filename: str, consent_id: Optional[str] = None,
                 task_id: Optional[str] = None) -> Dict[str, Any]:
    """Upload one recording. Returns {key, uploaded_at, size_bytes, bucket}. Raises RuntimeError.

    consent_id travels with the object as metadata so a later PDPA erasure request can find
    every file belonging to one consent without consulting the local database.
    """
    if storage_disabled():
        raise RuntimeError("การอัปโหลดไฟล์เสียงถูกปิดอยู่ (PHARMALOG_DISABLE_STORAGE=1)")
    if not storage_configured():
        missing = ", ".join(storage_status()["missing"])
        raise RuntimeError(f"ยังตั้งค่าที่เก็บไฟล์ไม่ครบ ขาด: {missing}")
    p = Path(local_path)
    if not p.is_file():
        raise RuntimeError(f"ไม่พบไฟล์เสียงในเครื่อง: {local_path}")
    key = build_key(filename)
    meta = {"uploaded_by": "pharmacist", "uploaded_at": datetime.now(timezone.utc).isoformat()}
    if consent_id:
        meta["consent_id"] = str(consent_id)
    if task_id:
        meta["task_id"] = str(task_id)
    try:
        _client().upload_file(str(p), _setting("PHARMALOG_S3_BUCKET"), key,
                              ExtraArgs={"Metadata": meta, "ContentType": "audio/wav"})
    except Exception as exc:
        raise RuntimeError(f"อัปโหลดไม่สำเร็จ: {type(exc).__name__}: {exc}") from exc
    return {"key": key, "bucket": _setting("PHARMALOG_S3_BUCKET"),
            "uploaded_at": meta["uploaded_at"], "size_bytes": p.stat().st_size}


def check_connection() -> Dict[str, Any]:
    """Write, read back and delete one tiny object. Used by the setup check, not by the pipeline."""
    if not storage_configured():
        return {"ok": False, "detail": "ตั้งค่าไม่ครบ: " + ", ".join(storage_status()["missing"])}
    key = "_pharmalog_healthcheck.txt"
    bucket = _setting("PHARMALOG_S3_BUCKET")
    try:
        c = _client()
        c.put_object(Bucket=bucket, Key=key, Body=b"ok")
        body = c.get_object(Bucket=bucket, Key=key)["Body"].read()
        c.delete_object(Bucket=bucket, Key=key)
        return {"ok": body == b"ok", "detail": f"เขียน/อ่าน/ลบ ที่ bucket '{bucket}' สำเร็จ"}
    except Exception as exc:
        return {"ok": False, "detail": f"{type(exc).__name__}: {exc}"}
