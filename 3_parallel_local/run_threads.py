import argparse
from pathlib import Path
import threading
import time
import pandas as pd
import matplotlib.pyplot as plt

from model import State, run_simulation


def parse_args():
    """Parse command line arguments for parallel parameter sweep.

    Returns:
        Parsed arguments containing:
        - params: Path to CSV file with parameter combinations
        - out_dir: Output directory for results
        - workers: Number of worker processes ('auto' for automatic detection)
        - plot: Boolean flag to generate plots after run

    Note:
        Use argparse.ArgumentParser to define all required and optional arguments
    """
    # TODO: Implement argument parsing
    #pass
    
    parser = argparse.ArgumentParser(
        description="Parallel bike-sharing simulation with threads"
    )

    parser.add_argument("--params", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--plot", action="store_true")

    return parser.parse_args()



def main():
    """Main function to run parallel parameter sweep using threading.

    This function should:
    1. Parse command line arguments
    2. Read parameter combinations from CSV file
    3. Set up parallel processing with appropriate number of workers
    4. Submit simulation jobs to worker processes
    5. Collect results as they complete
    6. Aggregate and save results
    7. Optionally generate plots

    Expected parameter CSV columns:
    - steps: Number of simulation steps
    - p1: Probability Mailly->Moulin
    - p2: Probability Moulin->Mailly
    - init_mailly: Initial bikes at Mailly
    - init_moulin: Initial bikes at Moulin
    - seed: Random seed

    Output files:
    - metrics.csv: Aggregated metrics for all runs
    - Optional plots: PNG files for timeseries and metrics visualization

    Note:
        - Use the threading module for parallel processing
    """
    #pass
    args = parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)

    params_df = pd.read_csv(args.params)
    # VERSION SÉQUENTIELLE
    
    seq_results = []

    start_seq = time.perf_counter()

    for run_id, row in params_df.iterrows():
        _, metrics = run_simulation(
            initial_mailly=int(row["init_mailly"]),
            initial_moulin=int(row["init_moulin"]),
            steps=int(row["steps"]),
            p1=float(row["p1"]),
            p2=float(row["p2"]),
            seed=int(row["seed"]),
        )
        metrics["run_id"] = run_id
        seq_results.append(metrics)

    end_seq = time.perf_counter()
    seq_time = end_seq - start_seq

    print(f"Temps d'exécution (séquentiel): {seq_time:.2f} secondes")
    # VERSION THREADING
    results = []
    lock = threading.Lock()
    threads = []

    def worker(row, run_id):
        _, metrics = run_simulation(
            initial_mailly=int(row["init_mailly"]),
            initial_moulin=int(row["init_moulin"]),
            steps=int(row["steps"]),
            p1=float(row["p1"]),
            p2=float(row["p2"]),
            seed=int(row["seed"]),
        )

        metrics["run_id"] = run_id

        with lock:
            results.append(metrics)

    start = time.perf_counter()

    for run_id, row in params_df.iterrows():
        t = threading.Thread(target=worker, args=(row, run_id))
        threads.append(t)
        t.start()

        if len(threads) >= args.workers:
            for th in threads:
                th.join()
            threads = []

    for th in threads:
        th.join()

    end = time.perf_counter()
    print(f"Temps d'exécution (threading): {end - start:.2f} secondes")

    metrics_df = pd.DataFrame(results)
    metrics_df.to_csv(args.out_dir / "metrics.csv", index=False)



if __name__ == "__main__":
    main()

"""La simulation vélo a été parallélisée à l’aide de quatre threads en 
utilisant le module threading de Python.
Chaque thread exécute une simulation 
indépendante avec des paramètres différents
Un verrou (Lock) a été utilisé afin de protéger l’accès aux statistiques globales partagées.
Les performances ont été comparées à la version séquentielle et montrent un gain de temps lorsque plusieurs simulations sont exécutées en parallèle."""
