import random

def predict_recovery_probability(amount, days_overdue, customer_score):
    """
    AI Logic: Predicts how likely the customer is to pay (0-100%).
    """
    probability = 50  # Base score
    
    # Factor 1: Ageing (Days Overdue)
    if days_overdue > 90:
        probability -= 30
    elif days_overdue > 30:
        probability -= 15
        
    # Factor 2: Amount
    if amount > 10000:
        probability -= 10
        
    # Factor 3: Customer History
    probability += (customer_score * 0.4)
    
    # Clamp between 10% and 95%
    return max(10, min(95, int(probability)))

def determine_priority(probability, amount):
    if probability > 70 or amount > 50000:
        return "CRITICAL"
    elif probability > 40:
        return "MEDIUM"
    else:
        return "LOW"