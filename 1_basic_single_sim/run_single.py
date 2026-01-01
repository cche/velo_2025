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
    #pass
    parser = argparse.ArgumentParser(
        description="Single bike-sharing simulation"
    )

    parser.add_argument("--steps", type=int, required=True)
    parser.add_argument("--p1", type=float, required=True)
    parser.add_argument("--p2", type=float, required=True)
    parser.add_argument("--init-mailly", dest="init_mailly", type=int, required=True)
    parser.add_argument("--init-moulin", dest="init_moulin", type=int, required=True)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--out-csv", type=Path, required=True)
    parser.add_argument("--plot", action="store_true")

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
    #pass
    args = parse_args()

    args.out_csv.parent.mkdir(parents=True, exist_ok=True)

    df, metrics = run_simulation(
        initial_mailly=args.init_mailly,
        initial_moulin=args.init_moulin,
        steps=args.steps,
        p1=args.p1,
        p2=args.p2,
        seed=args.seed,
    )

    df.to_csv(args.out_csv, index=False)

    metrics_path = args.out_csv.with_suffix(".metrics.tsv")
    with open(metrics_path, "w") as f:
        for key, value in metrics.items():
            f.write(f"{key}\t{value}\n")

    if args.plot:
        plt.figure()
        plt.plot(df["time"], df["mailly"], label="Mailly")
        plt.plot(df["time"], df["moulin"], label="Moulin")
        plt.xlabel("Time")
        plt.ylabel("Number of bikes")
        plt.legend()
        plt.savefig(args.out_csv.with_suffix(".png"))



if __name__ == "__main__":
    main()
