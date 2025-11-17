"""
Rule Engine for evaluating security rules against cloud resources
"""
import yaml
import json
import os
from typing import Dict, List, Any, Optional
from pathlib import Path
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


class RuleEngine:
    """Engine for loading and evaluating security rules"""

    def __init__(self, rules_directory: str = "rules"):
        self.rules_directory = Path(rules_directory)
        self.rules: List[Dict[str, Any]] = []
        self.load_rules()

    def load_rules(self):
        """Load all rules from YAML/JSON files"""
        self.rules = []

        if not self.rules_directory.exists():
            logger.warning(f"Rules directory {self.rules_directory} does not exist")
            return

        # Walk through rules directory
        for rule_file in self.rules_directory.rglob("*.yaml"):
            try:
                with open(rule_file, "r") as f:
                    rule_data = yaml.safe_load(f)
                    if rule_data:
                        rule_data["_source_file"] = str(rule_file)
                        self.rules.append(rule_data)
                        logger.info(f"Loaded rule: {rule_data.get('id', 'unknown')}")
            except Exception as e:
                logger.error(f"Error loading rule from {rule_file}: {e}")

        for rule_file in self.rules_directory.rglob("*.json"):
            try:
                with open(rule_file, "r") as f:
                    rule_data = json.load(f)
                    if rule_data:
                        rule_data["_source_file"] = str(rule_file)
                        self.rules.append(rule_data)
                        logger.info(f"Loaded rule: {rule_data.get('id', 'unknown')}")
            except Exception as e:
                logger.error(f"Error loading rule from {rule_file}: {e}")

        logger.info(f"Total rules loaded: {len(self.rules)}")

    def evaluate_resource(
        self, resource: Dict[str, Any], rules: Optional[List[Dict[str, Any]]] = None
    ) -> List[Dict[str, Any]]:
        """
        Evaluate a resource against rules

        Args:
            resource: Resource to evaluate
            rules: Optional list of specific rules to evaluate (defaults to all)

        Returns:
            List of findings
        """
        findings = []
        rules_to_check = rules or self.rules

        for rule in rules_to_check:
            # Check if rule applies to this resource
            if not self._rule_applies(rule, resource):
                continue

            # Evaluate conditions
            passed = self._evaluate_conditions(rule.get("conditions", []), resource)

            # If conditions failed, create a finding
            if not passed:
                finding = self._create_finding(rule, resource)
                findings.append(finding)

        return findings

    def _rule_applies(self, rule: Dict[str, Any], resource: Dict[str, Any]) -> bool:
        """
        Check if a rule applies to a resource

        Args:
            rule: Rule definition
            resource: Resource to check

        Returns:
            bool: True if rule applies to resource
        """
        # Check provider
        if rule.get("provider") != resource.get("provider"):
            return False

        # Check service
        if rule.get("service") != resource.get("service"):
            return False

        # Check resource type
        if rule.get("resource_type") != resource.get("resource_type"):
            return False

        # Check if rule is active
        if not rule.get("is_active", True):
            return False

        return True

    def _evaluate_conditions(
        self, conditions: List[Dict[str, Any]], resource: Dict[str, Any]
    ) -> bool:
        """
        Evaluate rule conditions against resource

        Args:
            conditions: List of conditions to check
            resource: Resource to evaluate

        Returns:
            bool: True if all conditions pass
        """
        if not conditions:
            return True

        for condition in conditions:
            if not self._evaluate_condition(condition, resource):
                return False

        return True

    def _evaluate_condition(
        self, condition: Dict[str, Any], resource: Dict[str, Any]
    ) -> bool:
        """
        Evaluate a single condition

        Args:
            condition: Condition to evaluate
            resource: Resource to check

        Returns:
            bool: True if condition passes
        """
        field = condition.get("field")
        operator = condition.get("operator")
        value = condition.get("value")

        # Get field value from resource configuration
        field_value = self._get_nested_field(resource.get("configuration", {}), field)

        # Evaluate based on operator
        if operator == "equals":
            return field_value == value
        elif operator == "not_equals":
            return field_value != value
        elif operator == "contains":
            if isinstance(field_value, (list, str)):
                return value in field_value
            return False
        elif operator == "not_contains":
            if isinstance(field_value, (list, str)):
                return value not in field_value
            return True
        elif operator == "exists":
            return field_value is not None
        elif operator == "not_exists":
            return field_value is None
        elif operator == "greater_than":
            try:
                return float(field_value) > float(value)
            except (ValueError, TypeError):
                return False
        elif operator == "less_than":
            try:
                return float(field_value) < float(value)
            except (ValueError, TypeError):
                return False
        elif operator == "in":
            return field_value in value
        elif operator == "not_in":
            return field_value not in value
        elif operator == "regex":
            import re
            if field_value:
                return bool(re.search(value, str(field_value)))
            return False
        elif operator == "is_empty":
            if isinstance(field_value, (list, dict, str)):
                return len(field_value) == 0
            return field_value is None
        elif operator == "is_not_empty":
            if isinstance(field_value, (list, dict, str)):
                return len(field_value) > 0
            return field_value is not None
        elif operator == "any":
            # Check if any item in a list matches
            if isinstance(field_value, list):
                for item in field_value:
                    if self._check_value(item, condition.get("match"), value):
                        return False  # Found violation
            return True
        elif operator == "all":
            # Check if all items in a list match
            if isinstance(field_value, list):
                for item in field_value:
                    if not self._check_value(item, condition.get("match"), value):
                        return False
            return True
        else:
            logger.warning(f"Unknown operator: {operator}")
            return True

    def _check_value(self, item: Any, match_type: str, value: Any) -> bool:
        """Helper to check value based on match type"""
        if match_type == "equals":
            return item == value
        elif match_type == "contains":
            return value in str(item)
        return False

    def _get_nested_field(self, obj: Dict[str, Any], field_path: str) -> Any:
        """
        Get nested field value using dot notation

        Args:
            obj: Object to extract from
            field_path: Dot-separated field path (e.g., "settings.encryption.enabled")

        Returns:
            Field value or None if not found
        """
        parts = field_path.split(".")
        current = obj

        for part in parts:
            if isinstance(current, dict):
                current = current.get(part)
            elif isinstance(current, list) and part.isdigit():
                idx = int(part)
                current = current[idx] if idx < len(current) else None
            else:
                return None

            if current is None:
                return None

        return current

    def _create_finding(
        self, rule: Dict[str, Any], resource: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Create a finding from a failed rule

        Args:
            rule: Rule that failed
            resource: Resource that failed the rule

        Returns:
            Finding dictionary
        """
        return {
            "rule_id": rule.get("id"),
            "rule_name": rule.get("name"),
            "description": rule.get("description"),
            "severity": rule.get("severity", "medium"),
            "provider": resource.get("provider"),
            "service": resource.get("service"),
            "resource_type": resource.get("resource_type"),
            "resource_id": resource.get("resource_id"),
            "resource_arn": resource.get("resource_arn"),
            "resource_name": resource.get("name"),
            "region": resource.get("region"),
            "configuration": resource.get("configuration"),
            "evidence": self._extract_evidence(rule, resource),
            "remediation": rule.get("remediation"),
            "compliance_frameworks": rule.get("compliance_frameworks", []),
            "references": rule.get("references", []),
            "detected_at": datetime.utcnow().isoformat(),
        }

    def _extract_evidence(
        self, rule: Dict[str, Any], resource: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Extract evidence showing why the rule failed

        Args:
            rule: Rule that failed
            resource: Resource that failed

        Returns:
            Evidence dictionary
        """
        evidence = {}

        for condition in rule.get("conditions", []):
            field = condition.get("field")
            field_value = self._get_nested_field(
                resource.get("configuration", {}), field
            )
            evidence[field] = {
                "actual": field_value,
                "expected": condition.get("value"),
                "operator": condition.get("operator"),
            }

        return evidence

    def get_rules_by_provider(self, provider: str) -> List[Dict[str, Any]]:
        """Get all rules for a specific provider"""
        return [rule for rule in self.rules if rule.get("provider") == provider]

    def get_rules_by_severity(self, severity: str) -> List[Dict[str, Any]]:
        """Get all rules of a specific severity"""
        return [rule for rule in self.rules if rule.get("severity") == severity]

    def get_rules_by_compliance(self, framework: str) -> List[Dict[str, Any]]:
        """Get all rules for a compliance framework"""
        return [
            rule
            for rule in self.rules
            if framework in rule.get("compliance_frameworks", [])
        ]

    def get_rule_by_id(self, rule_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific rule by ID"""
        for rule in self.rules:
            if rule.get("id") == rule_id:
                return rule
        return None
