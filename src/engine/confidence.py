"""
Layer 3: Confidence scoring for predictions.
"""


def calculate_confidence(
    physics_score: float,
    data_completeness: float,
    model_agreement: float = 1.0,
) -> dict:
    """
    Calculate confidence in a prediction.

    Args:
        physics_score: Combined physics score (0-1)
        data_completeness: What fraction of features are available (0-1)
        model_agreement: Do physics and pattern scores agree? (0-1)

    Returns:
        Dict with confidence score and reasoning.
    """
    confidence = (
        0.4 * data_completeness
        + 0.3 * model_agreement
        + 0.3 * (1.0 - abs(physics_score - 0.5) * 2)  # extreme scores = more confident
    )

    # Build reasoning
    reasons = []
    if data_completeness < 0.5:
        reasons.append("Low data completeness - missing features")
    if data_completeness > 0.8:
        reasons.append("High data completeness")
    if model_agreement < 0.5:
        reasons.append("Physics and pattern models disagree")
    if physics_score > 0.8:
        reasons.append("Strong physics indicators of high damage")
    elif physics_score < 0.2:
        reasons.append("Physics indicators suggest low damage")

    return {
        "confidence": min(1.0, max(0.0, confidence)),
        "data_completeness": data_completeness,
        "model_agreement": model_agreement,
        "reasoning": "; ".join(reasons) if reasons else "Moderate confidence",
    }
