import argparse
from pathlib import Path
import multiprocessing as mp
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
        description="Parallel bike-sharing simulation with multiprocessing"
    )

    parser.add_argument("--params", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--plot", action="store_true")

    return parser.parse_args()


def worker(row, run_id, queue):
    """Fonction exécutée par chaque processus"""
    _, metrics = run_simulation(
        initial_mailly=int(row["init_mailly"]),
        initial_moulin=int(row["init_moulin"]),
        steps=int(row["steps"]),
        p1=float(row["p1"]),
        p2=float(row["p2"]),
        seed=int(row["seed"]),
    )

    metrics["run_id"] = run_id
    queue.put(metrics)


# AJOUT : version séquentielle

def run_sequential(params_df):
    results = []

    start = time.perf_counter()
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
        results.append(metrics)

    end = time.perf_counter()
    return results, end - start


def main():
    """Main function to run parallel parameter sweep using multiprocessing.

    This function should:
    1. Parse command line arguments
    2. Read parameter combinations from CSV file
    3. Set up parallel processing with appropriate number of workers
    4. Submit simulation jobs to worker processes
    5. Collect results as they complete
    6. Aggregate and save results
    7. Optionally generate plots
    """
    # TODO: Implement parallel parameter sweep workflow
    #pass
    args = parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    params_df = pd.read_csv(args.params)

    
    # AJOUT : exécution séquentielle
    
    seq_results, seq_time = run_sequential(params_df)
    print(f"Temps d'exécution (séquentiel): {seq_time:.2f} secondes")

    queue = mp.Queue()
    processes = []

    start = time.perf_counter()

    for run_id, row in params_df.iterrows():
        p = mp.Process(
            target=worker,
            args=(row, run_id, queue)
        )
        processes.append(p)
        p.start()

        if len(processes) >= args.workers:
            for proc in processes:
                proc.join()
            processes = []

    for proc in processes:
        proc.join()

    end = time.perf_counter()
    mp_time = end - start   # ← correction nécessaire
    print(f"Temps d'exécution (multiprocessing): {mp_time:.2f} secondes")

    
    # calcul du speedup
    
    speedup = seq_time / mp_time
    print(f"Speedup obtenu: {speedup:.2f}x")

    results = []
    while not queue.empty():
        results.append(queue.get())

    metrics_df = pd.DataFrame(results)
    metrics_df.to_csv(args.out_dir / "metrics.csv", index=False)

    # Plot optionnel
    if args.plot:
        plt.figure()
        plt.plot(metrics_df["run_id"], metrics_df["final_imbalance"])
        plt.xlabel("Simulation")
        plt.ylabel("Déséquilibre final")
        plt.title("Multiprocessing results")
        plt.savefig(args.out_dir / "metrics_plot.png")
        plt.close()


if __name__ == "__main__":
    main()
