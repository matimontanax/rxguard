"""Append-only local review journal with a SHA-256 chain and head checkpoint.

The journal records recommendations and evidence changes only. It does not
authenticate reviewers, approve mappings, or activate prescription rules. The
checkpoint helps detect accidental truncation; both files remain local and are
not tamper-proof if an actor deliberately replaces them with a matching pair.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import time
from typing import Any, Iterator
from uuid import uuid4

GENESIS_HASH = "GENESIS"
HEAD_SCHEMA_VERSION = 1
ALLOWED_OUTCOMES = {
    "supports_candidate",
    "needs_more_evidence",
    "does_not_support_candidate",
}
ALLOWED_ROLES = {
    "pharmacist",
    "physician",
    "lawyer",
    "regulatory_specialist",
    "other",
}
ALLOWED_EVENT_TYPES = {
    "mapping_review_recommendation_recorded",
    "evidence_source_added",
    "evidence_source_updated",
}


def _canonical_json(data: dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _calculate_hash(event_without_hash: dict[str, Any]) -> str:
    return hashlib.sha256(_canonical_json(event_without_hash).encode("utf-8")).hexdigest()


def head_checkpoint_path(path: str | Path) -> Path:
    """Return the sidecar used to detect deletion of the journal's final rows."""
    return Path(f"{Path(path)}.head.json")


def load_review_events(path: str | Path) -> list[dict[str, Any]]:
    source = Path(path)
    if source.is_symlink():
        raise ValueError("Dziennik nie może być dowiązaniem symbolicznym.")
    if not source.exists():
        return []
    if source.is_dir():
        raise ValueError("Ścieżka dziennika wskazuje folder, a nie plik.")
    events: list[dict[str, Any]] = []
    with source.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Dziennik przeglądów: nieprawidłowy JSON w linii {line_number}.") from exc
            if not isinstance(event, dict):
                raise ValueError(f"Dziennik przeglądów: wpis w linii {line_number} nie jest obiektem.")
            events.append(event)
    return events


def _head_hash(events: list[dict[str, Any]]) -> str:
    return str(events[-1].get("event_hash", GENESIS_HASH)) if events else GENESIS_HASH


def _is_legacy_v08_log(events: list[dict[str, Any]]) -> bool:
    return bool(events) and all(
        event.get("event_type") == "mapping_review_recommendation_recorded"
        and "evidence_ids" not in event
        and event.get("decision_effect") == "recommendation_only_mapping_status_unchanged"
        and event.get("reviewer_identity_status") == "not_authenticated_by_prototype"
        for event in events
    )


def verify_review_log(
    events: list[dict[str, Any]],
    *,
    expected_event_count: int | None = None,
    expected_head_hash: str | None = None,
) -> dict[str, Any]:
    """Check every row and, when supplied, compare the chain with a checkpoint."""
    previous_hash = GENESIS_HASH
    for index, event in enumerate(events, start=1):
        supplied_previous = event.get("previous_event_hash")
        supplied_hash = event.get("event_hash")
        if supplied_previous != previous_hash:
            return {
                "valid": False,
                "checked_events": index - 1,
                "problem_event": index,
                "reason": "Nie zgadza się łańcuch poprzedniego skrótu.",
            }
        payload = {key: value for key, value in event.items() if key != "event_hash"}
        expected_hash = _calculate_hash(payload)
        if supplied_hash != expected_hash:
            return {
                "valid": False,
                "checked_events": index - 1,
                "problem_event": index,
                "reason": "Skrót SHA-256 wpisu nie zgadza się z jego treścią.",
            }
        previous_hash = str(supplied_hash)

    if expected_event_count is not None and expected_event_count != len(events):
        return {
            "valid": False,
            "checked_events": len(events),
            "problem_event": min(len(events), expected_event_count) + 1,
            "reason": (
                "Liczba wpisów nie zgadza się z punktem kontrolnym. "
                "Możliwy brak lub skrócenie dziennika."
            ),
        }
    if expected_head_hash is not None and expected_head_hash != _head_hash(events):
        return {
            "valid": False,
            "checked_events": len(events),
            "problem_event": len(events) or 1,
            "reason": "Końcowy skrót dziennika nie zgadza się z punktem kontrolnym.",
        }
    return {
        "valid": True,
        "checked_events": len(events),
        "problem_event": None,
        "reason": "Łańcuch wpisów jest spójny.",
    }


def verify_review_files(path: str | Path, checkpoint_path: str | Path | None = None) -> dict[str, Any]:
    """Verify the JSONL chain and its optional head checkpoint sidecar."""
    target = Path(path)
    anchor_path = Path(checkpoint_path) if checkpoint_path else head_checkpoint_path(target)
    policy_path = target.parent / "review_integrity_policy.json"
    if anchor_path.is_symlink() or policy_path.is_symlink():
        raise ValueError("Punkt kontrolny i polityka integralności nie mogą być dowiązaniami symbolicznymi.")
    events = load_review_events(target)
    internal = verify_review_log(events)
    checkpoint_required = False
    if policy_path.exists():
        try:
            with policy_path.open("r", encoding="utf-8") as handle:
                policy = json.load(handle)
        except (OSError, json.JSONDecodeError) as exc:
            return {
                **internal,
                "valid": False,
                "event_count": len(events),
                "head_hash": _head_hash(events),
                "checkpoint_present": anchor_path.exists(),
                "checkpoint_valid": False,
                "checkpoint_required": True,
                "reason": f"Nie można odczytać polityki integralności: {exc}",
            }
        if not isinstance(policy, dict) or policy.get("schema_version") != 1:
            return {
                **internal,
                "valid": False,
                "event_count": len(events),
                "head_hash": _head_hash(events),
                "checkpoint_present": anchor_path.exists(),
                "checkpoint_valid": False,
                "checkpoint_required": True,
                "reason": "Nieprawidłowy format polityki integralności.",
            }
        checkpoint_required = bool(policy.get("checkpoint_required", False))
    report = {
        **internal,
        "event_count": len(events),
        "head_hash": _head_hash(events),
        "checkpoint_present": anchor_path.exists(),
        "checkpoint_required": checkpoint_required,
        "checkpoint_valid": None,
        "checkpoint_path": str(anchor_path),
    }
    if not internal["valid"]:
        return report
    if not anchor_path.exists():
        if checkpoint_required:
            if not target.exists() and not events:
                return {
                    **report,
                    "valid": True,
                    "fresh_empty_journal": True,
                    "checkpoint_valid": None,
                    "reason": "Brak lokalnej historii. Nowy dziennik zostanie utworzony przy pierwszym zapisie.",
                }
            if _is_legacy_v08_log(events):
                return {
                    **report,
                    "valid": True,
                    "legacy_unanchored": True,
                    "checkpoint_valid": None,
                    "reason": "Łańcuch v0.8 jest spójny, ale nie ma jeszcze punktu kontrolnego. Zostanie zapisany przed kolejnym dopisaniem.",
                }
            return {
                **report,
                "valid": False,
                "legacy_unanchored": False,
                "checkpoint_valid": False,
                "reason": "Brakuje wymaganego punktu kontrolnego; mógł zostać usunięty.",
            }
        return report
    if anchor_path.is_dir():
        return {**report, "valid": False, "checkpoint_valid": False, "reason": "Punkt kontrolny wskazuje folder."}
    try:
        with anchor_path.open("r", encoding="utf-8") as handle:
            anchor = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        return {
            **report,
            "valid": False,
            "checkpoint_valid": False,
            "reason": f"Nie można odczytać punktu kontrolnego: {exc}",
        }
    if not isinstance(anchor, dict) or anchor.get("schema_version") != HEAD_SCHEMA_VERSION:
        return {**report, "valid": False, "checkpoint_valid": False, "reason": "Nieprawidłowy format punktu kontrolnego."}
    anchor_count = anchor.get("event_count")
    anchor_head = anchor.get("last_event_hash")
    if type(anchor_count) is not int or anchor_count < 0 or not isinstance(anchor_head, str):
        return {**report, "valid": False, "checkpoint_valid": False, "reason": "Punkt kontrolny nie zawiera poprawnej liczby wpisów i końcowego skrótu."}
    anchored = verify_review_log(
        events,
        expected_event_count=anchor.get("event_count"),
        expected_head_hash=anchor.get("last_event_hash"),
    )
    return {
        **report,
        **anchored,
        "event_count": len(events),
        "head_hash": _head_hash(events),
        "checkpoint_present": True,
        "checkpoint_valid": anchored["valid"],
        "checkpoint_path": str(anchor_path),
    }


def make_review_event(
    *,
    candidate: dict[str, Any],
    product_ids: list[str],
    reviewer_code: str,
    reviewer_role: str,
    organisation: str,
    outcome: str,
    sources_checked: list[str],
    review_notes: str,
    mapping_version: str,
    source_snapshot_date: str,
    evidence_ids: list[str] | None = None,
    available_evidence_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Validate and construct a recommendation event; never approves a mapping."""
    reviewer_code = str(reviewer_code).strip()
    review_notes = str(review_notes).strip()
    candidate_id = str(candidate.get("candidate_id", "")).strip()
    organisation = str(organisation).strip()
    if not candidate_id or len(candidate_id) > 160 or any(ord(char) < 32 for char in candidate_id):
        raise ValueError("Kandydat musi mieć identyfikator.")
    if not reviewer_code:
        raise ValueError("Podaj kod recenzenta, np. TEST-FARM-01.")
    if len(reviewer_code) > 80 or any(ord(char) < 32 for char in reviewer_code):
        raise ValueError("Kod recenzenta może mieć maksymalnie 80 znaków i nie może zawierać znaków sterujących.")
    if reviewer_role not in ALLOWED_ROLES:
        raise ValueError("Nieprawidłowa rola recenzenta.")
    if outcome not in ALLOWED_OUTCOMES:
        raise ValueError("Nieprawidłowy wynik przeglądu.")
    if not isinstance(sources_checked, list) or not sources_checked:
        raise ValueError("Wybierz przynajmniej jedno źródło lub zagadnienie sprawdzone podczas przeglądu.")
    if len(sources_checked) > 30 or any(not isinstance(item, str) or not item.strip() or len(item) > 160 for item in sources_checked):
        raise ValueError("Lista sprawdzonych źródeł jest nieprawidłowa.")
    if len(review_notes) < 20:
        raise ValueError("Uzasadnienie powinno mieć co najmniej 20 znaków.")
    if len(review_notes) > 5000:
        raise ValueError("Uzasadnienie może mieć maksymalnie 5000 znaków.")
    if len(organisation) > 200 or any(ord(char) < 32 for char in organisation):
        raise ValueError("Nazwa organizacji może mieć maksymalnie 200 znaków i nie może zawierać znaków sterujących.")
    if evidence_ids is None:
        evidence_ids = []
    if not isinstance(evidence_ids, list) or len(evidence_ids) > 100:
        raise ValueError("Lista identyfikatorów dowodów jest nieprawidłowa.")
    if any(not isinstance(item, str) or not item.strip() for item in evidence_ids):
        raise ValueError("Każdy identyfikator dowodu musi być niepustym tekstem.")
    normalized_evidence_ids = sorted({item.strip() for item in evidence_ids})
    if any(len(item) > 80 or any(ord(char) < 32 for char in item) for item in normalized_evidence_ids):
        raise ValueError("Identyfikator dowodu ma nieprawidłowy format.")
    if available_evidence_ids is not None and not set(normalized_evidence_ids).issubset({str(item) for item in available_evidence_ids}):
        raise ValueError("Rekomendacja wskazuje dowód spoza bieżącej listy tego kandydata.")
    if not isinstance(product_ids, list) or len(product_ids) > 10000:
        raise ValueError("Lista identyfikatorów produktów jest nieprawidłowa.")
    if any(len(str(item)) > 120 or any(ord(char) < 32 for char in str(item)) for item in product_ids):
        raise ValueError("Identyfikator produktu ma nieprawidłowy format.")

    return {
        "event_id": str(uuid4()),
        "event_type": "mapping_review_recommendation_recorded",
        "created_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "candidate_id": candidate_id,
        "mapping_version": str(mapping_version),
        "source_snapshot_date": str(source_snapshot_date),
        "rpl_aliases": list(candidate.get("rpl_exact_aliases", [])),
        "listed_name": str(candidate.get("listed_name", "")),
        "proposed_group": str(candidate.get("group", "")),
        "list_item": str(candidate.get("list_item", "")),
        "legal_reference": str(candidate.get("legal_reference", "")),
        "product_ids_reviewed": sorted({str(item).strip() for item in product_ids if str(item).strip()}),
        "reviewer_code": reviewer_code,
        "reviewer_role": reviewer_role,
        "organisation": organisation,
        "review_outcome": outcome,
        "sources_and_topics_checked": [str(item).strip() for item in sources_checked],
        "evidence_ids": normalized_evidence_ids,
        "review_notes": review_notes,
        "reviewer_identity_status": "not_authenticated_by_prototype",
        "decision_effect": "recommendation_only_mapping_status_unchanged",
        "production_activation": False,
        "previous_event_hash": GENESIS_HASH,
    }


@contextmanager
def _exclusive_file_lock(lock_path: Path) -> Iterator[None]:
    """Take a process-level lock on Windows or POSIX without an extra package."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a+b") as handle:
        if os.name == "nt":
            import msvcrt

            handle.seek(0, os.SEEK_END)
            if handle.tell() == 0:
                handle.write(b"\0")
                handle.flush()
            handle.seek(0)
            deadline = time.monotonic() + 8
            while True:
                try:
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError as exc:
                    if time.monotonic() >= deadline:
                        raise TimeoutError("Nie udało się uzyskać blokady dziennika.") from exc
                    time.sleep(0.05)
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def _write_checkpoint(path: Path, *, event_count: int, last_event_hash: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    checkpoint = {
        "schema_version": HEAD_SCHEMA_VERSION,
        "event_count": event_count,
        "last_event_hash": last_event_hash,
        "updated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    temporary = path.with_name(f"{path.name}.{uuid4().hex}.tmp")
    try:
        with temporary.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(_canonical_json(checkpoint) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def append_review_event(
    path: str | Path,
    event_payload: dict[str, Any],
    *,
    checkpoint_path: str | Path | None = None,
) -> dict[str, Any]:
    """Append a single event after verifying history and its head checkpoint.

    Existing v0.8 journals without a checkpoint remain readable. A checkpoint
    is created from their current verified head before the next append.
    """
    target = Path(path)
    anchor_path = Path(checkpoint_path) if checkpoint_path else head_checkpoint_path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    lock_path = Path(f"{target}.lock")
    with _exclusive_file_lock(lock_path):
        if target.is_symlink() or anchor_path.is_symlink():
            raise ValueError("Dziennik i punkt kontrolny nie mogą być dowiązaniami symbolicznymi.")
        events = load_review_events(target)
        integrity = verify_review_files(target, anchor_path)
        if not integrity["valid"]:
            raise ValueError(
                "Nie można dopisać wpisu: dziennik lub punkt kontrolny jest niespójny. "
                f"Wpis {integrity.get('problem_event')}: {integrity['reason']}"
            )

        event = dict(event_payload)
        if "event_hash" in event:
            raise ValueError("Nie można dopisać gotowego wpisu z istniejącym event_hash.")
        if event.get("event_type") not in ALLOWED_EVENT_TYPES:
            raise ValueError("Dziennik przyjmuje tylko rekomendacje i zmiany źródeł dowodowych.")
        if event.get("event_type") == "mapping_review_recommendation_recorded":
            if event.get("review_outcome") not in ALLOWED_OUTCOMES:
                raise ValueError("Wpis recenzji ma nieprawidłowy wynik.")
            if event.get("decision_effect") != "recommendation_only_mapping_status_unchanged" or event.get("production_activation") is not False:
                raise ValueError("Wpis nie może zatwierdzić mapowania ani aktywować reguł.")
        elif event.get("decision_effect") != "evidence_record_only_no_mapping_approval":
            raise ValueError("Zdarzenie dowodowe nie może zmieniać statusu mapowania.")
        if not str(event.get("event_id", "")).strip():
            raise ValueError("Każdy wpis dziennika musi mieć event_id.")
        if any(str(existing.get("event_id", "")) == str(event["event_id"]) for existing in events):
            raise ValueError("event_id już istnieje w dzienniku; historia nie została zmieniona.")

        # Bootstrap a missing checkpoint for a valid v0.8 log; never rewrite log rows.
        if not anchor_path.exists():
            _write_checkpoint(anchor_path, event_count=len(events), last_event_hash=_head_hash(events))
        event["previous_event_hash"] = _head_hash(events)
        event["event_hash"] = _calculate_hash({key: value for key, value in event.items() if key != "event_hash"})
        line = (_canonical_json(event) + "\n").encode("utf-8")
        with target.open("ab") as handle:
            handle.write(line)
            handle.flush()
            os.fsync(handle.fileno())
        _write_checkpoint(anchor_path, event_count=len(events) + 1, last_event_hash=event["event_hash"])
        return event


def outcome_label(outcome: str) -> str:
    return {
        "supports_candidate": "Recenzent popiera kandydata",
        "needs_more_evidence": "Potrzebne dodatkowe dowody",
        "does_not_support_candidate": "Recenzent nie popiera kandydata",
    }.get(outcome, outcome)


def role_label(role: str) -> str:
    return {
        "pharmacist": "Farmaceuta",
        "physician": "Lekarz",
        "lawyer": "Prawnik",
        "regulatory_specialist": "Specjalista ds. regulacyjnych",
        "other": "Inna rola",
    }.get(role, role)
