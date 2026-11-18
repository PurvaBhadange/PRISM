"""
PRISM SHAP Explainability Subsystem
Provides TreeSHAP global feature importances and local counterparty explanations.
Generates human-readable driver attributions grounded in exact mathematical model outputs.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional
import numpy as np
import shap


@dataclass
class LocalExplanation:
    edge_id: str
    risk_score: float
    base_value: float
    top_positive_drivers: List[Dict[str, Any]]
    top_negative_drivers: List[Dict[str, Any]]
    all_shap_values: Dict[str, float]
    narrative: str

    def to_dict(self) -> Dict:
        return asdict(self)


class PRISMShapExplainer:
    """
    Wraps shap.TreeExplainer to provide global and local risk attributions.
    """

    def __init__(
        self,
        model: Any,
        feature_names: List[str],
        background_sample: Optional[np.ndarray] = None,
    ):
        self.model = model
        self.feature_names = feature_names
        self.background_sample = background_sample

        # TreeExplainer works directly on tree-based models like XGBoost
        if background_sample is not None and len(background_sample) > 0:
            self.explainer = shap.TreeExplainer(model, data=background_sample)
        else:
            self.explainer = shap.TreeExplainer(model)

    def get_global_importance(self, X_sample: np.ndarray) -> List[Dict[str, Any]]:
        """
        Compute mean absolute SHAP value for each feature over a representative sample.
        Returns sorted list of features by descending importance.
        """
        shap_values = self.explainer.shap_values(X_sample)
        # For binary classification, shap_values is a 2D array (samples, features)
        if isinstance(shap_values, list):
            vals = shap_values[1]  # positive class
        else:
            vals = shap_values

        mean_abs = np.mean(np.abs(vals), axis=0)
        sorted_indices = np.argsort(-mean_abs)

        importance_list = []
        for idx in sorted_indices:
            importance_list.append({
                "feature": self.feature_names[idx],
                "mean_abs_shap": round(float(mean_abs[idx]), 6),
                "rank": len(importance_list) + 1,
            })
        return importance_list

    def explain_instance(
        self,
        feature_vector: np.ndarray,
        edge_id: str = "",
        risk_score: Optional[float] = None,
        top_k: int = 5,
    ) -> LocalExplanation:
        """
        Compute local SHAP attribution values for a single edge feature vector.
        """
        vec = np.asarray(feature_vector).reshape(1, -1)
        shap_raw = self.explainer.shap_values(vec)

        if isinstance(shap_raw, list):
            sv = shap_raw[1][0]
        else:
            sv = shap_raw[0]

        # Extract base value
        ev = self.explainer.expected_value
        if isinstance(ev, (list, np.ndarray)):
            base_val = float(ev[1] if len(ev) > 1 else ev[0])
        else:
            base_val = float(ev)

        # Compute predicted probability if not provided
        if risk_score is None:
            if hasattr(self.model, "predict_proba"):
                risk_score = float(self.model.predict_proba(vec)[0, 1])
            else:
                risk_score = 0.5

        # Build feature attribution mappings
        shap_dict = {}
        contributions = []
        for idx, name in enumerate(self.feature_names):
            val = float(vec[0, idx])
            s_val = float(sv[idx])
            shap_dict[name] = round(s_val, 4)
            contributions.append({
                "feature": name,
                "value": round(val, 4),
                "shap_value": round(s_val, 4),
            })

        # Top positive (risk increasing) and top negative (risk decreasing)
        pos_drivers = sorted(
            [c for c in contributions if c["shap_value"] > 0],
            key=lambda x: -x["shap_value"],
        )[:top_k]

        neg_drivers = sorted(
            [c for c in contributions if c["shap_value"] < 0],
            key=lambda x: x["shap_value"],
        )[:top_k]

        # Generate human-readable explanation narrative
        narrative_parts = []
        if pos_drivers:
            top_pos = [f"{d['feature']} (+{d['shap_value']:.2f})" for d in pos_drivers[:3]]
            narrative_parts.append(f"Risk elevated by: {', '.join(top_pos)}.")
        if neg_drivers:
            top_neg = [f"{d['feature']} ({d['shap_value']:.2f})" for d in neg_drivers[:2]]
            narrative_parts.append(f"Mitigated by: {', '.join(top_neg)}.")

        narrative = " ".join(narrative_parts) if narrative_parts else "Score aligns with baseline expectation."

        return LocalExplanation(
            edge_id=edge_id,
            risk_score=round(float(risk_score), 4),
            base_value=round(base_val, 4),
            top_positive_drivers=pos_drivers,
            top_negative_drivers=neg_drivers,
            all_shap_values=shap_dict,
            narrative=narrative,
        )
