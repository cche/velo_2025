import argparse
from pathlib import Path
import time
import pandas as pd
import matplotlib.pyplot as plt

from mpi4py import MPI
from model import State, run_simulation


def parse_args():
    """Parse command line arguments for parallel parameter sweep.

    Returns:
        Parsed arguments containing:
        - params: Path to CSV file with parameter combinations
        - out_dir: Output directory for results
        - plot: Boolean flag to generate plots after run

    Note:
        Use argparse.ArgumentParser to define all required and optional arguments
    """
    parser = argparse.ArgumentParser(
        description="Parallel bike-sharing simulation with MPI"
    )
    parser.add_argument("--params", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--plot", action="store_true")
    return parser.parse_args()


def main():
    """Main function to run parallel parameter sweep using MPI.

    This function should:
    1. Parse command line arguments
    2. Read parameter combinations from CSV file
    3. Set up parallel processing with appropriate number of workers
    4. Submit simulation jobs to worker processes
    5. Collect results as they complete
    6. Aggregate and save results
    7. Optionally generate plots
    """
    comm = MPI.COMM_WORLD
    rank = comm.Get_rank()
    size = comm.Get_size()

    
    if rank == 0:
        print(f"[MPI] Started with {size} process(es)")

   
    if size == 1:
        if rank == 0:
            print("[MPI] Only one process → running sequentially")

            args = parse_args()
            args.out_dir.mkdir(parents=True, exist_ok=True)

            params_df = pd.read_csv(args.params)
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
            print(f"Temps d'exécution (séquentiel): {end - start:.2f} s")

            df = pd.DataFrame(results)
            df.to_csv(args.out_dir / "metrics.csv", index=False)
        return

    
    if rank == 0:
        args = parse_args()
        args.out_dir.mkdir(parents=True, exist_ok=True)

        params_df = pd.read_csv(args.params)
        params_list = params_df.to_dict(orient="records")

        start = time.perf_counter()

        # Send tasks
        for i, params in enumerate(params_list):
            worker = (i % (size - 1)) + 1
            comm.send((i, params), dest=worker)

        # Stop signal
        for worker in range(1, size):
            comm.send(None, dest=worker)

        # Collect results
        results = []
        for _ in range(len(params_list)):
            res = comm.recv(source=MPI.ANY_SOURCE)
            results.append(res)

        end = time.perf_counter()
        print(f"Temps d'exécution (MPI): {end - start:.2f} s")

        metrics_df = pd.DataFrame(results)
        metrics_df.to_csv(args.out_dir / "metrics.csv", index=False)

        if args.plot:
            plt.figure()
            plt.plot(metrics_df["run_id"], metrics_df["final_imbalance"])
            plt.xlabel("Simulation")
            plt.ylabel("Déséquilibre final")
            plt.title("Résultats MPI")
            plt.savefig(args.out_dir / "metrics_plot.png")
            plt.close()

    
    else:
        while True:
            data = comm.recv(source=0)
            if data is None:
                break

            run_id, row = data

            _, metrics = run_simulation(
                initial_mailly=int(row["init_mailly"]),
                initial_moulin=int(row["init_moulin"]),
                steps=int(row["steps"]),
                p1=float(row["p1"]),
                p2=float(row["p2"]),
                seed=int(row["seed"]),
            )

            metrics["run_id"] = run_id
            comm.send(metrics, dest=0)


if __name__ == "__main__":
    main()
