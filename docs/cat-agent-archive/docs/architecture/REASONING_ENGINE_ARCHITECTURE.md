# Reasoning Engine Architecture

**Created:** Feb 5, 2026
**Status:** Technical vision document

---

## Overview

The Spatial Reasoning Engine is the core IP that persists across all product phases. It takes spatial/temporal inputs about the physical world and outputs decisions, predictions, and actions.

```
┌─────────────────────────────────────────────────────────────────┐
│                   SPATIAL REASONING ENGINE                       │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│   INPUTS              REASONING LAYERS           OUTPUTS         │
│   ──────              ────────────────           ───────         │
│                                                                  │
│   ┌─────────┐        ┌──────────────┐         ┌─────────┐       │
│   │ Spatial │───────►│   Physics    │────────►│Decision │       │
│   │  Data   │        │    Layer     │         │         │       │
│   └─────────┘        └──────────────┘         └─────────┘       │
│                             │                                    │
│   ┌─────────┐        ┌──────────────┐         ┌─────────┐       │
│   │Temporal │───────►│   Pattern    │────────►│Prediction│      │
│   │  Data   │        │    Layer     │         │         │       │
│   └─────────┘        └──────────────┘         └─────────┘       │
│                             │                                    │
│   ┌─────────┐        ┌──────────────┐         ┌─────────┐       │
│   │ Sensor  │───────►│  Uncertainty │────────►│ Action  │       │
│   │  Data   │        │    Layer     │         │         │       │
│   └─────────┘        └──────────────┘         └─────────┘       │
│                             │                                    │
│                      ┌──────────────┐                            │
│                      │ Calibration  │◄──── Ground Truth          │
│                      │    Loop      │       Feedback             │
│                      └──────────────┘                            │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## Input Layer

### 1. Spatial Data
```
┌─────────────────────────────────────────────┐
│ SPATIAL INPUTS                              │
├─────────────────────────────────────────────┤
│ • Event perimeter (fire, flood, storm)      │
│ • Building footprints (location, geometry)  │
│ • Terrain (elevation, slope, aspect)        │
│ • Land cover / fuel load                    │
│ • Infrastructure (roads, utilities)         │
│ • Administrative boundaries                 │
│ • Historical event data                     │
└─────────────────────────────────────────────┘
```

### 2. Temporal Data
```
┌─────────────────────────────────────────────┐
│ TEMPORAL INPUTS                             │
├─────────────────────────────────────────────┤
│ • Event progression (perimeter over time)   │
│ • Weather (wind, humidity, temperature)     │
│ • Time of day / season                      │
│ • Historical patterns (when do fires peak?) │
│ • Response timelines                        │
└─────────────────────────────────────────────┘
```

### 3. Sensor Data (Future)
```
┌─────────────────────────────────────────────┐
│ SENSOR INPUTS                               │
├─────────────────────────────────────────────┤
│ • Satellite imagery                         │
│ • Drone feeds                               │
│ • IoT sensors (smoke, temperature)          │
│ • Robot perception (cameras, lidar)         │
│ • Crowd-sourced reports                     │
└─────────────────────────────────────────────┘
```

---

## Reasoning Layers

### Layer 1: Physics Engine

First-principles models that don't need training data.

```python
# Example: Fire spread physics
class FirePhysicsLayer:
    """
    Rothermel fire spread model + extensions
    """

    def calculate_spread_rate(self, fuel, slope, wind):
        """Rate of spread based on fuel, terrain, weather"""
        # Rothermel equation
        R = R0 * (1 + phi_slope + phi_wind)
        return R

    def calculate_radiant_heat(self, distance, flame_length):
        """Radiant heat flux at distance from fire"""
        # Stefan-Boltzmann + view factor
        q = sigma * T^4 * view_factor(distance, flame_length)
        return q

    def calculate_ember_probability(self, distance, wind_speed):
        """Probability of ember landing at distance"""
        # Empirical ember transport model
        return ember_density(distance, wind_speed)

    def calculate_exposure_score(self, building, fire):
        """Combined physics-based exposure score"""
        return weighted_combination(
            radiant_heat=self.calculate_radiant_heat(...),
            ember_prob=self.calculate_ember_probability(...),
            spread_time=self.calculate_time_to_arrival(...)
        )
```

### Layer 2: Pattern Learning

Learned patterns from historical data.

```python
# Example: Pattern layer that improves with data
class PatternLayer:
    """
    Learned patterns calibrated against ground truth
    """

    def __init__(self):
        self.feature_weights = {}  # Learned from outcomes
        self.historical_patterns = {}

    def extract_features(self, building, event):
        """Extract features for prediction"""
        return {
            'distance_to_edge': ...,
            'wind_exposure': ...,
            'terrain_risk': ...,
            'structure_type': ...,
            'vegetation_density': ...,
            # ... more features
        }

    def predict_damage(self, features):
        """Predict damage probability from features"""
        # Weighted combination learned from calibration
        score = sum(
            self.feature_weights[f] * features[f]
            for f in features
        )
        return sigmoid(score)

    def calibrate(self, predictions, outcomes):
        """Update weights based on ground truth"""
        # Adjust weights to minimize prediction error
        self.feature_weights = optimize(
            predictions, outcomes, self.feature_weights
        )
```

### Layer 3: Uncertainty Quantification

Know what you don't know.

```python
# Example: Uncertainty layer
class UncertaintyLayer:
    """
    Quantify confidence in predictions
    """

    def calculate_confidence(self, prediction, context):
        """How confident are we in this prediction?"""
        factors = {
            'data_quality': self.assess_data_quality(context),
            'model_coverage': self.assess_model_coverage(context),
            'historical_match': self.assess_historical_match(context),
            'physics_vs_pattern': self.assess_model_agreement(context)
        }
        return aggregate_confidence(factors)

    def generate_bounds(self, prediction, confidence):
        """Generate uncertainty bounds"""
        return {
            'point_estimate': prediction,
            'lower_bound': prediction - margin(confidence),
            'upper_bound': prediction + margin(confidence),
            'confidence': confidence
        }

    def flag_for_review(self, prediction, confidence):
        """Determine if human review needed"""
        if confidence < CONFIDENCE_THRESHOLD:
            return True
        if self.is_edge_case(prediction):
            return True
        return False
```

### Layer 4: Calibration Loop

The flywheel that makes everything better.

```python
# Example: Calibration loop
class CalibrationLoop:
    """
    Compare predictions to outcomes, improve over time
    """

    def record_prediction(self, entity_id, prediction, context):
        """Store prediction for later calibration"""
        self.predictions_db.insert({
            'entity_id': entity_id,
            'prediction': prediction,
            'context': context,
            'timestamp': now()
        })

    def record_outcome(self, entity_id, outcome):
        """Record actual outcome when known"""
        self.outcomes_db.insert({
            'entity_id': entity_id,
            'outcome': outcome,
            'timestamp': now()
        })

    def run_calibration(self, event_id):
        """After event closes, calibrate models"""
        predictions = self.get_predictions(event_id)
        outcomes = self.get_outcomes(event_id)

        # Calculate accuracy metrics
        metrics = self.calculate_metrics(predictions, outcomes)

        # Update pattern layer weights
        self.pattern_layer.calibrate(predictions, outcomes)

        # Update physics layer parameters if needed
        self.physics_layer.adjust_parameters(predictions, outcomes)

        # Store calibration results
        self.calibration_history.append(metrics)

        return metrics
```

---

## Output Layer

### 1. Decisions (Triage)
```json
{
  "entity_id": "building-123",
  "decision": "FAST_TRACK_TOTAL_LOSS",
  "confidence": 0.87,
  "reasoning": "450m inside perimeter, high radiant heat exposure",
  "recommended_action": "Desk settlement without inspection",
  "alternatives": ["INSPECT_PRIORITY_1", "DESK_REVIEW"]
}
```

### 2. Predictions (Forecast)
```json
{
  "entity_id": "building-456",
  "prediction": {
    "damage_probability": 0.73,
    "expected_damage_level": "MAJOR",
    "time_to_impact": "2.5 hours"
  },
  "confidence": 0.65,
  "uncertainty_bounds": [0.58, 0.88]
}
```

### 3. Actions (Robotics - Future)
```json
{
  "action_type": "NAVIGATE",
  "target": {"lat": 39.81, "lon": -121.43},
  "priority": 1,
  "constraints": {
    "avoid_zones": ["active_fire_zone_A"],
    "time_limit": "30 minutes"
  },
  "reasoning": "High-value structure, accessible route via Highway 70"
}
```

---

## Data Architecture

### Schema for Future ML Training

```
┌─────────────────────────────────────────────────────────────────┐
│ EVENT_SNAPSHOTS                                                  │
├─────────────────────────────────────────────────────────────────┤
│ event_id          │ STRING    │ Unique event identifier          │
│ timestamp         │ TIMESTAMP │ Snapshot time                    │
│ perimeter_geom    │ GEOMETRY  │ Event perimeter at this time     │
│ weather_state     │ JSON      │ Wind, humidity, temp             │
│ affected_entities │ JSON      │ List of entity IDs in zone       │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│ ENTITY_FEATURES                                                  │
├─────────────────────────────────────────────────────────────────┤
│ entity_id         │ STRING    │ Building/asset identifier        │
│ event_id          │ STRING    │ Which event                      │
│ timestamp         │ TIMESTAMP │ When features calculated         │
│ geometry          │ GEOMETRY  │ Entity footprint                 │
│ features          │ JSON      │ All extracted features           │
│ physics_scores    │ JSON      │ Physics layer outputs            │
│ pattern_scores    │ JSON      │ Pattern layer outputs            │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│ PREDICTIONS                                                      │
├─────────────────────────────────────────────────────────────────┤
│ prediction_id     │ STRING    │ Unique prediction ID             │
│ entity_id         │ STRING    │ What entity                      │
│ event_id          │ STRING    │ Which event                      │
│ timestamp         │ TIMESTAMP │ When predicted                   │
│ prediction        │ JSON      │ Full prediction output           │
│ model_version     │ STRING    │ Which model version              │
│ confidence        │ FLOAT     │ Confidence score                 │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│ OUTCOMES                                                         │
├─────────────────────────────────────────────────────────────────┤
│ outcome_id        │ STRING    │ Unique outcome ID                │
│ entity_id         │ STRING    │ What entity                      │
│ event_id          │ STRING    │ Which event                      │
│ timestamp         │ TIMESTAMP │ When outcome recorded            │
│ outcome           │ JSON      │ Actual damage, claim, etc.       │
│ source            │ STRING    │ Where outcome came from          │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│ CALIBRATION_RUNS                                                 │
├─────────────────────────────────────────────────────────────────┤
│ calibration_id    │ STRING    │ Unique calibration ID            │
│ event_id          │ STRING    │ Which event                      │
│ timestamp         │ TIMESTAMP │ When calibration ran             │
│ metrics           │ JSON      │ Accuracy, precision, recall      │
│ weight_updates    │ JSON      │ How weights changed              │
│ model_version_in  │ STRING    │ Model before calibration         │
│ model_version_out │ STRING    │ Model after calibration          │
└─────────────────────────────────────────────────────────────────┘
```

---

## World Model Integration (Future)

```
┌─────────────────────────────────────────────────────────────────┐
│                    WORLD MODEL LAYER                             │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│   ┌─────────────┐     ┌─────────────┐     ┌─────────────┐       │
│   │ Real Events │     │  Simulated  │     │  Synthetic  │       │
│   │   (sparse)  │     │   Events    │     │   Training  │       │
│   └──────┬──────┘     └──────┬──────┘     └──────┬──────┘       │
│          │                   │                   │               │
│          └───────────────────┼───────────────────┘               │
│                              │                                   │
│                              ▼                                   │
│                    ┌─────────────────┐                           │
│                    │ Training Data   │                           │
│                    │ (10x - 100x     │                           │
│                    │  more scenarios)│                           │
│                    └────────┬────────┘                           │
│                             │                                    │
│                             ▼                                    │
│                    ┌─────────────────┐                           │
│                    │ Reasoning Engine│                           │
│                    │ (better trained)│                           │
│                    └─────────────────┘                           │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘

World Model Functions:
• Generate realistic fire spread scenarios
• Simulate "what if" variations (different wind, terrain)
• Test reasoning engine on edge cases
• Pre-train before real events happen
• Validate physics models against simulation
```

---

## Robotics Interface (Future)

```
┌─────────────────────────────────────────────────────────────────┐
│                  ROBOTICS INTERFACE                              │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│   Reasoning Engine                    Robot Platform             │
│   ────────────────                    ──────────────             │
│                                                                  │
│   ┌─────────────┐    Perception    ┌─────────────┐              │
│   │  Spatial    │◄────────────────│   Sensors   │              │
│   │  State      │    (what robot   │  (camera,   │              │
│   │  Model      │     sees)        │   lidar)    │              │
│   └──────┬──────┘                  └─────────────┘              │
│          │                                                       │
│          ▼                                                       │
│   ┌─────────────┐                                               │
│   │  Reasoning  │                                               │
│   │  Layers     │                                               │
│   └──────┬──────┘                                               │
│          │                                                       │
│          ▼                                                       │
│   ┌─────────────┐    Commands      ┌─────────────┐              │
│   │  Action     │────────────────►│  Actuators  │              │
│   │  Planner    │    (where to     │  (motors,   │              │
│   │             │     go, what     │   arms)     │              │
│   └─────────────┘     to do)       └─────────────┘              │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘

The reasoning engine is robot-agnostic:
• Same brain works with drones, ground robots, boats
• Different sensor adapters for different platforms
• Different action translators for different actuators
• Core reasoning stays the same
```

---

## Implementation Phases

### Phase 1: Insurance Triage (Now)
```
Build:
├── Physics Layer (fire spread, radiant heat)
├── Pattern Layer (basic feature weights)
├── Uncertainty Layer (confidence scores)
├── Calibration Loop (outcome recording)
└── Data Schema (store for future training)

Skip for now:
├── World Model Integration
└── Robotics Interface
```

### Phase 2: Enhanced Reasoning (Year 2)
```
Add:
├── More physics models (flood, hail)
├── ML-based pattern learning
├── Better uncertainty quantification
└── World Model experiments
```

### Phase 3: Robotics-Ready (Year 3+)
```
Add:
├── Robotics Interface spec
├── Real-time sensor integration
├── Action planning layer
└── Drone/robot partnerships
```

---

## Success Metrics

| Metric | Phase 1 Target | Phase 2 Target | Phase 3 Target |
|--------|---------------|---------------|---------------|
| Prediction accuracy | 70% | 85% | 90% |
| Calibration data points | 10K buildings | 100K buildings | 1M+ |
| Events covered | 5 wildfires | 20 events, 3 perils | 100+ events |
| Model latency | <1 min batch | <10 sec | <100 ms real-time |

---

*"The reasoning engine is the persistent IP. Everything else is interface."*
