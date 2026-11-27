"""
backend/clip_garage.py
================================================================================
Viral Clipping Studio 4.0 - Clip Garage & IST Schedule Manager

Manages the persistent catalog of captured, reviewed, and ready-to-post clips.
Stores records in workspace/clip_garage/garage_index.json.
Supports:
  - Filtering by status (ready_to_post, needs_review, scheduled, posted, archived)
  - Filtering by mood (Hype, Funny, Clutch, Fail, Shock)
  - Virality score, aspect ratio badge, top reactions, editable caption & hashtags
  - One-click Approve & Queue for IST Publish
  - Auto-seeding initial high-quality records from ready_to_upload/ and workspace
  - Dual-audio link (YouTube Master + Instagram Clean Master)
================================================================================
"""

import os
import re
import sys
import json
import time
import shutil
import threading
import urllib.parse
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

from backend.config import WORKSPACE_DIR, READY_TO_UPLOAD_DIR, OUTPUT_DIR, BASE_DIR

GARAGE_DIR = WORKSPACE_DIR / "clip_garage"
GARAGE_DIR.mkdir(parents=True, exist_ok=True)
GARAGE_INDEX_FILE = GARAGE_DIR / "garage_index.json"
GARAGE_DELETED_FILE = GARAGE_DIR / "deleted_paths.json"
_GARAGE_LOCK = threading.RLock()


def _encode_media_url(prefix: str, rel_path: Any) -> str:
    """Percent-encodes each path segment so nested video_folder/filename URLs never break on '#' or spaces."""
    rel_posix = str(rel_path).replace("\\", "/").strip("/")
    encoded_parts = [urllib.parse.quote(seg, safe="") for seg in rel_posix.split("/") if seg]
    return f"{prefix.rstrip('/')}/{'/'.join(encoded_parts)}"


def _relative_ready_path(file_path: Path) -> str:
    """Returns POSIX relative path inside READY_TO_UPLOAD_DIR if contained, else basename."""
    try:
        rel = file_path.resolve().relative_to(READY_TO_UPLOAD_DIR.resolve())
        return "/".join(rel.parts)
    except Exception:
        return file_path.name


def _extract_video_folder(file_path: Path, meta_data: Optional[Dict[str, Any]] = None) -> str:
    """Extracts the per-video subfolder name under READY_TO_UPLOAD_DIR, or '' for flat root files."""
    if isinstance(meta_data, dict):
        vf = str(meta_data.get("video_folder") or "").strip()
        if vf:
            return vf
    try:
        rel = file_path.resolve().relative_to(READY_TO_UPLOAD_DIR.resolve())
        if len(rel.parts) >= 2:
            return rel.parts[0]
    except Exception:
        pass
    return ""


def _is_valid_companion_url(url_val: str) -> bool:
    """Rejects malformed URLs (missing hostname, unmatched IPv6 brackets, bad ports) and bad schemes."""
    try:
        parsed = urllib.parse.urlparse(url_val)
        _ = parsed.port
    except ValueError:
        return False
    if url_val.startswith("/media/"):
        return not parsed.scheme and not parsed.netloc
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc or not parsed.hostname:
        return False
    host = parsed.hostname
    if len(host) > 253 or any(ch.isspace() or ord(ch) < 32 for ch in host):
        return False
    import ipaddress
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        pass
    try:
        ascii_host = host.encode("idna").decode("ascii").rstrip(".")
    except UnicodeError:
        return False
    if not ascii_host or ".." in ascii_host:
        return False
    return all(
        bool(re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9\-]{0,61}[A-Za-z0-9])?", lbl))
        for lbl in ascii_host.split(".")
    )


def _resolve_portable_master_path(raw_path: Any) -> Optional[Path]:
    """Resolves managed ready_to_upload masters (flat or nested video_folder) portably across checkouts/OSes."""
    if not raw_path:
        return None
    raw_str = str(raw_path).strip()
    if not raw_str:
        return None
    native_p = Path(raw_str)
    try:
        if native_p.is_file():
            return native_p.resolve()
    except Exception:
        pass
    from pathlib import PureWindowsPath
    if "\\" in raw_str or re.match(r"^[A-Za-z]:", raw_str):
        parts = PureWindowsPath(raw_str).parts
    else:
        parts = native_p.parts
    ready_base = READY_TO_UPLOAD_DIR.resolve()
    for idx in range(len(parts) - 2, -1, -1):
        if parts[idx].lower() == "ready_to_upload":
            sub_parts = [p for p in parts[idx + 1:] if p and p not in (".", "..")]
            if sub_parts:
                cand = (ready_base.joinpath(*sub_parts)).resolve()
                try:
                    cand.relative_to(ready_base)
                    return cand
                except ValueError:
                    pass
            break
    try:
        return native_p.resolve()
    except Exception:
        return None


def _norm_deleted_path_key(raw_path: Any) -> Optional[str]:
    """Normalizes a path into a canonical key for removal tombstones (portable for managed masters)."""
    resolved = _resolve_portable_master_path(raw_path)
    if resolved is None:
        return None
    try:
        return os.path.normcase(str(resolved))
    except Exception:
        return None


def _load_deleted_paths_unlocked() -> Tuple[bool, set[str]]:
    """
    Loads persisted removed master path markers (caller holds _GARAGE_LOCK).
    Returns (True, set) when missing or valid JSON list, and (False, set) on read/parse error
    so transient failures never erase or bypass deletion tombstones.
    """
    del_file = GARAGE_INDEX_FILE.parent / "deleted_paths.json"
    if not del_file.exists():
        return True, set()
    try:
        data = json.loads(del_file.read_text(encoding="utf-8-sig"))
        if not isinstance(data, list):
            return False, set()
        valid_keys: set[str] = set()
        for item in data:
            if not isinstance(item, str) or not item.strip():
                return False, set()
            k = _norm_deleted_path_key(item)
            if not k:
                return False, set()
            valid_keys.add(k)
        return True, valid_keys
    except Exception as err:
        print(f"[ClipGarage] Error reading deletion markers: {err}")
        return False, set()


def _recover_pending_garage_tx_unlocked() -> None:
    """Completes any interrupted catalog+tombstone transaction before reading or discovery."""
    idx_file = GARAGE_INDEX_FILE
    del_file = idx_file.parent / "deleted_paths.json"
    tx_file = idx_file.parent / ".garage_tx.json"
    if not tx_file.exists():
        return
    tx_data = json.loads(tx_file.read_text(encoding="utf-8-sig"))
    if not isinstance(tx_data, dict):
        raise ValueError("Corrupt pending garage transaction journal")
    tx_state = str(tx_data.get("state") or "pending").lower()
    if tx_state == "finalized":
        # Prior commit already persisted both files durably; retry cleanup without blocking reads or replaying.
        try:
            tx_file.unlink(missing_ok=True)
            _fsync_dir(idx_file.parent, strict=False)
        except Exception as fin_err:
            print(f"[ClipGarage] Notice: finalized journal cleanup deferred: {fin_err}")
        return
    if tx_state == "rolled_back":
        # Rollback already restored prior state cleanly before journal removal; never replay forward.
        tx_file.unlink(missing_ok=True)
        _fsync_dir(idx_file.parent, strict=True)
        return
    if tx_state == "rolling_back":
        if "prev_idx_b64" not in tx_data or "prev_del_b64" not in tx_data:
            raise ValueError("Corrupt rolling_back garage journal: missing rollback snapshot keys")
        import base64

        def _decode_snapshot(raw_val: Any, name: str) -> Optional[bytes]:
            if raw_val is None:
                return None
            if not isinstance(raw_val, str):
                raise ValueError(f"Invalid rollback snapshot type for {name}")
            return base64.b64decode(raw_val, validate=True)

        prev_idx_bytes = _decode_snapshot(tx_data["prev_idx_b64"], "prev_idx_b64")
        prev_del_bytes = _decode_snapshot(tx_data["prev_del_b64"], "prev_del_b64")
        tid = threading.get_ident()
        if prev_del_bytes is None:
            del_file.unlink(missing_ok=True)
        else:
            tmp_del = del_file.with_name(f".{del_file.name}.{tid}.rb")
            with open(tmp_del, "wb") as df:
                df.write(prev_del_bytes)
                df.flush()
                os.fsync(df.fileno())
            os.replace(tmp_del, del_file)
        if prev_idx_bytes is None:
            idx_file.unlink(missing_ok=True)
        else:
            tmp_idx = idx_file.with_name(f".{idx_file.name}.{tid}.rb")
            with open(tmp_idx, "wb") as rf:
                rf.write(prev_idx_bytes)
                rf.flush()
                os.fsync(rf.fileno())
            os.replace(tmp_idx, idx_file)
        _fsync_dir(idx_file.parent, strict=True)
        tx_file.unlink(missing_ok=True)
        _fsync_dir(idx_file.parent, strict=True)
        return
    if tx_state not in ("pending", "committed") or not isinstance(tx_data.get("records"), list):
        raise ValueError(f"Unknown or corrupt garage transaction state '{tx_state}'")

    import hashlib

    def _file_matches_sha256(path: Path, expected_hex: Optional[str]) -> bool:
        if not expected_hex or not isinstance(expected_hex, str) or not path.is_file():
            return False
        try:
            return hashlib.sha256(path.read_bytes()).hexdigest() == expected_hex
        except Exception:
            return False

    exp_idx_sha = tx_data.get("idx_sha256")
    exp_del_sha = tx_data.get("del_sha256")
    needs_del_check = isinstance(tx_data.get("deleted"), list)
    already_durable = (
        _file_matches_sha256(idx_file, exp_idx_sha)
        and (not needs_del_check or _file_matches_sha256(del_file, exp_del_sha))
    )
    if already_durable:
        _fsync_dir(idx_file.parent, strict=True)
        try:
            tx_file.unlink(missing_ok=True)
            _fsync_dir(idx_file.parent, strict=True)
        except Exception as cleanup_err:
            if tx_file.exists():
                _write_journal_state_unlocked(tx_file, threading.get_ident(), {"state": "finalized", "records": []})
            print(f"[ClipGarage] Notice: committed journal cleanup deferred: {cleanup_err}")
        return

    tid = threading.get_ident()
    if needs_del_check:
        tmp_del = del_file.with_name(f".{del_file.name}.{tid}.rec")
        with open(tmp_del, "w", encoding="utf-8") as df:
            json.dump(sorted({str(x) for x in tx_data["deleted"]}), df, indent=2, ensure_ascii=False)
            df.flush()
            os.fsync(df.fileno())
        os.replace(tmp_del, del_file)
    tmp_idx = idx_file.with_name(f".{idx_file.name}.{tid}.rec")
    with open(tmp_idx, "w", encoding="utf-8") as rf:
        json.dump(tx_data["records"], rf, indent=2, ensure_ascii=False)
        rf.flush()
        os.fsync(rf.fileno())
    os.replace(tmp_idx, idx_file)
    _fsync_dir(idx_file.parent, strict=True)
    try:
        tx_file.unlink(missing_ok=True)
        _fsync_dir(idx_file.parent, strict=True)
    except Exception as rec_cleanup_err:
        if tx_file.exists():
            _write_journal_state_unlocked(tx_file, tid, {"state": "finalized", "records": []})
        print(f"[ClipGarage] Notice: recovered commit journal cleanup deferred: {rec_cleanup_err}")


def _fsync_dir(dir_path: Path, strict: bool = False) -> None:
    """
    Directory entry durability barrier after atomic file renames.
    When strict=True, raises on durability failures (except native Windows O_RDONLY directory limitation).
    """
    if not hasattr(os, "O_RDONLY"):
        return
    try:
        dir_fd = os.open(str(dir_path), os.O_RDONLY)
    except PermissionError:
        # Native Windows does not allow os.open() with O_RDONLY on directory descriptors.
        if os.name == "nt":
            return
        if strict:
            raise
        return
    except Exception:
        if strict:
            raise
        return
    try:
        os.fsync(dir_fd)
    except Exception:
        if strict:
            raise
    finally:
        os.close(dir_fd)


def _write_journal_state_unlocked(tx_file: Path, tid: int, payload: Dict[str, Any]) -> bool:
    """Atomically and durably persists a transaction journal state update before restore/return."""
    rb_tx = tx_file.with_name(f".{tx_file.name}.{tid}.state")
    try:
        with open(rb_tx, "w", encoding="utf-8") as rbf:
            json.dump(payload, rbf, indent=2)
            rbf.flush()
            os.fsync(rbf.fileno())
        os.replace(rb_tx, tx_file)
        _fsync_dir(tx_file.parent, strict=True)
        return True
    except Exception:
        try:
            rb_tx.unlink(missing_ok=True)
        except Exception:
            pass
        return False


def _has_replayable_pending_journal_unlocked() -> bool:
    """Returns True when an unretired replayable WAL journal remains on disk."""
    tx_file = GARAGE_INDEX_FILE.parent / ".garage_tx.json"
    if not tx_file.exists():
        return False
    try:
        tx_data = json.loads(tx_file.read_text(encoding="utf-8-sig"))
        return str((tx_data or {}).get("state") or "pending").lower() in ("pending", "committed")
    except Exception:
        return True


def _retire_or_reject_pending_journal_unlocked() -> None:
    """Ensures no replayable pending WAL journal remains before any index write, or raises a storage error."""
    tx_file = GARAGE_INDEX_FILE.parent / ".garage_tx.json"
    if tx_file.exists():
        _recover_pending_garage_tx_unlocked()
        if _has_replayable_pending_journal_unlocked():
            raise RuntimeError(
                "Garage storage locked: existing pending transaction journal could not be retired before write."
            )


def _commit_catalog_and_tombstones_unlocked(
    records: List[Dict[str, Any]],
    deleted_keys: Optional[set[str]] = None,
) -> None:
    """
    Atomically commits catalog index and optional deletion-tombstone changes together as one
    crash-recoverable WAL transaction (.garage_tx.json) + durable rollback protocol.
    """
    import base64

    idx_file = GARAGE_INDEX_FILE
    del_file = idx_file.parent / "deleted_paths.json"
    tx_file = idx_file.parent / ".garage_tx.json"
    idx_file.parent.mkdir(parents=True, exist_ok=True)
    _retire_or_reject_pending_journal_unlocked()

    tid = threading.get_ident()
    tmp_tx = idx_file.with_name(f".{tx_file.name}.{tid}.tmp")
    tmp_idx = idx_file.with_name(f".{idx_file.name}.{tid}.tmp")
    tmp_del = del_file.with_name(f".{del_file.name}.{tid}.tmp") if deleted_keys is not None else None

    prev_idx_bytes: Optional[bytes] = None
    prev_del_bytes: Optional[bytes] = None
    tx_committed = False
    idx_swapped = False
    del_swapped = False
    commit_durable = False

    import hashlib

    try:
        idx_bytes = json.dumps(records, indent=2, ensure_ascii=False).encode("utf-8")
        tx_payload: Dict[str, Any] = {
            "state": "pending",
            "records": records,
            "idx_sha256": hashlib.sha256(idx_bytes).hexdigest(),
        }
        del_bytes: Optional[bytes] = None
        if deleted_keys is not None:
            sorted_del = sorted(deleted_keys)
            del_bytes = json.dumps(sorted_del, indent=2, ensure_ascii=False).encode("utf-8")
            tx_payload["deleted"] = sorted_del
            tx_payload["del_sha256"] = hashlib.sha256(del_bytes).hexdigest()
        with open(tmp_tx, "w", encoding="utf-8") as tf:
            json.dump(tx_payload, tf, indent=2, ensure_ascii=False)
            tf.flush()
            os.fsync(tf.fileno())

        with open(tmp_idx, "wb") as f:
            f.write(idx_bytes)
            f.flush()
            os.fsync(f.fileno())
        if tmp_del is not None and del_bytes is not None:
            with open(tmp_del, "wb") as f_del:
                f_del.write(del_bytes)
                f_del.flush()
                os.fsync(f_del.fileno())

        if idx_file.exists():
            prev_idx_bytes = idx_file.read_bytes()
        if del_file.exists():
            prev_del_bytes = del_file.read_bytes()

        os.replace(tmp_tx, tx_file)
        tx_committed = True
        _fsync_dir(idx_file.parent, strict=True)
        os.replace(tmp_idx, idx_file)
        idx_swapped = True
        if tmp_del is not None:
            os.replace(tmp_del, del_file)
            del_swapped = True
        _fsync_dir(idx_file.parent, strict=True)
        commit_durable = True
    except Exception as err:
        for tmp_f in (tmp_tx, tmp_idx, tmp_del):
            if tmp_f is not None:
                try:
                    tmp_f.unlink(missing_ok=True)
                except Exception:
                    pass
        # Establish a durable rolling_back recovery record BEFORE restoring either file so partial restore is recoverable
        rollback_ok = True
        recovery_prepared = True
        if tx_committed and (idx_swapped or del_swapped):
            rb_payload: Dict[str, Any] = {
                "state": "rolling_back",
                "prev_idx_b64": base64.b64encode(prev_idx_bytes).decode("ascii") if prev_idx_bytes is not None else None,
                "prev_del_b64": base64.b64encode(prev_del_bytes).decode("ascii") if prev_del_bytes is not None else None,
            }
            recovery_prepared = _write_journal_state_unlocked(tx_file, tid, rb_payload)
            if not recovery_prepared:
                rollback_ok = False
        if recovery_prepared and idx_swapped:
            try:
                if prev_idx_bytes is not None:
                    rb_idx = idx_file.with_name(f".{idx_file.name}.{tid}.rb")
                    with open(rb_idx, "wb") as rf:
                        rf.write(prev_idx_bytes)
                        rf.flush()
                        os.fsync(rf.fileno())
                    os.replace(rb_idx, idx_file)
                else:
                    idx_file.unlink(missing_ok=True)
            except Exception as rb_err:
                rollback_ok = False
                print(f"[ClipGarage] Catalog rollback incomplete ({rb_err}); keeping recovery journal.")
        if recovery_prepared and del_swapped:
            try:
                if prev_del_bytes is not None:
                    rb_del = del_file.with_name(f".{del_file.name}.{tid}.rb")
                    with open(rb_del, "wb") as df:
                        df.write(prev_del_bytes)
                        df.flush()
                        os.fsync(df.fileno())
                    os.replace(rb_del, del_file)
                else:
                    del_file.unlink(missing_ok=True)
            except Exception as rb_err:
                rollback_ok = False
                print(f"[ClipGarage] Tombstone rollback incomplete ({rb_err}); keeping recovery journal.")
        if rollback_ok and (idx_swapped or del_swapped):
            try:
                _fsync_dir(idx_file.parent, strict=True)
            except Exception as rb_sync_err:
                rollback_ok = False
                print(f"[ClipGarage] Rollback dir sync failed ({rb_sync_err}); keeping recovery journal.")
        journal_neutralized = True
        if tx_committed:
            if rollback_ok:
                try:
                    tx_file.unlink(missing_ok=True)
                    _fsync_dir(idx_file.parent, strict=True)
                except Exception:
                    journal_neutralized = _write_journal_state_unlocked(
                        tx_file, tid, {"state": "rolled_back", "records": []}
                    )
            else:
                journal_neutralized = False
        if not rollback_ok or not journal_neutralized:
            raise RuntimeError(
                f"Garage transaction outcome indeterminate (rollback_ok={rollback_ok}, journal_neutralized={journal_neutralized}): {err}"
            ) from err
        print(f"[ClipGarage] Transaction commit error (rolled back cleanly): {err}")
        raise

    # Phase 2: Both replacements are durable on disk; clean up journal without blocking future Garage ops
    if commit_durable:
        try:
            tx_file.unlink(missing_ok=True)
            _fsync_dir(idx_file.parent, strict=True)
        except Exception as cleanup_err:
            if tx_file.exists():
                _write_journal_state_unlocked(tx_file, tid, {"state": "finalized", "records": []})
            print(f"[ClipGarage] Warning: post-commit journal cleanup deferred (finalized): {cleanup_err}")


def _log_garage(msg: str):
    print(f"[ClipGarage] {msg}")
    try:
        from backend.studio_server import log_studio
        log_studio("GARAGE", msg)
    except Exception:
        pass


def _load_garage_index() -> List[Dict[str, Any]]:
    """Loads all garage records from workspace/clip_garage/garage_index.json, auto-syncing ready_to_upload/."""
    with _GARAGE_LOCK:
        return _load_garage_index_unlocked()


def _load_garage_index_unlocked(discover: bool = True, strict_read: bool = False) -> List[Dict[str, Any]]:
    """Internal unlocked loader; caller must hold _GARAGE_LOCK."""
    _recover_pending_garage_tx_unlocked()
    existing_records: List[Dict[str, Any]] = []
    if GARAGE_INDEX_FILE.exists():
        try:
            with open(GARAGE_INDEX_FILE, "r", encoding="utf-8-sig") as f:
                data = json.load(f)
            if not isinstance(data, list):
                raise ValueError("Garage index root is not a JSON list")
            for r in data:
                if not isinstance(r, dict):
                    continue
                v_path = r.get("video_path")
                if not v_path or not Path(str(v_path)).stem.endswith("_ig_clean"):
                    existing_records.append(r)
        except Exception as e:
            print(f"[ClipGarage] Error loading existing index: {e}")
            raise RuntimeError(f"Garage index '{GARAGE_INDEX_FILE.name}' is unreadable or corrupt: {e}") from e

    if not discover:
        return existing_records

    # Reconcile portable master paths against READY_TO_UPLOAD_DIR and build O(1) lookup maps
    from pathlib import PureWindowsPath
    resolved_rec_map: Dict[Path, Dict[str, Any]] = {}
    known_ids = set()

    def _repair_generated_master_url_if_needed(rec_obj: Dict[str, Any], master_path: Path) -> None:
        cur_vurl = rec_obj.get("video_url")
        if rec_obj.get("video_url_user_override") or ("video_url" in rec_obj and cur_vurl is None):
            return
        rel_master = _relative_ready_path(master_path)
        master_name = master_path.name
        encoded_expected = _encode_media_url("/media/ready_to_upload", rel_master)
        is_generated_or_empty = (
            not cur_vurl
            or (
                isinstance(cur_vurl, str)
                and (cur_vurl.startswith("/media/ready_to_upload/") or cur_vurl.startswith("/ready_to_upload/"))
                and (
                    cur_vurl.rsplit("/", 1)[-1] == master_name
                    or urllib.parse.unquote(urllib.parse.urlparse(cur_vurl).path.rsplit("/", 1)[-1]) == master_name
                )
            )
        )
        if is_generated_or_empty and cur_vurl != encoded_expected:
            rec_obj["video_url"] = encoded_expected

    for r in existing_records:
        if r.get("clip_id"):
            known_ids.add(r["clip_id"])
        rv_raw = r.get("video_path")
        master_exists = False
        if rv_raw:
            rv_str = str(rv_raw)
            rv_path = Path(rv_str)
            portable_cand = _resolve_portable_master_path(rv_str)
            if portable_cand is not None and portable_cand.is_file():
                master_exists = True
                if str(portable_cand) != rv_str:
                    r["video_path"] = str(portable_cand)
                _repair_generated_master_url_if_needed(r, portable_cand)
                vf = _extract_video_folder(portable_cand)
                if vf and not r.get("video_folder"):
                    r["video_folder"] = vf
                if r.get("thumbnail_path") and not Path(str(r["thumbnail_path"])).is_file():
                    t_raw = str(r["thumbnail_path"])
                    t_name = PureWindowsPath(t_raw).name if ("\\" in t_raw or re.match(r"^[A-Za-z]:", t_raw)) else Path(t_raw).name
                    t_cand = (portable_cand.parent / t_name) if t_name else None
                    if t_cand is None or not t_cand.is_file():
                        t_cand = (READY_TO_UPLOAD_DIR / t_name) if t_name else None
                    if t_cand is not None and t_cand.is_file():
                        r["thumbnail_path"] = str(t_cand)
                try:
                    resolved_rec_map.setdefault(portable_cand.resolve(), r)
                except Exception:
                    pass
            elif rv_path.is_file():
                master_exists = True
                _repair_generated_master_url_if_needed(r, rv_path)
                try:
                    resolved_rec_map.setdefault(rv_path.resolve(), r)
                except Exception:
                    pass
            else:
                try:
                    resolved_rec_map.setdefault(rv_path.resolve(), r)
                except Exception:
                    pass
        r["media_available"] = bool(master_exists)
    deleted_ok, deleted_paths = _load_deleted_paths_unlocked()
    if not deleted_ok:
        # Unreadable deletion file: skip discovery rather than restoring deleted masters.
        return existing_records

    # Dynamically scan ready_to_upload/ (recursively across per-video folders + flat fallback)
    new_added = False
    ready_with_mtime: List[Tuple[float, Path]] = []
    ready_base_res = READY_TO_UPLOAD_DIR.resolve()
    for p in READY_TO_UPLOAD_DIR.rglob("*.mp4"):
        try:
            rel_parts = p.resolve().relative_to(ready_base_res).parts
        except ValueError:
            continue
        if any(part.lower() == "capcut_drafts" or part.startswith(".") for part in rel_parts):
            continue
        if (
            not p.stem.endswith("_ig_clean")
            and not p.stem.lower().startswith(("test_", "sample_"))
            and "_test_" not in p.stem.lower()
        ):
            try:
                ready_with_mtime.append((os.path.getmtime(p), p))
            except FileNotFoundError:
                continue
    ready_with_mtime.sort(key=lambda item: item[0], reverse=True)
    ready_files = [p for _, p in ready_with_mtime]

    def _resolve_local_media_url(url_val: str) -> Tuple[bool, Optional[Path]]:
        """Resolves supported origin-less local /media/... or /ready_to_upload/... URLs using containment rules."""
        try:
            parsed_url = urllib.parse.urlparse(url_val)
        except ValueError:
            # Malformed stored URL — preserve catalog listing and let update API repair/clear it
            return (False, None)
        if parsed_url.scheme or parsed_url.netloc:
            return (False, None)
        parsed_path = urllib.parse.unquote(parsed_url.path)
        for prefix, base_dir in (
            ("/media/output/", OUTPUT_DIR),
            ("/media/ready_to_upload/", READY_TO_UPLOAD_DIR),
            ("/ready_to_upload/", READY_TO_UPLOAD_DIR),
        ):
            if parsed_path.startswith(prefix):
                rel = parsed_path[len(prefix):].lstrip("/")
                base_res = base_dir.resolve()
                cand = (base_res / rel).resolve()
                try:
                    cand.relative_to(base_res)
                except ValueError:
                    return (True, None)
                return (True, cand)
        return (False, None)

    def _find_exact_thumb_candidate(stem: str, parent_dir: Path) -> Optional[Path]:
        """Exact full-stem thumbnail lookup checking *_thumb.jpg before *.jpg inside clip's folder."""
        for cand_name in (f"{stem}_thumb.jpg", f"{stem}.jpg"):
            cand_p = parent_dir / cand_name
            if cand_p.is_file():
                return cand_p
        return None

    for mp4 in ready_files:
        mp4_res = mp4.resolve()
        mp4_dir = mp4.parent
        del_key = _norm_deleted_path_key(mp4_res)
        rec = resolved_rec_map.get(mp4_res)
        if rec is None and del_key and del_key in deleted_paths:
            continue
        if rec is not None:
            # Reconcile companion files (clean export, thumbnail, video_folder) for indexed records
            clip_stem = mp4.stem
            ig_clean_cand = mp4_dir / f"{clip_stem}_ig_clean.mp4"
            thumb_cand = _find_exact_thumb_candidate(clip_stem, mp4_dir)
            meta_cand = mp4_dir / f"{clip_stem}_meta.json"
            m_data_existing: Dict[str, Any] = {}
            if meta_cand.is_file():
                try:
                    loaded_m = json.loads(meta_cand.read_text(encoding="utf-8-sig"))
                    if isinstance(loaded_m, dict):
                        m_data_existing = loaded_m
                except Exception:
                    m_data_existing = {}

            vf_val = _extract_video_folder(mp4, m_data_existing)
            if vf_val and rec.get("video_folder") != vf_val:
                rec["video_folder"] = vf_val
                new_added = True
            for meta_key in ("source_title", "source_url", "video_id", "source_id"):
                m_val = m_data_existing.get(meta_key)
                if isinstance(m_val, str) and m_val.strip() and not rec.get(meta_key):
                    rec[meta_key] = m_val.strip()
                    new_added = True

            # Reconcile ig_clean: keep user overrides, external/malformed URLs, & explicit None clears
            has_ig_key = "ig_clean_url" in rec
            current_ig = rec.get("ig_clean_url")
            expected_ig_url = _encode_media_url("/media/ready_to_upload", _relative_ready_path(ig_clean_cand)) if ig_clean_cand.is_file() else ""
            if rec.get("ig_clean_url_user_override"):
                pass
            elif isinstance(current_ig, str) and current_ig:
                is_local, local_ig_path = _resolve_local_media_url(current_ig)
                if is_local and (local_ig_path is None or not local_ig_path.is_file()):
                    rec["ig_clean_url"] = expected_ig_url
                    new_added = True
            elif has_ig_key and current_ig is None:
                pass
            elif current_ig is not None and not isinstance(current_ig, str):
                rec["ig_clean_url"] = expected_ig_url
                new_added = True
            elif ig_clean_cand.is_file():
                rec["ig_clean_url"] = expected_ig_url
                new_added = True

            # Reconcile thumbnail: keep user overrides, external/malformed URLs, & explicit None clears
            has_thumb_key = "thumbnail_url" in rec
            current_thumb = rec.get("thumbnail_url")
            expected_thumb_url = _encode_media_url("/media/ready_to_upload", _relative_ready_path(thumb_cand)) if thumb_cand is not None else ""
            if rec.get("thumbnail_url_user_override"):
                pass
            elif isinstance(current_thumb, str) and current_thumb:
                is_local, local_thumb_path = _resolve_local_media_url(current_thumb)
                if is_local and (local_thumb_path is None or not local_thumb_path.is_file()):
                    if thumb_cand is not None:
                        rec["thumbnail_url"] = expected_thumb_url
                        rec["thumbnail_path"] = str(thumb_cand)
                    else:
                        rec["thumbnail_url"] = ""
                        rec["thumbnail_path"] = ""
                    new_added = True
            elif has_thumb_key and current_thumb is None:
                pass
            elif current_thumb is not None and not isinstance(current_thumb, str):
                rec["thumbnail_url"] = expected_thumb_url
                rec["thumbnail_path"] = str(thumb_cand) if thumb_cand is not None else ""
                new_added = True
            elif thumb_cand is not None:
                rec["thumbnail_url"] = expected_thumb_url
                rec["thumbnail_path"] = str(thumb_cand)
                new_added = True

            # Refresh title/duration/layout/score from freshly rendered _meta.json if present
            if m_data_existing:
                if m_data_existing.get("title") and rec.get("title") != m_data_existing["title"]:
                    rec["title"] = m_data_existing["title"]
                    new_added = True
                if m_data_existing.get("layout_mode") and rec.get("aspect_ratio") != m_data_existing["layout_mode"]:
                    rec["aspect_ratio"] = m_data_existing["layout_mode"]
                    new_added = True
                m_dur = m_data_existing.get("duration_sec") or m_data_existing.get("duration")
                if m_dur is not None and float(m_dur) > 0 and rec.get("duration") != float(m_dur):
                    rec["duration"] = float(m_dur)
                    new_added = True
            continue

        clip_stem = mp4.stem
        thumb_cand = _find_exact_thumb_candidate(clip_stem, mp4_dir)

        thumb_url = _encode_media_url("/media/ready_to_upload", _relative_ready_path(thumb_cand)) if thumb_cand is not None else ""
        thumb_path_str = str(thumb_cand) if thumb_cand is not None else ""
        video_url = _encode_media_url("/media/ready_to_upload", _relative_ready_path(mp4))

        # Check IG clean pair
        ig_clean_cand = mp4_dir / f"{clip_stem}_ig_clean.mp4"
        ig_clean_url = _encode_media_url("/media/ready_to_upload", _relative_ready_path(ig_clean_cand)) if ig_clean_cand.is_file() else ""

        # Check metadata JSON
        meta_cand = mp4_dir / f"{clip_stem}_meta.json"
        title = f"High-Energy Viral Edit ({clip_stem})"
        caption = "Wait for the end! 🔥 #Gaming #Viral #Shorts"
        creator_name = "gamerfleet"
        creator_display = "GamerFleet"
        hashtags = ["#Gaming", "#Viral", "#Shorts", "#Trending"]
        virality = 94
        mood = "Clutch" if ("phonk" in clip_stem.lower() or "clutch" in clip_stem.lower()) else "Funny"
        aspect_ratio = "9:16_split" if ("split" in clip_stem.lower() or "banter" in clip_stem.lower()) else "16:9_cinema"
        clip_duration = 16.0
        video_folder = _extract_video_folder(mp4)
        source_title = ""
        source_url = ""
        source_id = ""

        if meta_cand.exists():
            try:
                with open(meta_cand, "r", encoding="utf-8-sig") as mf:
                    m_data = json.load(mf)
                    title = m_data.get("title") or m_data.get("viral_title") or title
                    caption = m_data.get("caption") or m_data.get("social_caption") or caption
                    creator_name = m_data.get("creator_name", creator_name)
                    creator_display = m_data.get("creator", creator_display)
                    hashtags = m_data.get("hashtags", hashtags)
                    virality = int(m_data.get("virality_score", virality))
                    mood = m_data.get("mood") or mood
                    aspect_ratio = m_data.get("layout_mode") or aspect_ratio
                    video_folder = str(m_data.get("video_folder") or video_folder).strip()
                    source_title = str(m_data.get("source_title") or "").strip()
                    source_url = str(m_data.get("source_url") or "").strip()
                    source_id = str(m_data.get("source_id") or m_data.get("video_id") or "").strip()
                    m_dur = m_data.get("duration_sec") or m_data.get("duration")
                    if m_dur is not None:
                        clip_duration = float(m_dur)
            except Exception:
                pass

        if not source_title and video_folder:
            source_title = video_folder.replace("_", " ")

        if clip_duration == 16.0:
            try:
                from backend.render_qa_gate import get_media_duration
                clip_duration = round(get_media_duration(mp4), 2)
            except Exception:
                pass

        cid = f"garage_{clip_stem}"
        if cid in known_ids:
            if video_folder:
                cid = f"garage_{video_folder}_{clip_stem}"
            if cid in known_ids:
                cid = f"garage_{clip_stem}_{int(time.time())}"

        new_record = {
            "clip_id": cid,
            "title": title,
            "creator": creator_display,
            "creator_name": creator_name,
            "stream_title": source_title or "GTA V RP & Esports Live Highlights",
            "game": "GTA V",
            "status": "ready_to_post",
            "mood": mood,
            "virality_score": virality,
            "aspect_ratio": aspect_ratio,
            "top_reactions": ["W", "OP", "BHAI", "LMAO"],
            "caption": caption,
            "hashtags": hashtags,
            "video_folder": video_folder,
            "source_title": source_title,
            "source_url": source_url,
            "source_id": source_id,
            "video_id": source_id,
            "video_path": str(mp4),
            "video_url": video_url,
            "ig_clean_url": ig_clean_url,
            "thumbnail_path": thumb_path_str,
            "thumbnail_url": thumb_url,
            "duration": clip_duration,
            "created_at": datetime.now().isoformat(),
            "created_time_str": datetime.now().strftime("%I:%M %p IST"),
            "scheduled_slot": "18:00 IST - Prime Evening Slot",
            "job_id": f"job_{clip_stem}"
        }

        existing_records.insert(0, new_record)
        resolved_rec_map[mp4_res] = new_record
        known_ids.add(cid)
        new_added = True

    for rec in existing_records:
        rv_str = str(rec.get("video_path") or "")
        rec["media_available"] = bool(rv_str and Path(rv_str).is_file())

    if new_added:
        # Reconciliation on GET/load is best-effort and must not persist if a replayable journal remains unretired.
        if _has_replayable_pending_journal_unlocked():
            print("[ClipGarage] Reconciliation save skipped: unretired replayable journal on disk.")
        else:
            try:
                _save_garage_index(existing_records)
            except Exception as rec_err:
                print(f"[ClipGarage] Best-effort reconciliation save skipped: {rec_err}")

    return existing_records


def _strip_transient_fields(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Strips runtime-only derived fields (like media_available) before persisting catalog JSON."""
    cleaned: List[Dict[str, Any]] = []
    for rec in records:
        if "media_available" in rec:
            copy_r = dict(rec)
            copy_r.pop("media_available", None)
            cleaned.append(copy_r)
        else:
            cleaned.append(rec)
    return cleaned


def _save_garage_index(records: List[Dict[str, Any]]):
    """Atomically and durably persists garage records to workspace/clip_garage/garage_index.json."""
    GARAGE_DIR.mkdir(parents=True, exist_ok=True)
    _retire_or_reject_pending_journal_unlocked()
    tmp_path = GARAGE_INDEX_FILE.with_name(f".{GARAGE_INDEX_FILE.name}.{threading.get_ident()}.tmp")
    persisted = _strip_transient_fields(records)
    replaced = False
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(persisted, f, indent=2, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, GARAGE_INDEX_FILE)
        replaced = True
        _fsync_dir(GARAGE_INDEX_FILE.parent, strict=True)
    except Exception as e:
        if not replaced:
            tmp_path.unlink(missing_ok=True)
            print(f"[ClipGarage] Error saving index (prior catalog intact): {e}")
            raise
        raise RuntimeError(
            f"Garage index save outcome indeterminate (index replaced, directory durability barrier failed): {e}"
        ) from e


def sync_ready_clip_to_garage(
    meta_dict: Dict[str, Any],
    require_existing_job_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Inserts or updates a rendered clip record into the Garage catalog."""
    with _GARAGE_LOCK:
        # Load persisted records strictly so corrupt/unreadable index blocks partial writes
        records = _load_garage_index_unlocked(discover=False, strict_read=True)
        raw_cid = meta_dict.get("clip_id")
        has_explicit_cid = isinstance(raw_cid, str) and bool(raw_cid.strip())

        v_path = meta_dict.get("video_path", "")
        t_path = meta_dict.get("thumbnail_path", "")
        resolved_v = _resolve_portable_master_path(v_path) if v_path else None

        path_match_idx: Optional[int] = None
        existing_ids: set[str] = set()
        for idx_r, r in enumerate(records):
            existing_id = r.get("clip_id")
            if isinstance(existing_id, str) and existing_id:
                existing_ids.add(existing_id)
            r_v = r.get("video_path", "")
            r_resolved = _resolve_portable_master_path(r_v) if r_v else None
            if path_match_idx is None and resolved_v is not None and r_resolved == resolved_v:
                path_match_idx = idx_r

        id_match_idx: Optional[int] = None
        if has_explicit_cid:
            cid = str(raw_cid).strip()
            garage_cid = cid if cid.startswith("garage_") else f"garage_{cid}"
            id_match_idx = next(
                (idx_r for idx_r, r in enumerate(records) if r.get("clip_id") == garage_cid),
                None,
            )
            if id_match_idx is not None and path_match_idx is not None and id_match_idx != path_match_idx:
                raise ValueError(
                    f"Catalog conflict: clip_id '{garage_cid}' and video_path '{v_path}' refer to different records."
                )
            match_idx = id_match_idx if id_match_idx is not None else path_match_idx
        else:
            if path_match_idx is not None:
                match_idx = path_match_idx
                garage_cid = str(records[path_match_idx].get("clip_id") or "")
                cid = garage_cid[len("garage_"):] if garage_cid.startswith("garage_") else garage_cid
            else:
                import uuid
                match_idx = None
                while True:
                    cand_cid = f"{int(time.time())}_{uuid.uuid4().hex[:8]}"
                    cand_garage_cid = f"garage_{cand_cid}"
                    if cand_garage_cid not in existing_ids:
                        cid = cand_cid
                        garage_cid = cand_garage_cid
                        break

        if require_existing_job_id is not None:
            if match_idx is None:
                return {
                    "success": False,
                    "error_code": "clip_deleted",
                    "status_code": 409,
                    "error": f"Clip '{garage_cid}' was deleted before completion; refusing to recreate.",
                }
            cur_job_id = str(records[match_idx].get("job_id") or "")
            if cur_job_id != str(require_existing_job_id):
                return {
                    "success": False,
                    "error_code": "job_superseded",
                    "status_code": 409,
                    "error": f"Clip '{garage_cid}' job_id '{cur_job_id}' does not match '{require_existing_job_id}'.",
                }
        remaining_records = [r for idx_r, r in enumerate(records) if idx_r != match_idx]

        def _is_custom_or_external_managed_url(val: Any, expected_names: Tuple[str, ...]) -> bool:
            if not isinstance(val, str) or not val:
                return False
            if not expected_names or any(not n for n in expected_names):
                return True
            try:
                p_val = urllib.parse.urlparse(val)
            except ValueError:
                return True
            if p_val.scheme or p_val.netloc or p_val.query:
                return True
            raw_path = urllib.parse.unquote(p_val.path)
            if raw_path.startswith("/media/ready_to_upload/"):
                rel_name = raw_path[len("/media/ready_to_upload/"):]
            elif raw_path.startswith("/ready_to_upload/"):
                rel_name = raw_path[len("/ready_to_upload/"):]
            else:
                return True
            return rel_name not in expected_names and Path(rel_name).name not in expected_names

        def _is_external_or_custom_override(val: Any, master_stem_str: str) -> bool:
            return _is_custom_or_external_managed_url(val, (f"{master_stem_str}_ig_clean.mp4",)) if master_stem_str else bool(val)

        def _is_custom_or_malformed_thumb_url(val: Any, master_stem_str: str) -> bool:
            return _is_custom_or_external_managed_url(
                val, (f"{master_stem_str}_thumb.jpg", f"{master_stem_str}.jpg")
            ) if master_stem_str else bool(val)

        def _is_custom_or_malformed_master_url(val: Any, master_filename: str, is_raw_capture: bool = False) -> bool:
            if not isinstance(val, str) or not val:
                return False
            if not _is_custom_or_external_managed_url(val, (master_filename,)):
                return False
            if is_raw_capture and master_filename:
                try:
                    p_val = urllib.parse.urlparse(val)
                except ValueError:
                    return True
                if not (p_val.scheme or p_val.netloc or p_val.query):
                    raw_u = urllib.parse.unquote(p_val.path)
                    if raw_u == f"/media/workspace/raw_live_clips/{master_filename}":
                        return False
            return True

        def _portable_basename(path_val: Any, resolved_fallback: Optional[Path] = None) -> str:
            if resolved_fallback is not None:
                return resolved_fallback.name
            raw_s = str(path_val or "").strip()
            if not raw_s:
                return ""
            from pathlib import PureWindowsPath
            if "\\" in raw_s or re.match(r"^[A-Za-z]:", raw_s):
                return PureWindowsPath(raw_s).name
            return Path(raw_s).name

        def _portable_ready_rel(path_val: Any, resolved_fallback: Optional[Path] = None) -> str:
            cand_p = resolved_fallback
            if cand_p is None and path_val:
                cand_p = _resolve_portable_master_path(path_val)
            if cand_p is not None:
                return _relative_ready_path(cand_p)
            return _portable_basename(path_val, resolved_fallback)

        master_url_name = _portable_basename(v_path, resolved_v)
        master_rel_path = _portable_ready_rel(v_path, resolved_v)
        thumb_rel_path = _portable_ready_rel(t_path)
        resolved_vf = str(
            meta_dict.get("video_folder")
            or (_extract_video_folder(resolved_v) if resolved_v is not None else "")
        ).strip()
        resolved_src_title = str(meta_dict.get("source_title") or "").strip()
        resolved_src_url = str(meta_dict.get("source_url") or "").strip()
        resolved_src_id = str(meta_dict.get("source_id") or meta_dict.get("video_id") or "").strip()

        if match_idx is not None:
            existing_match = dict(records[match_idx])
            old_v_path = str(existing_match.get("video_path") or "")
            old_v_resolved = _resolve_portable_master_path(old_v_path) if old_v_path else None
            old_master_name = _portable_basename(old_v_path, old_v_resolved) or master_url_name
            old_master_stem = Path(old_master_name).stem if old_master_name else ""
            v_changed = bool(resolved_v and old_v_resolved and old_v_resolved != resolved_v) if old_v_resolved else False
            cur_video_url = existing_match.get("video_url")
            video_url_is_clear = "video_url" in existing_match and cur_video_url is None
            old_was_raw = "raw_live_clips" in old_v_path.replace("\\", "/").split("/")
            video_url_is_override = bool(existing_match.get("video_url_user_override")) or _is_custom_or_malformed_master_url(
                cur_video_url, old_master_name, is_raw_capture=old_was_raw
            )
            cur_clean = existing_match.get("ig_clean_url")
            has_clean_key = "ig_clean_url" in existing_match
            is_explicit_clear = has_clean_key and cur_clean is None
            clean_is_override = bool(existing_match.get("ig_clean_url_user_override")) or _is_external_or_custom_override(
                cur_clean, old_master_stem
            )
            cur_thumb = existing_match.get("thumbnail_url")
            thumb_is_explicit_clear = "thumbnail_url" in existing_match and cur_thumb is None
            thumb_is_user_override = bool(existing_match.get("thumbnail_url_user_override")) or _is_custom_or_malformed_thumb_url(
                cur_thumb, old_master_stem
            )

            existing_match["clip_id"] = garage_cid if id_match_idx is not None else existing_match["clip_id"]
            existing_match["video_path"] = str(resolved_v) if resolved_v is not None and resolved_v.is_file() else str(v_path)
            if resolved_vf:
                existing_match["video_folder"] = resolved_vf
            if resolved_src_title:
                existing_match["source_title"] = resolved_src_title
            if resolved_src_url:
                existing_match["source_url"] = resolved_src_url
            if resolved_src_id:
                existing_match["source_id"] = resolved_src_id
                existing_match["video_id"] = resolved_src_id
            if not video_url_is_clear and not video_url_is_override:
                existing_match["video_url"] = meta_dict.get(
                    "video_url", _encode_media_url("/media/ready_to_upload", master_rel_path) if master_rel_path else existing_match.get("video_url", "")
                )
            if not is_explicit_clear and not clean_is_override:
                if meta_dict.get("ig_clean_url"):
                    existing_match["ig_clean_url"] = meta_dict["ig_clean_url"]
                elif v_changed:
                    existing_match["ig_clean_url"] = ""

            if not thumb_is_explicit_clear and not thumb_is_user_override:
                if t_path:
                    existing_match["thumbnail_path"] = str(t_path)
                elif v_changed and not meta_dict.get("thumbnail_url"):
                    existing_match["thumbnail_path"] = ""
                if meta_dict.get("thumbnail_url") or t_path:
                    existing_match["thumbnail_url"] = meta_dict.get(
                        "thumbnail_url", _encode_media_url("/media/ready_to_upload", thumb_rel_path) if thumb_rel_path else existing_match.get("thumbnail_url", "")
                    )
                elif v_changed:
                    existing_match["thumbnail_url"] = ""
            existing_match["duration"] = float(meta_dict.get("duration", existing_match.get("duration", 16.0)))
            if meta_dict.get("layout_mode"):
                existing_match["aspect_ratio"] = meta_dict["layout_mode"]
            if "qa_passed" in meta_dict:
                existing_match["qa_passed"] = bool(meta_dict["qa_passed"])
            if isinstance(meta_dict.get("status"), str) and meta_dict["status"].strip():
                existing_match["status"] = meta_dict["status"].strip()
            result_record = existing_match
        else:
            result_record = {
                "clip_id": garage_cid,
                "title": meta_dict.get("title", f"Viral Clip ({cid})"),
                "creator": meta_dict.get("creator_name", "Creator").capitalize(),
                "creator_name": meta_dict.get("creator_name", "creator"),
                "stream_title": resolved_src_title or "Live Stream Highlights",
                "game": "Gaming",
                "status": "ready_to_post",
                "mood": "Clutch" if "clutch" in cid.lower() else ("Hype" if "hype" in cid.lower() else "Funny"),
                "virality_score": int(meta_dict.get("virality_score", 95)),
                "aspect_ratio": meta_dict.get("layout_mode", "9:16_split"),
                "top_reactions": ["W", "OP", "BHAI", "CLUTCH"],
                "caption": meta_dict.get("caption", f"Wait for the end! 🔥 #{cid}"),
                "hashtags": ["#Gaming", "#Viral", "#Shorts", "#Trending"],
                "video_folder": resolved_vf,
                "source_title": resolved_src_title,
                "source_url": resolved_src_url,
                "source_id": resolved_src_id,
                "video_id": resolved_src_id,
                "video_path": str(resolved_v) if resolved_v is not None and resolved_v.is_file() else str(v_path),
                "video_url": meta_dict.get("video_url", _encode_media_url("/media/ready_to_upload", master_rel_path) if master_rel_path else ""),
                "ig_clean_url": meta_dict.get("ig_clean_url", ""),
                "thumbnail_path": str(t_path),
                "thumbnail_url": meta_dict.get("thumbnail_url", _encode_media_url("/media/ready_to_upload", thumb_rel_path) if thumb_rel_path else ""),
                "duration": float(meta_dict.get("duration", 16.0)),
                "created_at": datetime.now().isoformat(),
                "created_time_str": datetime.now().strftime("%I:%M %p IST"),
                "scheduled_slot": "18:00 IST - Prime Evening Slot",
                "job_id": f"job_{cid}"
            }
            if "qa_passed" in meta_dict:
                result_record["qa_passed"] = bool(meta_dict["qa_passed"])

        remaining_records.insert(0, result_record)
        del_key = _norm_deleted_path_key(v_path)
        updated_deleted: Optional[set[str]] = None
        if del_key:
            del_ok, deleted_paths = _load_deleted_paths_unlocked()
            if not del_ok:
                raise RuntimeError("Cannot synchronize clip while deletion markers file is unreadable.")
            if del_key in deleted_paths:
                deleted_paths.discard(del_key)
                updated_deleted = deleted_paths
        _commit_catalog_and_tombstones_unlocked(remaining_records, updated_deleted)
        _log_garage(f"✓ Synchronized {garage_cid} to Video Garage catalog ({result_record.get('title', garage_cid)})")
        return result_record


def get_garage_clips(
    status_filter: Optional[str] = None,
    mood_filter: Optional[str] = None,
    search_query: Optional[str] = None,
    folder_filter: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Returns all garage clips matching the requested filters."""
    records = _load_garage_index()

    filtered = []
    for r in records:
        if status_filter and status_filter.lower() != "all":
            if r.get("status", "").lower() != status_filter.lower():
                continue
            if status_filter.lower() == "ready_to_post" and r.get("media_available") is False:
                continue

        if mood_filter and mood_filter.lower() != "all":
            if r.get("mood", "").lower() != mood_filter.lower():
                continue

        if folder_filter and folder_filter.lower() != "all":
            if str(r.get("video_folder") or "").lower() != folder_filter.lower():
                continue

        if search_query:
            q = search_query.lower()
            combined = (
                r.get("title", "") + " " +
                r.get("creator", "") + " " +
                r.get("game", "") + " " +
                r.get("caption", "") + " " +
                r.get("video_folder", "") + " " +
                r.get("source_title", "")
            ).lower()
            if q not in combined:
                continue

        filtered.append(r)

    # Sort newest first
    filtered.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return filtered


def add_clip_to_garage(clip_data: Dict[str, Any]) -> Dict[str, Any]:
    """Adds a newly captured or rendered clip into the garage."""
    with _GARAGE_LOCK:
        # Load persisted records strictly so corrupt/unreadable index blocks partial writes
        records = _load_garage_index_unlocked(discover=False, strict_read=True)
        now_iso = datetime.now().isoformat()
        now_str = datetime.now().strftime("%I:%M %p IST")

        import uuid
        raw_cid = clip_data.get("clip_id")
        clip_id = (
            str(raw_cid).strip()
            if isinstance(raw_cid, str) and raw_cid.strip()
            else f"garage_{int(time.time())}_{uuid.uuid4().hex[:8]}_{clip_data.get('creator_name', 'clip')}"
        )
        new_record = {
            "clip_id": clip_id,
            "title": clip_data.get("title", "Viral Clip"),
            "creator": clip_data.get("creator", "Streamer"),
            "creator_name": clip_data.get("creator_name", "streamer"),
            "stream_title": clip_data.get("stream_title", ""),
            "game": clip_data.get("game", "Universal"),
            "status": clip_data.get("status", "ready_to_post"),
            "mood": clip_data.get("mood", "Hype"),
            "virality_score": int(clip_data.get("virality_score", 85)),
            "aspect_ratio": clip_data.get("aspect_ratio", "9:16_split"),
            "top_reactions": clip_data.get("top_reactions", ["W", "OP"]),
            "caption": clip_data.get("caption", ""),
            "hashtags": clip_data.get("hashtags", ["#viral", "#shorts"]),
            "video_folder": str(clip_data.get("video_folder") or ""),
            "source_title": str(clip_data.get("source_title") or ""),
            "source_url": str(clip_data.get("source_url") or ""),
            "source_id": str(clip_data.get("source_id") or clip_data.get("video_id") or ""),
            "video_id": str(clip_data.get("video_id") or clip_data.get("source_id") or ""),
            "video_path": str(clip_data.get("video_path", "")),
            "video_url": clip_data.get("video_url", ""),
            "ig_clean_url": clip_data.get("ig_clean_url", ""),
            "thumbnail_path": str(clip_data.get("thumbnail_path", "")),
            "thumbnail_url": clip_data.get("thumbnail_url", ""),
            "duration": float(clip_data.get("duration", 45.0)),
            "created_at": now_iso,
            "created_time_str": now_str,
            "scheduled_slot": clip_data.get("scheduled_slot"),
            "job_id": clip_data.get("job_id", ""),
        }
        if "qa_passed" in clip_data:
            new_record["qa_passed"] = bool(clip_data["qa_passed"])
        if "live_auto_render" in clip_data:
            new_record["live_auto_render"] = bool(clip_data["live_auto_render"])

        # Prevent two records from owning the same canonical master path
        resolved_new_master = _resolve_portable_master_path(new_record["video_path"]) if new_record["video_path"] else None
        if resolved_new_master is not None:
            for existing_r in records:
                if existing_r.get("clip_id") == clip_id:
                    continue
                ex_v = existing_r.get("video_path")
                ex_resolved = _resolve_portable_master_path(ex_v) if ex_v else None
                if ex_resolved == resolved_new_master:
                    raise ValueError(
                        f"Catalog conflict: video_path '{new_record['video_path']}' is already owned by clip '{existing_r.get('clip_id')}'."
                    )

        # Deduplicate by clip_id
        records = [r for r in records if r.get("clip_id") != clip_id]
        records.insert(0, new_record)
        del_key = _norm_deleted_path_key(clip_data.get("video_path"))
        updated_deleted: Optional[set[str]] = None
        if del_key:
            del_ok, deleted_paths = _load_deleted_paths_unlocked()
            if not del_ok:
                raise RuntimeError("Cannot add clip while deletion markers file is unreadable.")
            if del_key in deleted_paths:
                deleted_paths.discard(del_key)
                updated_deleted = deleted_paths
        _commit_catalog_and_tombstones_unlocked(records, updated_deleted)
        _log_garage(f"Added {clip_id} to Clip Garage ({new_record['status']}).")
        return new_record


def update_garage_clip(
    clip_id: str,
    updates: Dict[str, Any],
    require_job_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Updates fields for an existing garage clip with strict field, job ownership & URL syntax validation."""
    for url_key in ("ig_clean_url", "thumbnail_url", "video_url"):
        if url_key in updates:
            u_val = updates[url_key]
            if u_val is not None and u_val != "":
                if not isinstance(u_val, str) or not _is_valid_companion_url(u_val):
                    return {"success": False, "error": f"Invalid '{url_key}': malformed URL or unsupported scheme."}

    with _GARAGE_LOCK:
        try:
            records = _load_garage_index_unlocked(discover=True, strict_read=True)
        except Exception as err:
            return {"success": False, "error_code": "storage_error", "status_code": 500, "error": str(err)}
        found = None
        allowed_keys = (
            "title", "caption", "hashtags", "status", "mood", "scheduled_slot",
            "proof_url", "last_publish_platform", "last_publish_time", "virality_score",
            "aspect_ratio", "thumbnail_url", "video_url", "ig_clean_url",
            "qa_passed", "live_auto_render", "error"
        )
        for r in records:
            if r.get("clip_id") == clip_id:
                if require_job_id is not None and str(r.get("job_id") or "") != str(require_job_id):
                    return {
                        "success": False,
                        "error_code": "job_superseded",
                        "status_code": 409,
                        "error": f"Clip '{clip_id}' is owned by job '{r.get('job_id')}', not '{require_job_id}'.",
                    }
                for k in allowed_keys:
                    if k in updates:
                        r[k] = updates[k]
                if "ig_clean_url" in updates:
                    u_val = updates["ig_clean_url"]
                    if isinstance(u_val, str) and u_val:
                        r["ig_clean_url_user_override"] = True
                    else:
                        r.pop("ig_clean_url_user_override", None)
                if "thumbnail_url" in updates:
                    t_val = updates["thumbnail_url"]
                    if isinstance(t_val, str) and t_val:
                        r["thumbnail_url_user_override"] = True
                    else:
                        r.pop("thumbnail_url_user_override", None)
                if "video_url" in updates:
                    v_val = updates["video_url"]
                    if isinstance(v_val, str) and v_val:
                        r["video_url_user_override"] = True
                    else:
                        r.pop("video_url_user_override", None)
                found = r
                break

        if found:
            try:
                _save_garage_index(records)
            except Exception as err:
                return {"success": False, "error_code": "storage_error", "status_code": 500, "error": str(err)}
            _log_garage(f"Updated {clip_id} in Clip Garage.")
            return {"success": True, "clip": found}
        return {"success": False, "error": f"Clip '{clip_id}' not found"}


def _cleanup_empty_video_folders_unlocked() -> List[str]:
    """Removes empty capcut_drafts and empty per-video subfolders under READY_TO_UPLOAD_DIR."""
    removed_dirs: List[str] = []
    if not READY_TO_UPLOAD_DIR.exists():
        return removed_dirs
    ready_res = READY_TO_UPLOAD_DIR.resolve()
    for sub in list(READY_TO_UPLOAD_DIR.iterdir()):
        if not sub.is_dir():
            continue
        sub_res = sub.resolve()
        try:
            sub_res.relative_to(ready_res)
        except ValueError:
            continue
        if sub_res == ready_res:
            continue
        drafts_dir = sub / "capcut_drafts"
        if drafts_dir.is_dir():
            for d_entry in list(drafts_dir.iterdir()):
                if d_entry.is_dir() and not any(d_entry.iterdir()):
                    try:
                        d_entry.rmdir()
                    except OSError:
                        pass
            if not any(drafts_dir.iterdir()):
                try:
                    drafts_dir.rmdir()
                except OSError:
                    pass
        if not any(sub.iterdir()):
            try:
                sub.rmdir()
                removed_dirs.append(sub.name)
            except OSError:
                pass
    return removed_dirs


def _delete_clip_artifacts_unlocked(rec: Dict[str, Any]) -> Tuple[List[str], List[str]]:
    """Deletes a clip's rendered files inside READY_TO_UPLOAD_DIR and cleans empty subfolders."""
    deleted_files: List[str] = []
    ready_res = READY_TO_UPLOAD_DIR.resolve()
    master_p = _resolve_portable_master_path(rec.get("video_path"))
    if master_p is not None:
        try:
            master_p.resolve().relative_to(ready_res)
            clip_dir = master_p.parent
            stem = master_p.stem
            candidates = [
                master_p,
                clip_dir / f"{stem}_ig_clean.mp4",
                clip_dir / f"{stem}_meta.json",
                clip_dir / f"{stem}_thumb.jpg",
                clip_dir / f"{stem}.jpg",
                clip_dir / f"{stem}_captions.ass",
                *list(clip_dir.glob(f"{stem}_*cover*.jpg")),
            ]
            for cand in candidates:
                try:
                    cand_res = cand.resolve()
                    cand_res.relative_to(ready_res)
                    if cand.is_file():
                        cand.unlink()
                        deleted_files.append(str(cand))
                except Exception:
                    pass
            drafts_dir = clip_dir / "capcut_drafts"
            if drafts_dir.is_dir():
                for draft_sub in list(drafts_dir.iterdir()):
                    if draft_sub.is_dir() and (draft_sub.name == stem or draft_sub.name.startswith(f"{stem}_")):
                        try:
                            draft_sub.resolve().relative_to(ready_res)
                            shutil.rmtree(draft_sub, ignore_errors=True)
                        except Exception:
                            pass
        except ValueError:
            pass
    removed_dirs = _cleanup_empty_video_folders_unlocked()
    return deleted_files, removed_dirs


def cleanup_empty_ready_folders() -> Dict[str, Any]:
    """Removes empty per-video folders inside ready_to_upload/."""
    with _GARAGE_LOCK:
        removed_dirs = _cleanup_empty_video_folders_unlocked()
    return {"success": True, "removed_folders": removed_dirs}


def delete_garage_clip(clip_id: str, delete_files: bool = True) -> Dict[str, Any]:
    """
    Removes a clip from the garage index, atomically records a discovery removal marker,
    deletes its managed artifacts inside ready_to_upload/, and cleans up empty video folders.
    """
    with _GARAGE_LOCK:
        try:
            records = _load_garage_index_unlocked(discover=True, strict_read=True)
        except Exception as err:
            return {"success": False, "error_code": "storage_error", "status_code": 500, "error": str(err)}
        matching_records = [r for r in records if r.get("clip_id") == clip_id]
        removed_paths = [
            dk for r in matching_records
            if (dk := _norm_deleted_path_key(r.get("video_path")))
        ]
        initial_len = len(records)
        records = [r for r in records if r.get("clip_id") != clip_id]
        if len(records) < initial_len:
            updated_deleted: Optional[set[str]] = None
            if removed_paths:
                del_ok, deleted_paths = _load_deleted_paths_unlocked()
                if not del_ok:
                    return {
                        "success": False,
                        "error_code": "storage_error",
                        "status_code": 500,
                        "error": "Deletion markers file is unreadable; refusing partial delete.",
                    }
                deleted_paths.update(removed_paths)
                updated_deleted = deleted_paths
            _commit_catalog_and_tombstones_unlocked(records, updated_deleted)
            deleted_files: List[str] = []
            removed_dirs: List[str] = []
            if delete_files:
                for mr in matching_records:
                    df, rd = _delete_clip_artifacts_unlocked(mr)
                    deleted_files.extend(df)
                    removed_dirs.extend(rd)
            _log_garage(f"Deleted {clip_id} from Clip Garage (removed_folders={removed_dirs}).")
            return {
                "success": True,
                "message": f"Clip {clip_id} removed",
                "deleted_files": deleted_files,
                "removed_folders": removed_dirs,
            }
        return {"success": False, "error_code": "not_found", "status_code": 404, "error": f"Clip '{clip_id}' not found"}


def approve_for_ist_publish(clip_id: str, slot: Optional[str] = None) -> Dict[str, Any]:
    """Approves a clip with playable local media and schedules it for optimal IST publication under _GARAGE_LOCK."""
    ist_slot = slot or "18:00 IST - Prime Evening Slot"
    with _GARAGE_LOCK:
        try:
            records = _load_garage_index_unlocked(discover=True, strict_read=True)
        except Exception as err:
            return {"success": False, "error_code": "storage_error", "status_code": 500, "error": str(err)}
        target = next((r for r in records if r.get("clip_id") == clip_id), None)
        if target is None:
            return {"success": False, "error_code": "not_found", "status_code": 404, "error": f"Clip '{clip_id}' not found"}
        cur_status = str(target.get("status") or "").strip().lower()
        if cur_status in ("processing", "pending", "rendering", "failed", "render_failed") or target.get("qa_passed") is False:
            return {
                "success": False,
                "error_code": "clip_not_ready",
                "status_code": 409,
                "error": f"Cannot schedule clip '{clip_id}' for publish while status is '{cur_status}' (qa_passed={target.get('qa_passed')}).",
            }
        resolved_master = _resolve_portable_master_path(target.get("video_path"))
        if resolved_master is None or not resolved_master.is_file():
            return {
                "success": False,
                "error_code": "missing_media",
                "status_code": 409,
                "error": f"Cannot schedule clip '{clip_id}' for publish: local master media is unavailable.",
            }
        target["status"] = "scheduled"
        target["scheduled_slot"] = ist_slot
        try:
            _save_garage_index(records)
        except Exception as err:
            return {"success": False, "error_code": "storage_error", "status_code": 500, "error": str(err)}
    _log_garage(f"✓ Approved {clip_id} & Queued for {ist_slot}!")
    return {"success": True, "clip": target}
