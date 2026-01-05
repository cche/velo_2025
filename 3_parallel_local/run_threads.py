import argparse
from pathlib import Path
import threading
import pandas as pd
import matplotlib.pyplot as plt
import time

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
    parser = argparse.ArgumentParser(description="Run a parallel parameter sweep.")
    parser.add_argument("--params", type=str, required=True, help="Path to CSV file with parameter combinations")
    parser.add_argument("--out_dir", type=str, required=True, help="Output directory for results")
    parser.add_argument("--workers", type=int, default=4, help="Number of worker threads (default: 4)")
    parser.add_argument("--plot", action="store_true", help="Generate plots after run")
    parser.add_argument("--sequential", action="store_true", help="Run sequential version for comparison")

    return parser.parse_args()


def worker_function(params_subset, start_idx, results_list, lock, stats_dict):
    """Worker function that runs simulations for a subset of parameters."""
    worker_results = []
    
    for idx, row in params_subset.iterrows():
        # Run simulation - convert seed to int
        metrics = run_simulation(
            initial_mailly=int(row["init_mailly"]),
            initial_moulin=int(row["init_moulin"]),
            steps=int(row["steps"]),
            p1=float(row["p1"]),
            p2=float(row["p2"]),
            seed=int(row["seed"])  # Convertir en int
        )
        
        # Add run ID (global index)
        metrics["run_id"] = start_idx + idx
        worker_results.append(metrics)
    
    # Acquire lock to safely update shared data
    with lock:
        results_list.extend(worker_results)
        stats_dict['threads_completed'] = stats_dict.get('threads_completed', 0) + 1
        print(f"Thread completed: {stats_dict['threads_completed']}/{stats_dict['total_threads']}")

def run_sequential(params_df):
    """Run simulations sequentially for performance comparison."""
    print("Running sequential version...")
    start_time = time.time()
    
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
    
    elapsed_time = time.time() - start_time
    print(f"Sequential execution time: {elapsed_time:.2f} seconds")
    return results, elapsed_time


def run_parallel(params_df, num_workers):
    """Run simulations in parallel using threading."""
    print(f"Running parallel version with {num_workers} threads...")
    start_time = time.time()
    
    # Split parameters among threads
    chunk_size = len(params_df) // num_workers
    remainder = len(params_df) % num_workers
    
    # Shared data structures
    results_list = []
    lock = threading.Lock()
    stats_dict = {'threads_completed': 0, 'total_threads': num_workers}
    threads = []
    
    # Create and start threads
    start_idx = 0
    for i in range(num_workers):
        # Calculate chunk size for this thread
        current_chunk_size = chunk_size + (1 if i < remainder else 0)
        
        # Get subset of parameters for this thread
        end_idx = start_idx + current_chunk_size
        params_subset = params_df.iloc[start_idx:end_idx]
        
        # Create thread
        thread = threading.Thread(
            target=worker_function,
            args=(params_subset, start_idx, results_list, lock, stats_dict)
        )
        threads.append(thread)
        thread.start()
        
        start_idx = end_idx
    
    # Wait for all threads to complete
    for thread in threads:
        thread.join()
    
    elapsed_time = time.time() - start_time
    print(f"Parallel execution time: {elapsed_time:.2f} seconds")
    return results_list, elapsed_time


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
    8. Compare performance with sequential version

    Expected parameter CSV columns:
    - steps: Number of simulation steps
    - p1: Probability Mailly->Moulin
    - p2: Probability Moulin->Mailly
    - init_mailly: Initial bikes at Mailly
    - init_moulin: Initial bikes at Moulin
    - seed: Random seed

    Output files:
    - metrics.csv: Aggregated metrics for all runs
    - performance_report.txt: Performance comparison report
    - Optional plots: PNG files for timeseries and metrics visualization

    Note:
        - Use the threading module for parallel processing
        - Use Lock to protect shared statistics
        - Compare with sequential version
    """
    args = parse_args()
    
    # Read parameter combinations
    params_df = pd.read_csv(args.params)
    print(f"Loaded {len(params_df)} parameter combinations")
    
    # Create output directory
    output_dir = Path(args.out_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Performance comparison
    sequential_time = None
    parallel_time = None
    results = []
    
    if args.sequential:
        # Run sequential version
        results, sequential_time = run_sequential(params_df)
        
        # Run parallel version for comparison
        parallel_results, parallel_time = run_parallel(params_df, args.workers)
        results = parallel_results  # Use parallel results for output
    else:
        # Run only parallel version
        results, parallel_time = run_parallel(params_df, args.workers)
    
    # Save results
    if results:
        results_df = pd.DataFrame(results)
        results_df.to_csv(output_dir / "metrics.csv", index=False)
        print(f"Results saved to {output_dir / 'metrics.csv'}")
    
    # Save performance report
    with open(output_dir / "performance_report.txt", "w") as f:
        f.write("PERFORMANCE REPORT\n")
        f.write("=" * 50 + "\n\n")
        f.write(f"Total parameter combinations: {len(params_df)}\n")
        f.write(f"Number of threads used: {args.workers}\n\n")
        
        if sequential_time and parallel_time:
            f.write("Performance Comparison:\n")
            f.write("-" * 30 + "\n")
            f.write(f"Sequential execution time: {sequential_time:.2f} seconds\n")
            f.write(f"Parallel execution time: {parallel_time:.2f} seconds\n")
            f.write(f"Speedup factor: {sequential_time/parallel_time:.2f}x\n")
            f.write(f"Efficiency: {(sequential_time/parallel_time)/args.workers*100:.1f}%\n\n")
        
        if parallel_time:
            f.write(f"Parallel execution details:\n")
            f.write("-" * 30 + "\n")
            f.write(f"Time per simulation: {parallel_time/len(params_df):.4f} seconds\n")
            f.write(f"Simulations per second: {len(params_df)/parallel_time:.2f}\n")
    
    # Display performance summary
    print("\n" + "=" * 50)
    print("PERFORMANCE SUMMARY")
    print("=" * 50)
    if sequential_time and parallel_time:
        print(f"Sequential time: {sequential_time:.2f}s")
        print(f"Parallel time: {parallel_time:.2f}s")
        print(f"Speedup: {sequential_time/parallel_time:.2f}x")
        print(f"Efficiency: {(sequential_time/parallel_time)/args.workers*100:.1f}%")
    elif parallel_time:
        print(f"Parallel time: {parallel_time:.2f}s")
        print(f"Time per simulation: {parallel_time/len(params_df):.4f}s")
    print("=" * 50)
    
    # Generate plots if requested
    if args.plot and results:
        # Create timeseries plot (first 5 runs for clarity)
        plt.figure(figsize=(12, 6))
        
        for i in range(min(5, len(results))):
            result = results[i]
            if "mailly" in result:
                plt.plot(result["mailly"], alpha=0.7, label=f"Run {result['run_id']} Mailly", linestyle='-')
            if "moulin" in result:
                plt.plot(result["moulin"], alpha=0.7, label=f"Run {result['run_id']} Moulin", linestyle='--')
        
        plt.xlabel("Time Step")
        plt.ylabel("Number of Bikes")
        plt.title("Bike Station Timeseries (First 5 Runs)")
        plt.legend(bbox_to_anchor=(1.05, 1), loc='upper left')
        plt.grid(True, alpha=0.3)
        plt.tight_layout()
        plt.savefig(output_dir / "timeseries_plot.png", dpi=150, bbox_inches='tight')
        
        # Create summary scatter plot
        if len(results) > 1:
            fig, axes = plt.subplots(1, 2, figsize=(12, 5))
            
            # Extract p1, p2 values and average bike counts
            p1_values = []
            p2_values = []
            avg_mailly = []
            avg_moulin = []
            
            for result in results:
                run_id = result['run_id']
                if run_id < len(params_df):
                    p1_values.append(params_df.loc[run_id, 'p1'])
                    p2_values.append(params_df.loc[run_id, 'p2'])
                    
                    if "mailly" in result:
                        avg_mailly.append(sum(result["mailly"]) / len(result["mailly"]))
                    if "moulin" in result:
                        avg_moulin.append(sum(result["moulin"]) / len(result["moulin"]))
            
            # Plot average bikes vs p1
            if p1_values and avg_mailly and avg_moulin:
                axes[0].scatter(p1_values, avg_mailly, alpha=0.7, label='Mailly')
                axes[0].scatter(p1_values, avg_moulin, alpha=0.7, label='Moulin')
                axes[0].set_xlabel('p1 (Mailly→Moulin probability)')
                axes[0].set_ylabel('Average Bikes')
                axes[0].set_title('Average Bikes vs p1')
                axes[0].legend()
                axes[0].grid(True, alpha=0.3)
            
            # Plot average bikes vs p2
            if p2_values and avg_mailly and avg_moulin:
                axes[1].scatter(p2_values, avg_mailly, alpha=0.7, label='Mailly')
                axes[1].scatter(p2_values, avg_moulin, alpha=0.7, label='Moulin')
                axes[1].set_xlabel('p2 (Moulin→Mailly probability)')
                axes[1].set_ylabel('Average Bikes')
                axes[1].set_title('Average Bikes vs p2')
                axes[1].legend()
                axes[1].grid(True, alpha=0.3)
            
            plt.tight_layout()
            plt.savefig(output_dir / "summary_plot.png", dpi=150)
        
        plt.close('all')
        print(f"Plots saved to {output_dir}")


if __name__ == "__main__":
    main()