"""Provider interfaces for the two-stage diagnosis workflow.

Stage 1 (anomaly detection) decides whether the engine is healthy or anomalous.
Stage 2 (fault classification) names the fault and only runs when Stage 1 flags an anomaly.

Providers never fabricate output: when a model is not available they return status
"unavailable" with a message explaining what is missing.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class AnomalyResult:
    status: str  # ok | unavailable | error
    message: str
    is_anomaly: bool | None = None


@dataclass
class FaultResult:
    status: str  # ok | unavailable | error
    message: str
    fault_type: str | None = None


class AnomalyDetector(ABC):
    name: str = "anomaly_detector"

    @abstractmethod
    def describe(self) -> dict:
        """Return name, provider, status ("available"|"unavailable") and a short message."""

    @abstractmethod
    def detect(self, sensors: dict[str, float], load_bin: int) -> AnomalyResult: ...


class FaultClassifier(ABC):
    name: str = "fault_classifier"

    @abstractmethod
    def describe(self) -> dict: ...

    @abstractmethod
    def classify(self, sensors: dict[str, float], load_bin: int) -> FaultResult: ...
