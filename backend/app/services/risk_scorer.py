"""
Risk Scoring Module for calculating security risk scores
"""
from typing import Dict, List, Any
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class RiskScorer:
    """Calculate risk scores for security findings"""

    # Severity weights
    SEVERITY_WEIGHTS = {
        "critical": 100,
        "high": 75,
        "medium": 40,
        "low": 20,
        "info": 5,
    }

    # Exposure multipliers
    EXPOSURE_MULTIPLIERS = {
        "public": 1.5,  # Publicly accessible
        "internal": 1.0,  # Internal network only
        "private": 0.8,  # Private/isolated
    }

    # Resource criticality weights
    CRITICALITY_WEIGHTS = {
        "production": 1.5,
        "staging": 1.2,
        "development": 1.0,
        "test": 0.8,
    }

    def calculate_finding_risk_score(
        self,
        severity: str,
        resource_config: Dict[str, Any],
        resource_tags: Dict[str, str] = None,
    ) -> float:
        """
        Calculate risk score for a finding

        Args:
            severity: Severity level (critical, high, medium, low, info)
            resource_config: Resource configuration
            resource_tags: Resource tags

        Returns:
            Risk score (0-100)
        """
        # Base score from severity
        base_score = self.SEVERITY_WEIGHTS.get(severity.lower(), 40)

        # Calculate exposure factor
        exposure = self._calculate_exposure(resource_config)
        exposure_multiplier = self.EXPOSURE_MULTIPLIERS.get(exposure, 1.0)

        # Calculate criticality factor
        criticality = self._determine_criticality(resource_tags or {})
        criticality_multiplier = self.CRITICALITY_WEIGHTS.get(criticality, 1.0)

        # Calculate final score
        risk_score = base_score * exposure_multiplier * criticality_multiplier

        # Cap at 100
        return min(risk_score, 100.0)

    def _calculate_exposure(self, resource_config: Dict[str, Any]) -> str:
        """
        Determine resource exposure level

        Args:
            resource_config: Resource configuration

        Returns:
            Exposure level (public, internal, private)
        """
        # Check for public access indicators
        config_str = str(resource_config).lower()

        # Check for public indicators
        if any(
            indicator in config_str
            for indicator in [
                "0.0.0.0/0",
                "public",
                "allUsers",
                "allAuthenticatedUsers",
                "*",
                "internet",
            ]
        ):
            return "public"

        # Check for internal indicators
        if any(
            indicator in config_str
            for indicator in ["internal", "vpc", "vnet", "private"]
        ):
            return "private"

        return "internal"

    def _determine_criticality(self, tags: Dict[str, str]) -> str:
        """
        Determine resource criticality from tags

        Args:
            tags: Resource tags

        Returns:
            Criticality level (production, staging, development, test)
        """
        # Common tag keys for environment
        env_keys = ["environment", "env", "Environment", "Env", "stage", "Stage"]

        for key in env_keys:
            if key in tags:
                env_value = tags[key].lower()
                if "prod" in env_value:
                    return "production"
                elif "stag" in env_value:
                    return "staging"
                elif "dev" in env_value:
                    return "development"
                elif "test" in env_value:
                    return "test"

        # Default to production for safety
        return "production"

    def calculate_account_score(
        self, findings: List[Dict[str, Any]], total_resources: int
    ) -> Dict[str, Any]:
        """
        Calculate overall security score for an account

        Args:
            findings: List of findings
            total_resources: Total number of resources scanned

        Returns:
            Score dictionary with breakdown
        """
        if total_resources == 0:
            return {
                "score": 100.0,
                "grade": "A",
                "critical_count": 0,
                "high_count": 0,
                "medium_count": 0,
                "low_count": 0,
                "info_count": 0,
                "total_findings": 0,
                "compliant_resources": 0,
                "total_resources": 0,
            }

        # Count findings by severity
        severity_counts = {
            "critical": 0,
            "high": 0,
            "medium": 0,
            "low": 0,
            "info": 0,
        }

        for finding in findings:
            severity = finding.get("severity", "info").lower()
            if severity in severity_counts:
                severity_counts[severity] += 1

        # Calculate deductions
        deductions = (
            severity_counts["critical"] * 20
            + severity_counts["high"] * 10
            + severity_counts["medium"] * 5
            + severity_counts["low"] * 2
            + severity_counts["info"] * 0.5
        )

        # Calculate score (start at 100, deduct based on findings)
        score = max(0, 100 - deductions)

        # Calculate compliant resources
        non_compliant_resources = len(set(f.get("resource_id") for f in findings))
        compliant_resources = total_resources - non_compliant_resources

        # Determine grade
        grade = self._calculate_grade(score)

        return {
            "score": round(score, 2),
            "grade": grade,
            "critical_count": severity_counts["critical"],
            "high_count": severity_counts["high"],
            "medium_count": severity_counts["medium"],
            "low_count": severity_counts["low"],
            "info_count": severity_counts["info"],
            "total_findings": len(findings),
            "compliant_resources": compliant_resources,
            "total_resources": total_resources,
            "calculated_at": datetime.utcnow().isoformat(),
        }

    def _calculate_grade(self, score: float) -> str:
        """
        Calculate letter grade from score

        Args:
            score: Security score (0-100)

        Returns:
            Letter grade (A-F)
        """
        if score >= 90:
            return "A"
        elif score >= 80:
            return "B"
        elif score >= 70:
            return "C"
        elif score >= 60:
            return "D"
        else:
            return "F"

    def calculate_trend(
        self, current_score: float, previous_scores: List[float]
    ) -> Dict[str, Any]:
        """
        Calculate score trend

        Args:
            current_score: Current security score
            previous_scores: List of previous scores

        Returns:
            Trend analysis
        """
        if not previous_scores:
            return {
                "direction": "stable",
                "change": 0,
                "percentage_change": 0,
            }

        last_score = previous_scores[-1]
        change = current_score - last_score
        percentage_change = (change / last_score * 100) if last_score > 0 else 0

        if change > 5:
            direction = "improving"
        elif change < -5:
            direction = "declining"
        else:
            direction = "stable"

        return {
            "direction": direction,
            "change": round(change, 2),
            "percentage_change": round(percentage_change, 2),
        }
