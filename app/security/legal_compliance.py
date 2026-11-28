"""
Nexus - Legal Compliance Framework.

Implements legal compliance gates for intelligence operations
following Vietnamese legal framework:

- Criminal Procedure & Warrant Governance
- Cybersecurity Law & Incident Response
- Anti-Money Laundering Compliance
- Classified Information Protection Policy
- Information Technology Regulations

Ensures operations have proper legal authority before execution.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

import structlog

logger = structlog.get_logger(__name__)


class LegalBasis(str, Enum):
    """Legal basis for intelligence/security operations."""
    # Criminal Procedure Authorization
    CRIMINAL_INVESTIGATION = "criminal_investigation"  # Authorized investigative body
    SEARCH_WARRANT = "search_warrant"                  # Judicial search warrant
    SEIZURE_ORDER = "seizure_order"                    # Seizure order
    SURVEILLANCE_ORDER = "surveillance_order"          # Special investigative measure
    WIRETAP_ORDER = "wiretap_order"                    # Lawful interception warrant
    DATA_INTERCEPTION = "data_interception"            # Electronic data collection warrant

    # Cybersecurity Governance
    CYBER_SECURITY_RESPONSE = "cyber_security_response"  # Preventive defense
    CYBER_EMERGENCY = "cyber_emergency"                  # Emergency incident response
    CYBER_INVESTIGATION = "cyber_investigation"          # Cybercrime investigation

    # Anti-Money Laundering Governance
    AML_INVESTIGATION = "aml_investigation"            # AML investigation
    STR_ANALYSIS = "str_analysis"                      # Suspicious Transaction Report analysis
    ASSET_FREEZE = "asset_freeze"                      # Temporary asset freeze

    # Administrative
    SECURITY_ASSESSMENT = "security_assessment"         # Authorized security assessment
    PENETRATION_TEST = "penetration_test"              # Authorized penetration test
    TRAINING_EXERCISE = "training_exercise"            # Training / tabletop exercise
    OPEN_SOURCE = "open_source"                        # Open-source intelligence (no warrant required)


class ApprovalAuthority(str, Enum):
    """Authority levels for approval chain."""
    TEAM_LEAD = "team_lead"                 # Team lead
    DEPARTMENT_HEAD = "department_head"      # Department head
    DEPUTY_DIRECTOR = "deputy_director"      # Deputy director
    DIRECTOR = "director"                    # Director
    PROCURATOR = "procurator"               # Prosecutor / oversight counsel
    COURT = "court"                         # Judicial authority / court warrant
    MINISTER = "minister"                   # Executive / ministerial level


# Required approval level per operation type
APPROVAL_REQUIREMENTS: Dict[str, Dict[str, Any]] = {
    "osint_collection": {
        "legal_basis": [LegalBasis.OPEN_SOURCE],
        "min_authority": ApprovalAuthority.TEAM_LEAD,
        "requires_warrant": False,
        "requires_procurator": False,
        "notes": "Open-source collection does not require a judicial warrant",
    },
    "security_assessment": {
        "legal_basis": [LegalBasis.SECURITY_ASSESSMENT, LegalBasis.PENETRATION_TEST],
        "min_authority": ApprovalAuthority.DEPARTMENT_HEAD,
        "requires_warrant": False,
        "requires_procurator": False,
        "notes": "Requires written authorization from the system owner",
    },
    "network_surveillance": {
        "legal_basis": [LegalBasis.SURVEILLANCE_ORDER, LegalBasis.CYBER_INVESTIGATION],
        "min_authority": ApprovalAuthority.DEPUTY_DIRECTOR,
        "requires_warrant": True,
        "requires_procurator": True,
        "notes": "Special investigative measure requiring prosecutorial oversight approval",
        "max_duration_days": 60,
        "renewal_authority": ApprovalAuthority.DIRECTOR,
    },
    "communications_interception": {
        "legal_basis": [LegalBasis.WIRETAP_ORDER, LegalBasis.DATA_INTERCEPTION],
        "min_authority": ApprovalAuthority.DIRECTOR,
        "requires_warrant": True,
        "requires_procurator": True,
        "notes": "Lawful interception requires senior prosecutorial/judicial approval",
        "max_duration_days": 60,
        "renewal_authority": ApprovalAuthority.DIRECTOR,
    },
    "financial_investigation": {
        "legal_basis": [LegalBasis.AML_INVESTIGATION, LegalBasis.STR_ANALYSIS],
        "min_authority": ApprovalAuthority.DEPARTMENT_HEAD,
        "requires_warrant": False,
        "requires_procurator": False,
        "notes": "AML compliance: authorized financial intelligence units may request institutional records",
    },
    "asset_freeze": {
        "legal_basis": [LegalBasis.ASSET_FREEZE],
        "min_authority": ApprovalAuthority.DIRECTOR,
        "requires_warrant": True,
        "requires_procurator": True,
        "notes": "Temporary asset freeze limited to 3 business days pending formal order",
        "max_duration_days": 3,
    },
    "search_and_seizure": {
        "legal_basis": [LegalBasis.SEARCH_WARRANT, LegalBasis.SEIZURE_ORDER],
        "min_authority": ApprovalAuthority.COURT,
        "requires_warrant": True,
        "requires_procurator": True,
        "notes": "Search/seizure warrant issued by investigative authority with oversight approval",
    },
    "cyber_emergency_response": {
        "legal_basis": [LegalBasis.CYBER_EMERGENCY, LegalBasis.CYBER_SECURITY_RESPONSE],
        "min_authority": ApprovalAuthority.DEPARTMENT_HEAD,
        "requires_warrant": False,
        "requires_procurator": False,
        "notes": "Emergency cybersecurity response may proceed immediately with post-incident reporting",
        "report_within_hours": 24,
    },
}


@dataclass
class LegalApproval:
    """A legal approval in the authorization chain."""
    authority: ApprovalAuthority
    approver_name: str = ""
    approved_at: str = ""
    approval_reference: str = ""  # Document/decision number
    scope: str = ""
    conditions: List[str] = field(default_factory=list)
    expires_at: str = ""
    status: str = "pending"  # pending, approved, denied, expired


@dataclass
class OperationAuthorization:
    """Complete authorization record for an operation."""
    operation_id: str = ""
    operation_type: str = ""
    legal_basis: List[LegalBasis] = field(default_factory=list)
    approvals: List[LegalApproval] = field(default_factory=list)
    targets: List[str] = field(default_factory=list)
    scope_description: str = ""
    constraints: List[str] = field(default_factory=list)
    start_date: str = ""
    end_date: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    status: str = "pending"  # pending, authorized, denied, expired, completed


class LegalComplianceEngine:
    """
    Enforces legal compliance for intelligence operations.

    Validates that operations have proper legal authority,
    required approvals at correct levels, and maintains
    audit trail for legal proceedings.
    """

    def __init__(self) -> None:
        self._authorizations: Dict[str, OperationAuthorization] = {}
        self._compliance_log: List[Dict[str, Any]] = []

    def get_requirements(self, operation_type: str) -> Dict[str, Any]:
        """Get legal requirements for an operation type."""
        return APPROVAL_REQUIREMENTS.get(operation_type, {})

    def create_authorization(
        self,
        operation_type: str,
        targets: List[str],
        scope: str,
        legal_basis: Optional[List[LegalBasis]] = None,
    ) -> OperationAuthorization:
        """Create an authorization request for an operation."""
        import uuid
        requirements = self.get_requirements(operation_type)

        auth = OperationAuthorization(
            operation_id=f"AUTH-{str(uuid.uuid4())[:8].upper()}",
            operation_type=operation_type,
            legal_basis=legal_basis or requirements.get("legal_basis", []),
            targets=targets,
            scope_description=scope,
            constraints=[requirements.get("notes", "")],
        )

        max_days = requirements.get("max_duration_days")
        if max_days:
            auth.constraints.append(f"Maximum duration: {max_days} days")

        self._authorizations[auth.operation_id] = auth
        self._log("authorization_created", auth.operation_id, operation_type)
        return auth

    def add_approval(
        self,
        operation_id: str,
        approval: LegalApproval,
    ) -> bool:
        """Add an approval to an authorization."""
        auth = self._authorizations.get(operation_id)
        if not auth:
            return False

        approval.approved_at = datetime.now(timezone.utc).isoformat()
        auth.approvals.append(approval)
        self._log(
            "approval_added", operation_id,
            f"{approval.authority.value}: {approval.status}",
        )
        return True

    def validate_authorization(self, operation_id: str) -> Dict[str, Any]:
        """
        Validate if operation has all required approvals.

        Returns validation result with pass/fail and missing items.
        """
        auth = self._authorizations.get(operation_id)
        if not auth:
            return {"valid": False, "reason": "authorization_not_found"}

        requirements = self.get_requirements(auth.operation_type)
        if not requirements:
            return {"valid": True, "reason": "no_specific_requirements", "warnings": ["Operation type has no defined requirements"]}

        issues: List[str] = []

        # Check minimum authority level
        min_authority = requirements.get("min_authority")
        if min_authority:
            approved_levels = [
                a.authority for a in auth.approvals if a.status == "approved"
            ]
            if not approved_levels:
                issues.append(f"Missing approval (required: {min_authority.value})")
            elif max(approved_levels, key=lambda x: list(ApprovalAuthority).index(x)) < min_authority:
                issues.append(f"Insufficient approval authority (required: {min_authority.value})")

        # Check warrant requirement
        if requirements.get("requires_warrant"):
            warrant_approvals = [
                a for a in auth.approvals
                if a.authority in (ApprovalAuthority.COURT, ApprovalAuthority.DIRECTOR)
                and a.status == "approved"
            ]
            if not warrant_approvals:
                issues.append("Missing formal warrant/order from authorized authority")

        # Check procurator oversight
        if requirements.get("requires_procurator"):
            procurator_approvals = [
                a for a in auth.approvals
                if a.authority == ApprovalAuthority.PROCURATOR
                and a.status == "approved"
            ]
            if not procurator_approvals:
                issues.append("Missing prosecutorial/oversight approval")

        # Check expiration
        if auth.end_date:
            try:
                end = datetime.fromisoformat(auth.end_date)
                if end < datetime.now(timezone.utc):
                    issues.append("Authorization has expired")
            except ValueError:
                pass

        valid = len(issues) == 0
        if valid:
            auth.status = "authorized"
        else:
            auth.status = "pending"

        self._log(
            "validation_result", operation_id,
            "PASS" if valid else f"FAIL: {'; '.join(issues)}",
        )

        return {
            "valid": valid,
            "operation_id": operation_id,
            "operation_type": auth.operation_type,
            "issues": issues,
            "approvals_count": len([a for a in auth.approvals if a.status == "approved"]),
            "requirements": requirements,
        }

    def check_operation_permitted(
        self,
        operation_type: str,
        targets: List[str],
    ) -> Dict[str, Any]:
        """
        Quick check if an operation type is permitted given requirements.

        Returns guidance on what approvals are needed.
        """
        requirements = self.get_requirements(operation_type)
        if not requirements:
            return {
                "permitted": True,
                "guidance": "No special statutory authorization required for this activity type",
                "recommendations": ["Document all actions for audit trail"],
            }

        guidance_parts: List[str] = []
        guidance_parts.append(f"Legal basis: {', '.join(lb.value for lb in requirements.get('legal_basis', []))}")
        guidance_parts.append(f"Minimum approval authority: {requirements['min_authority'].value}")

        if requirements.get("requires_warrant"):
            guidance_parts.append("⚠️ REQUIRES FORMAL WARRANT/ORDER from authorized authority")
        if requirements.get("requires_procurator"):
            guidance_parts.append("⚠️ REQUIRES OVERSIGHT / PROSECUTORIAL APPROVAL")

        max_days = requirements.get("max_duration_days")
        if max_days:
            guidance_parts.append(f"Maximum duration: {max_days} days")

        if requirements.get("notes"):
            guidance_parts.append(f"Note: {requirements['notes']}")

        return {
            "permitted": not requirements.get("requires_warrant", False),
            "requires_authorization": requirements.get("requires_warrant", False),
            "guidance": "\n".join(guidance_parts),
            "min_authority": requirements["min_authority"].value,
        }

    def _log(self, event_type: str, operation_id: str, detail: str = "") -> None:
        """Log compliance event."""
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event": event_type,
            "operation_id": operation_id,
            "detail": detail,
        }
        self._compliance_log.append(entry)
        logger.info("legal_compliance", **entry)

    def get_compliance_log(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get recent compliance log."""
        return self._compliance_log[-limit:]
