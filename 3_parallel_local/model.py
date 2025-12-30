from dataclasses import dataclass
from typing import Dict, List
import numpy as np


@dataclass
class State:
    """Represents the state of bikes at two stations.

    Attributes:
        mailly: Number of bikes at Mailly station
        moulin: Number of bikes at Moulin station
        unmet_mailly: Number of unmet requests at Mailly
        unmet_moulin: Number of unmet requests at Moulin
    """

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
    """Simulate one time step of the bike-sharing system.

    Args:
        state: Current state of the system (bike counts at each station)
        p1: Probability of a user wanting to go from Mailly to Moulin
        p2: Probability of a user wanting to go from Moulin to Mailly
        rng: Random number generator for stochastic events
        metrics: Dictionary to track simulation metrics (unmet demand, etc.)

    Returns:
        Updated state after one simulation step
    """
    # Create a copy of the current state
    new_state = State(
        mailly=state.mailly,
        moulin=state.moulin,
        unmet_mailly=state.unmet_mailly,
        unmet_moulin=state.unmet_moulin
    )
    
    # Check if someone wants to go from Mailly to Moulin
    if rng.random() < p1:
        if new_state.mailly > 0:
            # A bike is available, move it
            new_state.mailly -= 1
            new_state.moulin += 1
        else:
            # No bike available at Mailly, increment unmet demand
            new_state.unmet_mailly += 1
    
    # Check if someone wants to go from Moulin to Mailly
    if rng.random() < p2:
        if new_state.moulin > 0:
            # A bike is available, move it
            new_state.moulin -= 1
            new_state.mailly += 1
        else:
            # No bike available at Moulin, increment unmet demand
            new_state.unmet_moulin += 1
    
    # Update metrics lists
    metrics['unmet_mailly'].append(new_state.unmet_mailly)
    metrics['unmet_moulin'].append(new_state.unmet_moulin)
    
    return new_state


def run_simulation(
    initial_mailly: int,
    initial_moulin: int,
    steps: int,
    p1: float,
    p2: float,
    seed: int,
) -> Dict[str, list]:
    """Run a complete bike-sharing simulation with extended metrics.

    Args:
        initial_mailly: Initial number of bikes at Mailly station
        initial_moulin: Initial number of bikes at Moulin station
        steps: Number of simulation steps to run
        p1: Probability of movement from Mailly to Moulin
        p2: Probability of movement from Moulin to Mailly
        seed: Random seed for reproducibility

    Returns:
        Dictionary with simulation metrics
    """
    # Validate input parameters
    if not 0 <= p1 <= 1:
        raise ValueError(f"p1 must be between 0 and 1, got {p1}")
    if not 0 <= p2 <= 1:
        raise ValueError(f"p2 must be between 0 and 1, got {p2}")
    if initial_mailly < 0 or initial_moulin < 0:
        raise ValueError("Initial bike counts must be non-negative")
    
    # Initialize random number generator
    rng = np.random.default_rng(seed)
    
    # Initialize state
    state = State(
        mailly=initial_mailly,
        moulin=initial_moulin,
        unmet_mailly=0,
        unmet_moulin=0
    )
    
    # Initialize metrics dictionary with lists for each metric
    metrics = {
        'mailly': [state.mailly],
        'moulin': [state.moulin],
        'unmet_mailly': [state.unmet_mailly],
        'unmet_moulin': [state.unmet_moulin],
    }
    
    # Run simulation for specified number of steps
    for step_num in range(1, steps + 1):
        # Execute one simulation step
        state = step(state, p1, p2, rng, metrics)
        
        # Record current bike counts (after the step)
        metrics['mailly'].append(state.mailly)
        metrics['moulin'].append(state.moulin)
    
    # Calculate imbalance at each time step
    metrics['imbalance'] = [
        mailly - moulin 
        for mailly, moulin in zip(metrics['mailly'], metrics['moulin'])
    ]
    
    # Add final imbalance (which is the last value in the imbalance list)
    metrics['final_imbalance'] = metrics['imbalance'][-1]
    
    return metrics