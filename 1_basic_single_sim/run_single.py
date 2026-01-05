import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
from model import State, run_simulation


def parse_args():
    """Parse command line arguments for single simulation run.
    
    Returns:
        Parsed arguments containing:
        - steps: Number of simulation steps
        - p1: Probability of movement from Mailly to Moulin
        - p2: Probability of movement from Moulin to Mailly
        - init_mailly: Initial bikes at Mailly station
        - init_moulin: Initial bikes at Moulin station
        - seed: Random seed (default: 0)
        - out_csv: Output CSV file path
        - plot: Boolean flag to generate plots
    
    Note:
        Use argparse.ArgumentParser to define all required and optional arguments
    """
    # TODO: Implement argument parsing
    parser = argparse.ArgumentParser(description="Run a single bike-sharing simulation.")
    parser.add_argument("--steps", type=int, required=True, help="Number of simulation steps")
    parser.add_argument("--p1", type=float, required=True, help="Probability of movement from Mailly to Moulin")
    parser.add_argument("--p2", type=float, required=True, help="Probability of movement from Moulin to Mailly")
    parser.add_argument("--init_mailly", type=int, required=True, help="Initial bikes at Mailly station")
    parser.add_argument("--init_moulin", type=int, required=True, help="Initial bikes at Moulin station")
    parser.add_argument("--seed", type=int, default=0, help="Random seed")
    parser.add_argument("--out_csv", type=str, default="output.csv", help="Output CSV file path")
    parser.add_argument("--plot", action="store_true", help="Generate plots")

    return parser.parse_args()


def main():
    """Main function to run a single bike-sharing simulation.
    
    This function should:
    1. Parse command line arguments
    2. Run the simulation with specified parameters
    3. Save results to CSV files (timeseries and metrics)
    4. Optionally generate and save plots
    
    Output files:
    - Timeseries data: CSV with time, mailly, moulin columns
    - Metrics data: CSV with key-value pairs of simulation metrics
    - Optional plot: PNG showing bike counts over time for both stations
    
    Note:
        Create output directories if they don't exist
        Save metrics as tab-separated key-value pairs
    """
    # TODO: Implement main simulation workflow
    args = parse_args()
    state = State(
        mailly=args.init_mailly,
        moulin=args.init_moulin,
        p1=args.p1,
        p2=args.p2,
        seed=args.seed
    )
    timeseries, metrics = run_simulation(state, steps=args.steps)
    output_dir = Path(args.out_csv).parent
    output_dir.mkdir(parents=True, exist_ok=True)
    timeseries.to_csv(output_dir / "timeseries.csv", index=False)
    with open(output_dir / "metrics.tsv", "w") as f:
        for key, value in metrics.items():
            f.write(f"{key}\t{value}\n")
    if args.plot:
        plt.figure(figsize=(10, 5))
        plt.plot(timeseries["time"], timeseries["mailly"], label="Mailly")
        plt.plot(timeseries["time"], timeseries["moulin"], label="Moulin")
        plt.xlabel("Time")
        plt.ylabel("Bikes")
        plt.legend()
        plt.savefig(output_dir / "plot.png")


if __name__ == "__main__":
    main()
