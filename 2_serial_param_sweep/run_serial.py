import argparse
from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt

from model import State, run_simulation


def parse_args():
    """Parse command line arguments for serial parameter sweep.

    Returns:
        Parsed arguments containing:
        - params: Path to CSV file with parameter combinations
        - out_dir: Output directory for results
        - plot: Boolean flag to generate plots after run
        - smooth_window: Window size for smoothing timeseries (default: 1, no smoothing)

    Note:
        Use argparse.ArgumentParser to define all required and optional arguments
    """
    # TODO: Implement argument parsing
    parser = argparse.ArgumentParser(description="Run a serial parameter sweep.")
    parser.add_argument("--params", type=str, required=True, help="Path to CSV file with parameter combinations")
    parser.add_argument("--out_dir", type=str, required=True, help="Output directory for results")
    parser.add_argument("--plot", action="store_true", help="Generate plots after run")
    parser.add_argument("--smooth_window", type=int, default=1, help="Window size for smoothing timeseries")

    return parser.parse_args()


def main():
    """Main function to run serial parameter sweep.

    This function should:
    1. Parse command line arguments
    2. Read parameter combinations from CSV file
    3. Run simulations serially for each parameter combination
    4. Collect and aggregate results
    5. Save aggregated results to CSV files
    6. Optionally generate plots

    Expected parameter CSV columns:
    - init_mailly: Initial bikes at Mailly
    - init_moulin: Initial bikes at Moulin
    - steps: Number of simulation steps
    - p1: Probability Mailly->Moulin
    - p2: Probability Moulin->Mailly
    - seed: Random seed

    Output files:
    - metrics.csv: Aggregated metrics for all runs
    - Optional plots: PNG files for timeseries and metrics visualization

    Note:
        - Process each row in the parameters file as a separate simulation run
        - Add run_id to track individual simulations
        - **OPTIONAL**: plot timeseries for both stations
        - **OPTIONAL**: Handle smoothing for timeseries plots if requested
    """
    # TODO: Implement serial parameter sweep workflow
    args = parse_args()
    params_df = pd.read_csv(args.params)
    results = []
    for idx, row in params_df.iterrows():
        metrics = run_simulation(
            initial_mailly=row["init_mailly"],
            initial_moulin=row["init_moulin"],
            steps=row["steps"],
            p1=row["p1"],
            p2=row["p2"],
            seed=row["seed"]
        )
        metrics["run_id"] = idx
        results.append(metrics)
    output_dir = Path(args.out_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(results).to_csv(output_dir / "metrics.csv", index=False)
    if args.plot:
        plt.figure(figsize=(10, 5))
        for idx, row in params_df.iterrows():
            plt.plot(results[idx]["mailly"], label=f"Run {idx} Mailly")
            plt.plot(results[idx]["moulin"], label=f"Run {idx} Moulin")
        plt.xlabel("Time")
        plt.ylabel("Bikes")
        plt.legend()
        plt.savefig(output_dir / "plot.png")


if __name__ == "__main__":
    main()
