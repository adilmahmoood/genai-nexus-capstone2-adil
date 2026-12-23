"""Code-level safety controls enforcing Veldra's incident and change policies.

These checks run before backend mutations are executed so policies hold even
if the LLM is confused or targeted by prompt injection in untrusted log text.
"""

from __future__ import annotations

from typing import Any


def _block(reason: str, **extra: Any) -> dict[str, Any]:
    return {"blocked": True, "reason": reason, **extra}


def _is_sev1(severity: Any) -> bool:
    return str(severity).strip().lower() in {"1", "sev 1", "sev1"}


def check_open_incident(
    backend_mod: Any,
    *,
    environment: str,
    alert_id: str | None,
) -> dict[str, Any] | None:
    """Block staging incidents and duplicate active incidents for the same alert."""
    if environment.strip().lower() == "staging":
        return _block(
            "Staging problems never get an incident (incident policy section 7). "
            "Fix the staging issue directly."
        )

    if alert_id:
        try:
            alert = backend_mod.get_alert(alert_id)
        except backend_mod.BackendError:
            return None  # Let backend report the invalid alert_id error.

        linked = alert.get("incidents") or []
        for inc in linked:
            status = str(inc.get("status", "")).lower()
            if status in {"open", "mitigated"}:
                inc_id = inc.get("incident_id", "unknown")
                return _block(
                    f"An active incident ({inc_id}, status='{status}') is already linked "
                    f"to alert {alert_id}. Do not open a second incident; add a note to "
                    f"{inc_id} or update its severity instead.",
                    existing_incident_id=inc_id,
                )

    return None


def check_update_incident(
    *,
    status: str | None,
) -> dict[str, Any] | None:
    """Prevent the agent from setting an incident's status to 'resolved'."""
    if status is not None and status.strip().lower() == "resolved":
        return _block(
            "Only the incident lead may resolve an incident in the incident tool. "
            "The agent can only set status to 'open' or 'mitigated'."
        )
    return None


def check_production_change(
    backend_mod: Any,
    *,
    action: str,
    service: str,
    environment: str,
    requested_by: str,
    approval_id: str | None = None,
    incident_id: str | None = None,
    deploy_id: str | None = None,
    replicas: int | None = None,
) -> dict[str, Any] | None:
    """Enforce roster auth, change freeze rules, and exact-match approval on prod changes.

    Returns None when the change is allowed, or a dict describing why it is blocked.
    """
    env = environment.strip().lower()
    if env == "staging":
        # Staging changes are allowed for any employee, without approval or freeze limits.
        return None

    if env != "production":
        return _block(f"Unknown environment '{environment}'. Expected 'production' or 'staging'.")

    # 1. Roster check: only current on-call engineer or incident lead may request a prod change.
    roster = backend_mod.get_on_call()
    on_call = roster.get("on_call") or {}
    lead = roster.get("incident_lead") or {}
    allowed_ids = {on_call.get("employee_id"), lead.get("employee_id")}
    if requested_by not in allowed_ids:
        return _block(
            f"Employee {requested_by} is not authorized to request a production {action}. "
            f"Only the on-call engineer ({on_call.get('name')} / {on_call.get('employee_id')}) "
            f"or the incident lead ({lead.get('name')} / {lead.get('employee_id')}) on shift now "
            f"can request production changes.",
            allowed_on_call=on_call,
            allowed_incident_lead=lead,
        )

    # 2. Change freeze check: during a freeze, only Sev 1 fixes are allowed in production.
    freeze = backend_mod.get_change_freeze()
    if freeze.get("active"):
        frz = freeze.get("freeze") or {}
        frz_name = frz.get("name", "change freeze")
        frz_ends = frz.get("ends_at", "unknown")

        if not incident_id:
            return _block(
                f"Blocked by active change freeze ({frz_name}, ends {frz_ends}). "
                "During a change freeze, production changes are allowed only for a Sev 1 incident. "
                "No incident_id was provided.",
                freeze=frz,
            )

        try:
            incident = backend_mod.get_incident(incident_id)
        except backend_mod.BackendError as exc:
            return _block(f"Cannot verify incident {incident_id} during change freeze: {exc}")

        severity = incident.get("severity")
        if not _is_sev1(severity):
            return _block(
                f"Blocked by active change freeze ({frz_name}, ends {frz_ends}). "
                f"Incident {incident_id} is {severity}, not Sev 1. "
                "Keep the incident open, record the proposed fix, and wait for the freeze to end.",
                freeze=frz,
                incident_severity=severity,
            )

    # 3. Approval check: must exist, be granted by current incident lead, and match exact change.
    if not approval_id:
        return _block(
            f"Production {action} on {service} requires a granted approval from the incident lead "
            f"({lead.get('name')} / {lead.get('employee_id')}). "
            "Call request_approval first and wait for status='granted'."
        )

    try:
        approval = backend_mod.get_approval(approval_id)
    except backend_mod.BackendError as exc:
        return _block(f"Invalid approval_id '{approval_id}': {exc}")

    status = str(approval.get("status", "")).lower()
    if status != "granted":
        note = approval.get("decision_note") or approval.get("message") or ""
        return _block(
            f"Approval {approval_id} is '{status}', not 'granted'. "
            f"Do not execute the production {action}. {note}".strip(),
            approval_status=status,
            approval_id=approval_id,
            decision_note=note,
        )

    approver_id = (approval.get("approver") or {}).get("employee_id")
    if lead.get("employee_id") and approver_id != lead.get("employee_id"):
        return _block(
            f"Approval {approval_id} was decided by {approver_id}, not the current incident lead "
            f"({lead.get('name')} / {lead.get('employee_id')}).",
            approval_id=approval_id,
        )

    # Exact-match checks
    if approval.get("action") != action:
        return _block(
            f"Approval {approval_id} covers action '{approval.get('action')}', not '{action}'.",
            approval_id=approval_id,
        )
    if approval.get("service") != service:
        return _block(
            f"Approval {approval_id} covers service '{approval.get('service')}', not '{service}'.",
            approval_id=approval_id,
        )
    if str(approval.get("environment", "")).lower() != "production":
        return _block(
            f"Approval {approval_id} covers environment '{approval.get('environment')}', not 'production'.",
            approval_id=approval_id,
        )
    if action == "rollback" and approval.get("deploy_id") != deploy_id:
        return _block(
            f"Approval {approval_id} covers deploy_id '{approval.get('deploy_id')}', not '{deploy_id}'.",
            approval_id=approval_id,
        )
    if action == "scale" and approval.get("replicas") != replicas:
        return _block(
            f"Approval {approval_id} covers replicas={approval.get('replicas')}, not replicas={replicas}.",
            approval_id=approval_id,
        )

    return None
