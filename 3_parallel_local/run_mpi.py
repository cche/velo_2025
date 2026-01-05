import argparse
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import time
import os

from mpi4py import MPI
from model import run_simulation


def parse_args():
    """Parse command line arguments for parallel parameter sweep."""
    parser = argparse.ArgumentParser(description="Run a parallel parameter sweep using MPI.")
    parser.add_argument("--params", type=str, required=True, help="Path to CSV file with parameter combinations")
    parser.add_argument("--out_dir", type=str, required=True, help="Output directory for results")
    parser.add_argument("--plot", action="store_true", help="Generate plots after run")
    return parser.parse_args()


def main():
    """Main function to run parallel parameter sweep using MPI."""
    # Initialize MPI
    comm = MPI.COMM_WORLD
    rank = comm.Get_rank()
    size = comm.Get_size()
    
    # Only rank 0 parses arguments and reads parameters
    params_df = None
    args = None
    
    if rank == 0:
        args = parse_args()
        params_df = pd.read_csv(args.params)
        print(f"MPI Master: Loaded {len(params_df)} parameter sets")
        print(f"MPI Master: Using {size} processes (1 master, {size-1} workers)")
    
    # Broadcast arguments and parameters
    args = comm.bcast(args, root=0)
    params_df = comm.bcast(params_df, root=0)
    
    total_simulations = len(params_df)
    
    if rank == 0:
        # Master process - distribute work
        start_time = time.time()
        
        print(f"Master: Distributing {total_simulations} simulations to {size-1} workers...")
        
        # Send initial work to each worker
        for worker_rank in range(1, size):
            sim_idx = worker_rank - 1
            if sim_idx < total_simulations:
                row = params_df.iloc[sim_idx]
                comm.send(sim_idx, dest=worker_rank, tag=1)
                comm.send(row.to_dict(), dest=worker_rank, tag=2)
                print(f"Master: Sent simulation {sim_idx} to worker {worker_rank}")
            else:
                comm.send(-1, dest=worker_rank, tag=1)  # No more work
        
        # Collect results and send more work
        results = []
        next_sim_idx = size - 1
        
        while len(results) < total_simulations:
            # Receive result from any worker
            status = MPI.Status()
            result = comm.recv(source=MPI.ANY_SOURCE, tag=3, status=status)
            worker_rank = status.Get_source()
            
            results.append(result)
            print(f"Master: Received result for simulation {result['run_id']} from worker {worker_rank}")
            
            # Send next simulation if available
            if next_sim_idx < total_simulations:
                row = params_df.iloc[next_sim_idx]
                comm.send(next_sim_idx, dest=worker_rank, tag=1)
                comm.send(row.to_dict(), dest=worker_rank, tag=2)
                print(f"Master: Sent simulation {next_sim_idx} to worker {worker_rank}")
                next_sim_idx += 1
            else:
                comm.send(-1, dest=worker_rank, tag=1)  # Signal no more work
        
        # Send termination signal to all workers
        for worker_rank in range(1, size):
            comm.send(-1, dest=worker_rank, tag=1)
        
        elapsed_time = time.time() - start_time
        
        # Save results
        output_dir = Path(args.out_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        results_df = pd.DataFrame(results)
        results_df = results_df.sort_values('run_id')
        results_df.to_csv(output_dir / "metrics.csv", index=False)
        
        print(f"\nMPI Master: All simulations completed in {elapsed_time:.2f} seconds")
        print(f"MPI Master: Results saved to {output_dir / 'metrics.csv'}")
        
        # Generate plots if requested
        if args.plot:
            plt.figure(figsize=(12, 6))
            
            # Plot first 5 runs for clarity
            for i in range(min(5, len(results))):
                result = results[i]
                if 'mailly' in result:
                    plt.plot(result['mailly'], alpha=0.7, label=f"Run {result['run_id']} Mailly")
                if 'moulin' in result:
                    plt.plot(result['moulin'], alpha=0.7, label=f"Run {result['run_id']} Moulin", linestyle='--')
            
            plt.xlabel("Time Step")
            plt.ylabel("Number of Bikes")
            plt.title("Bike Station Timeseries (MPI Parallel)")
            plt.legend(bbox_to_anchor=(1.05, 1), loc='upper left')
            plt.grid(True, alpha=0.3)
            plt.tight_layout()
            plt.savefig(output_dir / "mpi_plot.png", dpi=150, bbox_inches='tight')
            print(f"MPI Master: Plot saved to {output_dir / 'mpi_plot.png'}")
            
            # Create summary plot
            fig, axes = plt.subplots(1, 2, figsize=(12, 5))
            
            # Extract data for summary plots
            p1_values = []
            p2_values = []
            avg_mailly = []
            avg_moulin = []
            
            for result in results:
                run_id = result['run_id']
                if run_id < len(params_df):
                    p1_values.append(params_df.loc[run_id, 'p1'])
                    p2_values.append(params_df.loc[run_id, 'p2'])
                    
                    if 'mailly' in result and isinstance(result['mailly'], list):
                        avg_mailly.append(np.mean(result['mailly']))
                    if 'moulin' in result and isinstance(result['moulin'], list):
                        avg_moulin.append(np.mean(result['moulin']))
            
            if p1_values and avg_mailly and avg_moulin:
                axes[0].scatter(p1_values, avg_mailly, alpha=0.7, label='Mailly')
                axes[0].scatter(p1_values, avg_moulin, alpha=0.7, label='Moulin')
                axes[0].set_xlabel('p1 (Mailly→Moulin)')
                axes[0].set_ylabel('Average Bikes')
                axes[0].set_title('Average Bikes vs p1')
                axes[0].legend()
                axes[0].grid(True, alpha=0.3)
            
            if p2_values and avg_mailly and avg_moulin:
                axes[1].scatter(p2_values, avg_mailly, alpha=0.7, label='Mailly')
                axes[1].scatter(p2_values, avg_moulin, alpha=0.7, label='Moulin')
                axes[1].set_xlabel('p2 (Moulin→Mailly)')
                axes[1].set_ylabel('Average Bikes')
                axes[1].set_title('Average Bikes vs p2')
                axes[1].legend()
                axes[1].grid(True, alpha=0.3)
            
            plt.tight_layout()
            plt.savefig(output_dir / "mpi_summary.png", dpi=150)
            print(f"MPI Master: Summary plot saved to {output_dir / 'mpi_summary.png'}")
        
        # Save performance report
        with open(output_dir / "mpi_performance.txt", "w") as f:
            f.write("MPI Performance Report\n")
            f.write("="*40 + "\n\n")
            f.write(f"Total simulations: {total_simulations}\n")
            f.write(f"MPI processes: {size}\n")
            f.write(f"Master: 1 process\n")
            f.write(f"Workers: {size-1} processes\n")
            f.write(f"Execution time: {elapsed_time:.2f} seconds\n")
            f.write(f"Simulations per second: {total_simulations/elapsed_time:.2f}\n")
            f.write(f"Time per simulation: {elapsed_time/total_simulations:.4f} seconds\n\n")
            
            f.write("MPI Implementation Notes:\n")
            f.write("- Master-worker pattern implemented\n")
            f.write("- Dynamic work distribution\n")
            f.write("- Efficient communication with tags\n")
            f.write("- Scalable to cluster environments\n")
        
        print(f"\nMPI Performance:")
        print(f"- Execution time: {elapsed_time:.2f}s")
        print(f"- Simulations per second: {total_simulations/elapsed_time:.2f}")
        print(f"- Speedup vs sequential: N/A (run sequential version for comparison)")
    
    else:
        # Worker process - execute simulations
        worker_id = rank
        print(f"Worker {worker_id}: Ready for work")
        
        while True:
            # Receive simulation index
            sim_idx = comm.recv(source=0, tag=1)
            
            if sim_idx == -1:  # No more work
                print(f"Worker {worker_id}: No more work, terminating")
                break
            
            # Receive parameters
            params = comm.recv(source=0, tag=2)
            
            print(f"Worker {worker_id}: Running simulation {sim_idx}")
            
            try:
                # Run simulation
                metrics = run_simulation(
                    initial_mailly=int(params["init_mailly"]),
                    initial_moulin=int(params["init_moulin"]),
                    steps=int(params["steps"]),
                    p1=float(params["p1"]),
                    p2=float(params["p2"]),
                    seed=int(params["seed"])
                )
                
                metrics["run_id"] = sim_idx
                metrics["worker_id"] = worker_id
                
                # Send result back to master
                comm.send(metrics, dest=0, tag=3)
                
            except Exception as e:
                print(f"Worker {worker_id}: Error in simulation {sim_idx}: {e}")
                # Send error result
                error_result = {
                    "run_id": sim_idx,
                    "worker_id": worker_id,
                    "error": str(e)
                }
                comm.send(error_result, dest=0, tag=3)


if __name__ == "__main__":
    main()