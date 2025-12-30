from dataclasses import dataclass
from typing import Tuple, Dict, List
import numpy as np
import pandas as pd


@dataclass
class State:
    """Represents the state of bikes at two stations."""
    mailly: int
    moulin: int
    unmet_mailly: int = 0
    unmet_moulin: int = 0


def step(
    state: State,
    p1: float,
    p2: float,
    rng: np.random.Generator,
    metrics: Dict[str, List[int]],
) -> State:
    """Simulate one time step of the bike-sharing system."""
    new_state = State(
        mailly=state.mailly,
        moulin=state.moulin,
        unmet_mailly=state.unmet_mailly,
        unmet_moulin=state.unmet_moulin
    )
    
    # Mailly to Moulin
    if rng.random() < p1:
        if new_state.mailly > 0:
            new_state.mailly -= 1
            new_state.moulin += 1
        else:
            new_state.unmet_mailly += 1
            metrics['unmet_mailly'][-1] += 1
    
    # Moulin to Mailly
    if rng.random() < p2:
        if new_state.moulin > 0:
            new_state.moulin -= 1
            new_state.mailly += 1
        else:
            new_state.unmet_moulin += 1
            metrics['unmet_moulin'][-1] += 1
    
    return new_state


def run_simulation(
    initial_mailly: int,
    initial_moulin: int,
    steps: int,
    p1: float,
    p2: float,
    seed: int,
) -> Dict[str, list]:
    """Run a complete bike-sharing simulation."""
    # Validation
    if not 0 <= p1 <= 1:
        raise ValueError(f"p1 must be between 0 and 1, got {p1}")
    if not 0 <= p2 <= 1:
        raise ValueError(f"p2 must be between 0 and 1, got {p2}")
    if initial_mailly < 0 or initial_moulin < 0:
        raise ValueError("Initial bike counts must be non-negative")
    
    # Initialize
    rng = np.random.default_rng(seed)
    state = State(mailly=initial_mailly, moulin=initial_moulin)
    
    # Initialize metrics with lists for each time step
    metrics = {
        'mailly': [state.mailly],
        'moulin': [state.moulin],
        'unmet_mailly': [0],
        'unmet_moulin': [0],
        'imbalance': [state.mailly - state.moulin]
    }
    
    # Run simulation
    for t in range(1, steps + 1):
        state = step(state, p1, p2, rng, metrics)
        metrics['mailly'].append(state.mailly)
        metrics['moulin'].append(state.moulin)
        metrics['unmet_mailly'].append(state.unmet_mailly)
        metrics['unmet_moulin'].append(state.unmet_moulin)
        metrics['imbalance'].append(state.mailly - state.moulin)
    
    return metrics