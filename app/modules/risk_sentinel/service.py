import uuid

RISK_TYPES = ["Regulatory","Economic","Operational","Political","Market","Financial","Competitive","Supply Chain","Technology","Cybersecurity","Environmental","Social","Reputational","Other"]
RISK_STATUSES = ["New","Under Review","Monitoring","Mitigation in Progress","Mitigated","Closed"]

def calculate_risk(likelihood: int, impact: int):
    likelihood = int(likelihood)
    impact = int(impact)
    if likelihood not in range(1, 6):
        raise ValueError("Likelihood must be between 1 and 5.")
    if impact not in range(1, 6):
        raise ValueError("Impact must be between 1 and 5.")
    score = likelihood * impact
    if score >= 17:
        severity = "Critical"
    elif score >= 10:
        severity = "High"
    elif score >= 5:
        severity = "Medium"
    else:
        severity = "Low"
    return score, severity

def generate_risk_id():
    return "EL-RSK-" + uuid.uuid4().hex[:8].upper()
