import argparse
from pathlib import Path
import multiprocessing as mp
from multiprocessing import Pool, Queue, Manager
import pandas as pd
import matplotlib.pyplot as plt
import time
import os
import numpy as np
from typing import List, Dict, Any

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
    parser = argparse.ArgumentParser(description="Run a parallel parameter sweep using multiprocessing.")
    parser.add_argument("--params", type=str, required=True, help="Path to CSV file with parameter combinations")
    parser.add_argument("--out_dir", type=str, required=True, help="Output directory for results")
    parser.add_argument("--workers", type=str, default="auto", help="Number of worker processes ('auto' for automatic detection or integer)")
    parser.add_argument("--plot", action="store_true", help="Generate plots after run")
    parser.add_argument("--sequential", action="store_true", help="Run sequential version for comparison")
    
    return parser.parse_args()


def run_simulation_task(args_tuple: tuple) -> Dict[str, Any]:
    """Run a single simulation task.
    
    Args:
        args_tuple: Tuple containing (params_dict, run_id)
    
    Returns:
        Dictionary with simulation results
    """
    params_dict, run_id = args_tuple
    
    try:
        # Convert parameters to appropriate types
        steps = int(params_dict["steps"])
        p1 = float(params_dict["p1"])
        p2 = float(params_dict["p2"])
        init_mailly = int(params_dict["init_mailly"])
        init_moulin = int(params_dict["init_moulin"])
        seed = int(params_dict["seed"])
        
        # Run simulation
        metrics = run_simulation(
            initial_mailly=init_mailly,
            initial_moulin=init_moulin,
            steps=steps,
            p1=p1,
            p2=p2,
            seed=seed
        )
        
        if metrics:
            metrics["run_id"] = run_id
            metrics["seed_used"] = seed
            metrics["worker_pid"] = os.getpid()  # Track which worker processed this
            return metrics
        else:
            return {"run_id": run_id, "error": "No metrics returned", "worker_pid": os.getpid()}
            
    except Exception as e:
        return {"run_id": run_id, "error": str(e), "worker_pid": os.getpid()}


def result_collector(result_queue: Queue, total_tasks: int, 
                     results_list: List, progress_dict: Dict) -> None:
    """Collect results from the queue and update progress.
    
    Args:
        result_queue: Queue containing results from worker processes
        total_tasks: Total number of simulation tasks
        results_list: Shared list to store results
        progress_dict: Shared dictionary to track progress
    """
    completed = 0
    while completed < total_tasks:
        try:
            result = result_queue.get(timeout=1.0)
            if result is None:  # Sentinel value for completion
                break
                
            results_list.append(result)
            completed += 1
            
            # Update progress
            progress_dict["completed"] = completed
            progress_dict["total"] = total_tasks
            
            # Print progress every 10% or at least every 5 tasks
            if completed % max(1, total_tasks // 10) == 0 or completed % 5 == 0:
                percentage = (completed / total_tasks) * 100
                print(f"Progress: {completed}/{total_tasks} ({percentage:.1f}%)")
                
        except Exception as e:
            # Timeout or other error
            continue
    
    print(f"Result collector finished: {completed}/{total_tasks} tasks collected")


def run_sequential(params_df: pd.DataFrame) -> tuple:
    """Run simulations sequentially for performance comparison.
    
    Args:
        params_df: DataFrame with parameter combinations
    
    Returns:
        Tuple of (results list, execution time)
    """
    print("Running sequential version...")
    start_time = time.time()
    
    results = []
    for idx, row in params_df.iterrows():
        try:
            # Convert parameters
            steps = int(row["steps"])
            p1 = float(row["p1"])
            p2 = float(row["p2"])
            init_mailly = int(row["init_mailly"])
            init_moulin = int(row["init_moulin"])
            seed = int(row["seed"])
            
            metrics = run_simulation(
                initial_mailly=init_mailly,
                initial_moulin=init_moulin,
                steps=steps,
                p1=p1,
                p2=p2,
                seed=seed
            )
            
            if metrics:
                metrics["run_id"] = idx
                metrics["seed_used"] = seed
                results.append(metrics)
                
        except Exception as e:
            print(f"Error in sequential run {idx}: {e}")
    
    elapsed_time = time.time() - start_time
    print(f"Sequential execution time: {elapsed_time:.2f} seconds")
    return results, elapsed_time


def run_parallel(params_df: pd.DataFrame, num_workers: int) -> tuple:
    """Run simulations in parallel using multiprocessing.
    
    Args:
        params_df: DataFrame with parameter combinations
        num_workers: Number of worker processes
    
    Returns:
        Tuple of (results list, execution time)
    """
    print(f"Running parallel version with {num_workers} worker processes...")
    
    # Prepare task arguments
    tasks = []
    for idx, row in params_df.iterrows():
        tasks.append((row.to_dict(), idx))
    
    total_tasks = len(tasks)
    
    # Create manager for shared data
    with Manager() as manager:
        # Create shared data structures
        results_list = manager.list()
        progress_dict = manager.dict()
        result_queue = manager.Queue()
        
        # Start result collector process
        collector_process = mp.Process(
            target=result_collector,
            args=(result_queue, total_tasks, results_list, progress_dict)
        )
        collector_process.start()
        
        # Start timing
        start_time = time.time()
        
        # Create and configure process pool
        ctx = mp.get_context('spawn')  # More robust context for Windows
        with ctx.Pool(processes=num_workers) as pool:
            # Submit tasks and get async results
            async_results = []
            for task in tasks:
                async_result = pool.apply_async(
                    run_simulation_task,
                    args=(task,),
                    callback=lambda r: result_queue.put(r)
                )
                async_results.append(async_result)
            
            # Wait for all tasks to complete
            pool.close()
            pool.join()
        
        # Signal collector to finish
        result_queue.put(None)
        collector_process.join()
        
        elapsed_time = time.time() - start_time
        
        # Convert shared list to regular list
        final_results = list(results_list)
        
        print(f"Parallel execution time: {elapsed_time:.2f} seconds")
        print(f"Tasks completed: {len(final_results)}/{total_tasks}")
        
        # Show worker distribution
        worker_stats = {}
        for result in final_results:
            pid = result.get("worker_pid", "unknown")
            worker_stats[pid] = worker_stats.get(pid, 0) + 1
        
        print(f"Worker process distribution: {worker_stats}")
        
        return final_results, elapsed_time


def determine_worker_count(workers_arg: str, num_tasks: int) -> int:
    """Determine the number of worker processes to use.
    
    Args:
        workers_arg: Argument value for workers
        num_tasks: Number of simulation tasks
    
    Returns:
        Number of worker processes to use
    """
    if workers_arg == "auto":
        # Use CPU count but limit to number of tasks
        cpu_count = os.cpu_count() or 4
        return min(cpu_count, num_tasks)
    else:
        try:
            num_workers = int(workers_arg)
            return min(max(1, num_workers), num_tasks)
        except ValueError:
            print(f"Warning: Invalid workers value '{workers_arg}', using auto detection")
            cpu_count = os.cpu_count() or 4
            return min(cpu_count, num_tasks)


def save_results(results: List[Dict], output_dir: Path, params_df: pd.DataFrame) -> None:
    """Save simulation results to files.
    
    Args:
        results: List of simulation results
        output_dir: Output directory
        params_df: Original parameters DataFrame
    """
    if not results:
        print("Warning: No results to save")
        return
    
    # Filter valid results
    valid_results = []
    for result in results:
        if isinstance(result, dict) and "run_id" in result:
            valid_results.append(result)
    
    if not valid_results:
        print("Warning: No valid results found")
        return
    
    # Create DataFrame from results
    results_df = pd.DataFrame(valid_results)
    
    # Merge with original parameters for reference
    params_with_results = params_df.copy()
    for col in results_df.columns:
        if col not in params_with_results.columns and col != "run_id":
            # Create columns for results
            params_with_results[col] = None
    
    for _, result in results_df.iterrows():
        run_id = result["run_id"]
        if run_id < len(params_with_results):
            for col in result.index:
                if col != "run_id":
                    params_with_results.at[run_id, col] = result[col]
    
    # Save to CSV
    params_with_results.to_csv(output_dir / "metrics.csv", index=False)
    print(f"Results saved to {output_dir / 'metrics.csv'}")
    
    # Save performance statistics
    with open(output_dir / "performance_stats.txt", "w") as f:
        f.write("PERFORMANCE STATISTICS\n")
        f.write("=" * 50 + "\n\n")
        f.write(f"Total parameter sets: {len(params_df)}\n")
        f.write(f"Successful simulations: {len(valid_results)}\n")
        f.write(f"Success rate: {len(valid_results)/len(params_df)*100:.1f}%\n\n")
        
        if "worker_pid" in results_df.columns:
            f.write("Worker Process Distribution:\n")
            worker_counts = results_df["worker_pid"].value_counts()
            for pid, count in worker_counts.items():
                f.write(f"  Process {pid}: {count} simulations\n")


def generate_plots(results: List[Dict], params_df: pd.DataFrame, output_dir: Path) -> None:
    """Generate plots from simulation results.
    
    Args:
        results: List of simulation results
        params_df: Original parameters DataFrame
        output_dir: Output directory
    """
    if not results:
        print("No results available for plotting")
        return
    
    # Filter valid results with timeseries data
    valid_results = []
    for result in results:
        if (isinstance(result, dict) and 
            "mailly" in result and "moulin" in result and
            isinstance(result["mailly"], list) and 
            isinstance(result["moulin"], list) and
            len(result["mailly"]) > 0 and len(result["moulin"]) > 0):
            valid_results.append(result)
    
    if not valid_results:
        print("No valid timeseries data for plotting")
        return
    
    print(f"Generating plots for {len(valid_results)} runs with valid data...")
    
    # 1. Timeseries plot (first 6 runs)
    plt.figure(figsize=(15, 8))
    
    plot_count = min(6, len(valid_results))
    colors = plt.cm.tab10.colors
    
    for i in range(plot_count):
        result = valid_results[i]
        run_id = result.get("run_id", i)
        color = colors[i % len(colors)]
        
        # Get parameters for this run
        if run_id < len(params_df):
            p1 = params_df.loc[run_id, "p1"]
            p2 = params_df.loc[run_id, "p2"]
            title_suffix = f" (p1={p1}, p2={p2})"
        else:
            title_suffix = ""
        
        # Plot Mailly
        mailly_data = result["mailly"]
        plt.plot(mailly_data, alpha=0.7, color=color, 
                linestyle='-', linewidth=2, 
                label=f"Run {run_id} Mailly{title_suffix}")
        
        # Plot Moulin
        moulin_data = result["moulin"]
        plt.plot(moulin_data, alpha=0.7, color=color, 
                linestyle='--', linewidth=2,
                label=f"Run {run_id} Moulin{title_suffix}")
    
    plt.xlabel("Time Step", fontsize=12)
    plt.ylabel("Number of Bikes", fontsize=12)
    plt.title(f"Bike Station Timeseries (First {plot_count} Runs)", fontsize=14)
    plt.legend(bbox_to_anchor=(1.05, 1), loc='upper left', fontsize=9)
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(output_dir / "timeseries_plot.png", dpi=150, bbox_inches='tight')
    print(f"Timeseries plot saved: {output_dir / 'timeseries_plot.png'}")
    
    # 2. Summary statistics plot
    if len(valid_results) > 2:
        fig, axes = plt.subplots(2, 3, figsize=(18, 12))
        
        # Prepare data
        p1_values = []
        p2_values = []
        avg_mailly = []
        avg_moulin = []
        final_mailly = []
        final_moulin = []
        
        for result in valid_results:
            run_id = result.get("run_id", 0)
            if run_id < len(params_df):
                try:
                    p1_values.append(float(params_df.loc[run_id, "p1"]))
                    p2_values.append(float(params_df.loc[run_id, "p2"]))
                    
                    mailly_data = result["mailly"]
                    moulin_data = result["moulin"]
                    
                    if mailly_data:
                        avg_mailly.append(np.mean(mailly_data))
                        final_mailly.append(mailly_data[-1])
                    
                    if moulin_data:
                        avg_moulin.append(np.mean(moulin_data))
                        final_moulin.append(moulin_data[-1])
                        
                except Exception as e:
                    continue
        
        # Plot 1: Average bikes vs p1
        if p1_values and avg_mailly and avg_moulin:
            scatter1 = axes[0, 0].scatter(p1_values, avg_mailly, alpha=0.7, s=80, 
                                         c='blue', edgecolors='black', label='Mailly')
            scatter2 = axes[0, 0].scatter(p1_values, avg_moulin, alpha=0.7, s=80,
                                         c='red', edgecolors='black', label='Moulin')
            axes[0, 0].set_xlabel('p1 (Mailly→Moulin probability)', fontsize=11)
            axes[0, 0].set_ylabel('Average Bikes', fontsize=11)
            axes[0, 0].set_title('Average Bikes vs p1', fontsize=12)
            axes[0, 0].legend()
            axes[0, 0].grid(True, alpha=0.3)
        
        # Plot 2: Average bikes vs p2
        if p2_values and avg_mailly and avg_moulin:
            axes[0, 1].scatter(p2_values, avg_mailly, alpha=0.7, s=80,
                              c='blue', edgecolors='black', label='Mailly')
            axes[0, 1].scatter(p2_values, avg_moulin, alpha=0.7, s=80,
                              c='red', edgecolors='black', label='Moulin')
            axes[0, 1].set_xlabel('p2 (Moulin→Mailly probability)', fontsize=11)
            axes[0, 1].set_ylabel('Average Bikes', fontsize=11)
            axes[0, 1].set_title('Average Bikes vs p2', fontsize=12)
            axes[0, 1].legend()
            axes[0, 1].grid(True, alpha=0.3)
        
        # Plot 3: Final bikes vs p1
        if p1_values and final_mailly and final_moulin:
            axes[0, 2].scatter(p1_values, final_mailly, alpha=0.7, s=80,
                              c='blue', edgecolors='black', label='Mailly')
            axes[0, 2].scatter(p1_values, final_moulin, alpha=0.7, s=80,
                              c='red', edgecolors='black', label='Moulin')
            axes[0, 2].set_xlabel('p1 (Mailly→Moulin probability)', fontsize=11)
            axes[0, 2].set_ylabel('Final Bikes', fontsize=11)
            axes[0, 2].set_title('Final Bikes vs p1', fontsize=12)
            axes[0, 2].legend()
            axes[0, 2].grid(True, alpha=0.3)
        
        # Plot 4: Mailly vs Moulin correlation
        if avg_mailly and avg_moulin:
            axes[1, 0].scatter(avg_mailly, avg_moulin, alpha=0.7, s=100,
                              c='green', edgecolors='black')
            axes[1, 0].set_xlabel('Average Bikes at Mailly', fontsize=11)
            axes[1, 0].set_ylabel('Average Bikes at Moulin', fontsize=11)
            axes[1, 0].set_title('Mailly vs Moulin Correlation', fontsize=12)
            
            # Add y=x line
            all_values = avg_mailly + avg_moulin
            if all_values:
                min_val = min(all_values)
                max_val = max(all_values)
                axes[1, 0].plot([min_val, max_val], [min_val, max_val], 
                               'k--', alpha=0.5, label='y=x')
                axes[1, 0].legend()
                axes[1, 0].grid(True, alpha=0.3)
        
        # Plot 5: Parameter space visualization
        if p1_values and p2_values and avg_mailly:
            scatter = axes[1, 1].scatter(p1_values, p2_values, alpha=0.7, s=100,
                                        c=avg_mailly, cmap='viridis', edgecolors='black')
            axes[1, 1].set_xlabel('p1 (Mailly→Moulin)', fontsize=11)
            axes[1, 1].set_ylabel('p2 (Moulin→Mailly)', fontsize=11)
            axes[1, 1].set_title('Parameter Space (colored by Mailly avg)', fontsize=12)
            plt.colorbar(scatter, ax=axes[1, 1], label='Average Bikes at Mailly')
            axes[1, 1].grid(True, alpha=0.3)
        
        # Plot 6: Performance summary (empty or custom)
        axes[1, 2].axis('off')
        info_text = f"Multiprocessing Analysis\n"
        info_text += f"Total runs: {len(valid_results)}\n"
        info_text += f"Parameters varied: p1, p2\n"
        info_text += f"Using multiprocessing with Queue\n"
        axes[1, 2].text(0.1, 0.5, info_text, fontsize=11, 
                       verticalalignment='center',
                       bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))
        
        plt.tight_layout()
        plt.savefig(output_dir / "summary_analysis.png", dpi=150)
        print(f"Summary analysis plot saved: {output_dir / 'summary_analysis.png'}")
    
    plt.close('all')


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
    8. Measure and document performance
    """
    args = parse_args()
    
    # 1. Read parameters
    try:
        params_df = pd.read_csv(args.params)
        print(f"Loaded {len(params_df)} parameter combinations")
        
        # Ensure required columns exist
        required_columns = ["steps", "p1", "p2", "init_mailly", "init_moulin", "seed"]
        for col in required_columns:
            if col not in params_df.columns:
                raise ValueError(f"Missing required column: {col}")
        
        # Convert seed to integer
        if params_df["seed"].dtype != 'int64':
            params_df["seed"] = params_df["seed"].astype(int)
        
    except Exception as e:
        print(f"Error reading parameters file: {e}")
        return
    
    # 2. Create output directory
    output_dir = Path(args.out_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Save parameters for reference
    params_df.to_csv(output_dir / "parameters_used.csv", index=False)
    
    # 3. Determine worker count
    num_workers = determine_worker_count(args.workers, len(params_df))
    print(f"Using {num_workers} worker processes")
    
    # 4. Performance comparison
    sequential_time = None
    parallel_time = None
    results = []
    
    if args.sequential:
        print("\n" + "="*60)
        print("PERFORMANCE COMPARISON: Sequential vs Parallel")
        print("="*60)
        
        # Run sequential version
        seq_results, sequential_time = run_sequential(params_df)
        print(f"Sequential - Completed: {len(seq_results)}/{len(params_df)}")
        
        # Run parallel version
        par_results, parallel_time = run_parallel(params_df, num_workers)
        results = par_results
        
        # Compare results
        if seq_results and par_results:
            print(f"\nParallel - Completed: {len(par_results)}/{len(params_df)}")
            
            # Check consistency
            seq_success = len([r for r in seq_results if "error" not in r])
            par_success = len([r for r in par_results if "error" not in r])
            print(f"Sequential successful: {seq_success}")
            print(f"Parallel successful: {par_success}")
    else:
        # Run only parallel version
        results, parallel_time = run_parallel(params_df, num_workers)
    
    # 5. Save results
    save_results(results, output_dir, params_df)
    
    # 6. Performance analysis and documentation
    print("\n" + "="*60)
    print("PERFORMANCE ANALYSIS")
    print("="*60)
    
    performance_data = {
        "total_simulations": len(params_df),
        "worker_processes": num_workers,
        "parallel_time": parallel_time,
    }
    
    if sequential_time:
        performance_data["sequential_time"] = sequential_time
        if parallel_time > 0:
            speedup = sequential_time / parallel_time
            performance_data["speedup"] = speedup
            efficiency = (speedup / num_workers) * 100
            performance_data["efficiency"] = efficiency
            
            print(f"Sequential time: {sequential_time:.2f}s")
            print(f"Parallel time: {parallel_time:.2f}s")
            print(f"Speedup: {speedup:.2f}x")
            print(f"Efficiency: {efficiency:.1f}%")
            print(f"Optimal speedup (theoretical): {num_workers}x")
    
    if parallel_time and len(params_df) > 0:
        sims_per_second = len(params_df) / parallel_time
        time_per_sim = parallel_time / len(params_df)
        print(f"Simulations per second: {sims_per_second:.2f}")
        print(f"Time per simulation: {time_per_sim:.4f}s")
        performance_data["sims_per_second"] = sims_per_second
        performance_data["time_per_sim"] = time_per_sim
    
    # Save performance report
    with open(output_dir / "performance_report.md", "w") as f:
        f.write("# Multiprocessing Performance Report\n\n")
        f.write("## Configuration\n")
        f.write(f"- Total parameter sets: {performance_data['total_simulations']}\n")
        f.write(f"- Worker processes: {performance_data['worker_processes']}\n")
        f.write(f"- System CPU cores: {os.cpu_count()}\n\n")
        
        f.write("## Results\n")
        if "sequential_time" in performance_data:
            f.write("### Performance Comparison\n")
            f.write(f"- Sequential execution time: {performance_data['sequential_time']:.2f}s\n")
            f.write(f"- Parallel execution time: {performance_data['parallel_time']:.2f}s\n")
            f.write(f"- **Speedup achieved: {performance_data['speedup']:.2f}x**\n")
            f.write(f"- Parallel efficiency: {performance_data['efficiency']:.1f}%\n\n")
        
        f.write("### Parallel Performance Metrics\n")
        f.write(f"- Simulations per second: {performance_data.get('sims_per_second', 0):.2f}\n")
        f.write(f"- Average time per simulation: {performance_data.get('time_per_sim', 0):.4f}s\n\n")
        
        f.write("## Analysis\n")
        f.write("### Strengths of Multiprocessing Approach\n")
        f.write("1. **True parallelism**: Each process runs in separate memory space\n")
        f.write("2. **Bypasses GIL**: No Global Interpreter Lock limitations\n")
        f.write("3. **Better CPU utilization**: Full use of multi-core processors\n")
        f.write("4. **Robust error handling**: Process failures don't crash entire program\n\n")
        
        f.write("### Limitations and Considerations\n")
        f.write("1. **Memory overhead**: Each process has separate memory space\n")
        f.write("2. **Inter-process communication (IPC)**: Queue adds some overhead\n")
        f.write("3. **Startup cost**: Process creation is heavier than threads\n")
        f.write("4. **Pickling requirements**: Data must be serializable for IPC\n")
        f.write("5. **Windows compatibility**: Requires `if __name__ == '__main__':` guard\n\n")
        
        f.write("### Recommendations\n")
        f.write("1. Use multiprocessing for CPU-bound tasks like simulations\n")
        f.write("2. Balance number of workers with available CPU cores\n")
        f.write("3. Use `Queue` for safe result collection\n")
        f.write("4. Consider chunking tasks to reduce IPC overhead\n")
        f.write("5. Monitor memory usage for large simulations\n")
    
    print(f"\nPerformance report saved: {output_dir / 'performance_report.md'}")
    
    # 7. Generate plots if requested
    if args.plot:
        print("\n" + "="*60)
        print("GENERATING PLOTS")
        print("="*60)
        generate_plots(results, params_df, output_dir)
    
    print("\n" + "="*60)
    print("MULTIPROCESSING SWEEP COMPLETE")
    print("="*60)


if __name__ == "__main__":
    # IMPORTANT: On Windows, multiprocessing requires this guard
    main()