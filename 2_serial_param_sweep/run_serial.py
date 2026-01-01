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
    #pass
    
    parser = argparse.ArgumentParser(
        description="Run serial parameter sweep"
    )

    parser.add_argument(
        "--params",
        type=Path,
        required=True,
        help="CSV file containing simulation parameters",
    )

    parser.add_argument(
        "--out-dir",
        type=Path,
        required=True,
        help="Directory where results will be saved",
    )

    parser.add_argument(
        "--plot",
        action="store_true",
        help="Generate plots",
    )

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
    #pass
    
    args = parse_args()

    # Créer le dossier de sortie s'il n'existe pas
    args.out_dir.mkdir(parents=True, exist_ok=True)

    # Lire le fichier de paramètres
    params_df = pd.read_csv(args.params)

    all_metrics = []

    # Lancer les simulations une par une
    for run_id, row in params_df.iterrows():
        timeseries, metrics = run_simulation(
            initial_mailly=int(row["init_mailly"]),
            initial_moulin=int(row["init_moulin"]),
            steps=int(row["steps"]),
            p1=float(row["p1"]),
            p2=float(row["p2"]),
            seed=int(row["seed"]),
        )

        # Ajouter l'identifiant de la simulation
        metrics["run_id"] = run_id
        all_metrics.append(metrics)

    # Sauvegarder les métriques dans un CSV
    metrics_df = pd.DataFrame(all_metrics)
    metrics_path = args.out_dir / "metrics.csv"
    metrics_df.to_csv(metrics_path, index=False)

    print(f"Fichier metrics sauvegardé : {metrics_path}")

    # Faire le graphique si --plot est utilisé
    if args.plot:
        plt.figure(figsize=(8, 5))
        plt.plot(metrics_df["run_id"], metrics_df["mailly"], label="Mailly")
        plt.plot(metrics_df["run_id"], metrics_df["moulin"], label="Moulin")
        plt.plot(
            metrics_df["run_id"],
            metrics_df["final_imbalance"],
            label="Balance",
        )

        plt.xlabel("Simulation")
        plt.ylabel("Vélos")
        plt.legend()
        plt.tight_layout()

        plot_path = args.out_dir / "metrics_3plot.png"
        plt.savefig(plot_path)
        plt.close()

        print(f"Graphique sauvegardé : {plot_path}")



if __name__ == "__main__":
    main()
