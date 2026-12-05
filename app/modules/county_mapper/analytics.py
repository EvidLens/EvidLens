"""Deterministic analytical functions; no synthetic data generation."""
from collections import defaultdict
from statistics import mean

def rank_values(rows, descending=True):
    valid = [r for r in rows if r.get("value") is not None]
    return sorted(valid, key=lambda r: r["value"], reverse=descending)

def compare_counties(rows):
    grouped = defaultdict(list)
    for row in rows:
        if row.get("value") is not None:
            grouped[row["county"]].append(float(row["value"]))
    return [{"county": k, "value": mean(v), "observations": len(v)} for k,v in grouped.items()]

def opportunity_score(population, demand, competition):
    """Transparent heuristic score, only when all inputs are supplied."""
    if population is None or demand is None or competition is None:
        return None
    if min(population, demand, competition) < 0:
        raise ValueError("Inputs cannot be negative.")
    demand_component = min(float(demand), 100.0) * 0.6
    population_component = min(float(population) / 10000.0, 100.0) * 0.25
    competition_component = (100.0 - min(float(competition), 100.0)) * 0.15
    return round(demand_component + population_component + competition_component, 2)

def risk_score(likelihood, impact):
    if not (1 <= likelihood <= 5 and 1 <= impact <= 5):
        raise ValueError("Likelihood and impact must be between 1 and 5.")
    return likelihood * impact
