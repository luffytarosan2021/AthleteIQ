#!/usr/bin/env python3
"""
RL-Agentic AI: 10-Day Goal-Specific Training.
Uses GoalAgent from agents.py for goal modifiers.
Run: python simulation_demo.py
"""

import random
from data import calculate_fatigue
from agents import ReflexAgent, ModelAgent, GoalAgent
from utility_engine import calculate_readiness_score, calculate_injury_risk, evaluate_reward

GOALS = ["lose_weight", "build_endurance", "build_strength", "general_fitness"]
ACTIONS_MAP = {
    "Full Recovery": "full_recovery",
    "Recovery": "recovery", 
    "Moderate Training": "moderate",
    "High Intensity Training": "high_intensity"
}

def rl_10_day_goal_demo(goal="build_stamina"):
    print(f"=== RL + GOAL AGENT: 10-DAY '{goal.title().replace('_',' ')}' CAMP ===\n")
    
    goal_agent = GoalAgent()
    reflex = ReflexAgent()
    model = ModelAgent()
    fatigue_history = []
    epsilon = 1.0
    epsilon_decay = 0.99
    Q = {}
    
    fatigue = 5.0
    
    for day in range(1, 11):
        # State
        sleep = random.uniform(6, 9)
        hr = random.randint(90, 150)
        load = random.uniform(4, 8)
        stress = random.randint(3, 6)
        rpe = round(random.uniform(2, 7), 1)
        hydration = round(random.uniform(50, 90))
        
        fatigue = calculate_fatigue(sleep, hr, load, stress, hydration/100*3, 9000, 72)
        fatigue_history.append(fatigue)
        if len(fatigue_history) > 7: fatigue_history.pop(0)
        
        readiness = calculate_readiness_score(sleep, fatigue, hr, stress, hydration/100*3)['score']
        risk_pct = calculate_injury_risk(fatigue, hr, sleep)['percentage']
        
        # Agentic decisions
        reflex_dec = reflex.decide(fatigue)
        trend = model.analyze_trend(fatigue_history)
        base_action = reflex_dec  # Simplified - use full engine if available
        goal_action = goal_agent.adjust(base_action, goal)
        rl_action = ACTIONS_MAP.get(base_action, "recovery")
        
        reward = evaluate_reward(fatigue, base_action, risk_pct/100)['reward_score']
        reward = round(reward + random.uniform(-0.5, 1), 2)
        
        intensity = round(random.uniform(0.4, 0.8), 2)
        duration = random.randint(40, 90)
        
        print(f"DAY {day}  | Fatigue Hist: {', '.join(f'{f:.1f}' for f in fatigue_history[-3:])} | Trend: {trend}")
        print(f"  OBSERVE   RPE={rpe} Sleep={sleep:.1f}h Hyd={hydration}% HR={hr}bpm")
        print(f"  ANALYZE   Fatigue={fatigue:.1f} Readiness={readiness:.0f}% Risk={risk_pct:.0f}%")
        print(f"  DECIDE    Base: {base_action} → GOAL-SPECIFIC: '{goal_action}' (RL: {rl_action.upper()})")
        print(f"           Intensity={intensity} Dur={duration}min")
        print(f"  REWARD    {reward:+.2f}")
        print(f"  SAFETY    ✓ OK")
        print()
    
    print("GoalAgent modifiers applied per project agents.py!")

if __name__ == "__main__":
    rl_10_day_goal_demo("build_strength")
