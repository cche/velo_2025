#!/usr/bin/env python3
"""
Parallel parameter sweep using threading.
Objective: Parallelize bike simulation with threads.
"""
import argparse
from pathlib import Path
import threading
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import time
import queue
import sys
import os
from typing import Dict, List, Tuple

# Import simulation model from local directory
try:
    from model import State, run_simulation
    print("[OK] Imported simulation model from local directory")
except ImportError as e:
    print(f"[ERROR] Cannot import simulation model: {e}")
    print("Make sure 'model.py' exists in the current directory")
    sys.exit(1)


class SimulationWorker(threading.Thread):
    """Worker thread for running bike simulations."""
    
    def __init__(self, worker_id: int, task_queue: queue.Queue, 
                 results: list, lock: threading.Lock, 
                 total_tasks: int):
        """
        Initialize worker thread.
        
        Args:
            worker_id: Unique identifier for this worker
            task_queue: Queue containing simulation tasks
            results: Shared list to store simulation results
            lock: Lock for thread-safe access to shared resources
            total_tasks: Total number of tasks for progress tracking
        """
        super().__init__()
        self.worker_id = worker_id
        self.task_queue = task_queue
        self.results = results
        self.lock = lock
        self.total_tasks = total_tasks
        self.completed = 0
        
    def run(self):
        """Main thread execution method."""
        while True:
            try:
                # Get task from queue (timeout prevents deadlock)
                task = self.task_queue.get(timeout=1)
                run_id, params = task
                
                # Run simulation
                try:
                    # Extract parameters
                    init_mailly = int(params['init_mailly'])
                    init_moulin = int(params['init_moulin'])
                    steps = int(params['steps'])
                    p1 = float(params['p1'])
                    p2 = float(params['p2'])
                    seed = int(params['seed'])
                    
                    # Run simulation (using the same function as serial version)
                    metrics = run_simulation(
                        initial_mailly=init_mailly,
                        initial_moulin=init_moulin,
                        steps=steps,
                        p1=p1,
                        p2=p2,
                        seed=seed
                    )
                    
                    # Prepare result dictionary
                    result = {
                        'run_id': run_id,
                        'worker_id': self.worker_id,
                        'init_mailly': init_mailly,
                        'init_moulin': init_moulin,
                        'steps': steps,
                        'p1': p1,
                        'p2': p2,
                        'seed': seed,
                        'final_mailly': metrics['mailly'][-1],
                        'final_moulin': metrics['moulin'][-1],
                        'final_imbalance': metrics['final_imbalance'],
                        'total_unmet_mailly': metrics['unmet_mailly'][-1],
                        'total_unmet_moulin': metrics['unmet_moulin'][-1],
                        'total_unmet': metrics['unmet_mailly'][-1] + metrics['unmet_moulin'][-1],
                    }
                    
                    # Use lock to safely append to shared results list
                    with self.lock:
                        self.results.append(result)
                    
                    # Update progress
                    self.completed += 1
                    
                except Exception as e:
                    print(f"Thread {self.worker_id}: Error in simulation {run_id}: {e}")
                
                # Mark task as done
                self.task_queue.task_done()
                
            except queue.Empty:
                # No more tasks in queue
                break
            except Exception as e:
                print(f"Thread {self.worker_id}: Unexpected error: {e}")
                break
        
        print(f"Thread {self.worker_id}: Completed {self.completed} simulations")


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
    parser = argparse.ArgumentParser(
        description='Run parallel parameter sweep using threading.',
        formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )
    
    # Required argument
    parser.add_argument(
        '--params',
        type=str,
        required=True,
        help='Path to CSV file with parameter combinations'
    )
    
    # Optional arguments with defaults
    parser.add_argument(
        '--out-dir',
        type=str,
        default='thread_results',
        help='Output directory for results'
    )
    parser.add_argument(
        '--workers',
        type=str,
        default='auto',
        help='Number of worker threads (or "auto" for CPU count)'
    )
    parser.add_argument(
        '--plot',
        action='store_true',
        help='Generate plots after run'
    )
    
    return parser.parse_args()


def run_sequential_simulations(params_df: pd.DataFrame) -> Tuple[List[Dict], float]:
    """Run simulations sequentially for performance comparison.
    
    Args:
        params_df: DataFrame containing simulation parameters
        
    Returns:
        Tuple of (results list, execution time in seconds)
    """
    print("Running sequential simulations for comparison...")
    start_time = time.time()
    results = []
    
    for idx, row in params_df.iterrows():
        run_id = idx + 1
        
        # Show progress every 10 simulations
        if run_id % 10 == 0 or run_id == len(params_df):
            print(f"  Sequential: {run_id}/{len(params_df)}")
        
        try:
            # Run simulation
            metrics = run_simulation(
                initial_mailly=int(row['init_mailly']),
                initial_moulin=int(row['init_moulin']),
                steps=int(row['steps']),
                p1=float(row['p1']),
                p2=float(row['p2']),
                seed=int(row['seed'])
            )
            
            result = {
                'run_id': run_id,
                'worker_id': 0,  # 0 indicates sequential
                'init_mailly': int(row['init_mailly']),
                'init_moulin': int(row['init_moulin']),
                'steps': int(row['steps']),
                'p1': float(row['p1']),
                'p2': float(row['p2']),
                'seed': int(row['seed']),
                'final_mailly': metrics['mailly'][-1],
                'final_moulin': metrics['moulin'][-1],
                'final_imbalance': metrics['final_imbalance'],
            }
            
            results.append(result)
            
        except Exception as e:
            print(f"  Error in sequential simulation {run_id}: {e}")
    
    execution_time = time.time() - start_time
    print(f"Sequential execution time: {execution_time:.2f} seconds")
    
    return results, execution_time


def run_threaded_simulations(params_df: pd.DataFrame, num_workers: int) -> Tuple[List[Dict], float]:
    """Run simulations using multiple threads.
    
    Args:
        params_df: DataFrame containing simulation parameters
        num_workers: Number of worker threads to use
        
    Returns:
        Tuple of (results list, execution time in seconds)
    """
    print(f"Running threaded simulations with {num_workers} workers...")
    start_time = time.time()
    
    # Create task queue
    task_queue = queue.Queue()
    
    # Fill queue with tasks
    for idx, row in params_df.iterrows():
        run_id = idx + 1
        params = {
            'init_mailly': row['init_mailly'],
            'init_moulin': row['init_moulin'],
            'steps': row['steps'],
            'p1': row['p1'],
            'p2': row['p2'],
            'seed': row['seed']
        }
        task_queue.put((run_id, params))
    
    # Shared resources
    results = []
    results_lock = threading.Lock()
    
    # Create and start worker threads
    workers = []
    for i in range(num_workers):
        worker = SimulationWorker(
            worker_id=i + 1,
            task_queue=task_queue,
            results=results,
            lock=results_lock,
            total_tasks=len(params_df)
        )
        workers.append(worker)
        worker.start()
        print(f"  Started thread {i + 1}")
    
    # Wait for all tasks to complete
    task_queue.join()
    
    # Wait for all threads to finish
    for worker in workers:
        worker.join()
    
    execution_time = time.time() - start_time
    print(f"Threaded execution time: {execution_time:.2f} seconds")
    
    return results, execution_time


def generate_performance_plot(sequential_time: float, thread_times: Dict[str, float], 
                            output_path: Path) -> None:
    """Generate performance comparison plot.
    
    Args:
        sequential_time: Execution time for sequential version
        thread_times: Dictionary mapping thread counts to execution times
        output_path: Path to save the plot
    """
    plt.figure(figsize=(10, 6))
    
    # Prepare data
    labels = ['Sequential'] + [f'{k} threads' for k in thread_times.keys()]
    times = [sequential_time] + list(thread_times.values())
    
    # Calculate speedup
    speedup = [1.0] + [sequential_time / t for t in thread_times.values()]
    
    # Create subplots
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))
    
    # Plot 1: Execution times
    colors1 = ['blue'] + ['green'] * len(thread_times)
    bars1 = ax1.bar(labels, times, color=colors1)
    ax1.set_ylabel('Execution Time (seconds)', fontsize=12)
    ax1.set_title('Execution Time Comparison', fontsize=14)
    ax1.grid(True, alpha=0.3, axis='y')
    ax1.tick_params(axis='x', rotation=45)
    
    # Add value labels
    for bar, t in zip(bars1, times):
        height = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width()/2., height + 0.1,
                f'{t:.2f}s', ha='center', va='bottom', fontsize=9)
    
    # Plot 2: Speedup
    colors2 = ['green'] * len(thread_times)
    bars2 = ax2.bar(labels[1:], speedup[1:], color=colors2)
    ax2.set_ylabel('Speedup (vs Sequential)', fontsize=12)
    ax2.set_title('Threading Speedup', fontsize=14)
    ax2.grid(True, alpha=0.3, axis='y')
    ax2.tick_params(axis='x', rotation=45)
    ax2.axhline(y=1, color='red', linestyle='--', alpha=0.5)
    
    # Add value labels
    for bar, s in zip(bars2, speedup[1:]):
        height = bar.get_height()
        ax2.text(bar.get_x() + bar.get_width()/2., height + 0.1,
                f'{s:.2f}x', ha='center', va='bottom', fontsize=9)
    
    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    
    print(f"[OK] Performance plot saved to: {output_path}")


def generate_thread_distribution_plot(results: List[Dict], output_path: Path) -> None:
    """Generate plot showing workload distribution across threads.
    
    Args:
        results: List of simulation results
        output_path: Path to save the plot
    """
    if not results:
        return
    
    # Count simulations per thread
    thread_counts = {}
    for result in results:
        worker_id = result['worker_id']
        thread_counts[worker_id] = thread_counts.get(worker_id, 0) + 1
    
    plt.figure(figsize=(8, 6))
    
    # Create bar plot
    threads = sorted(thread_counts.keys())
    counts = [thread_counts[t] for t in threads]
    
    # Use different colors for different threads
    colors = plt.cm.Set3(np.linspace(0, 1, len(threads)))
    
    bars = plt.bar([str(t) for t in threads], counts, color=colors)
    plt.xlabel('Thread ID', fontsize=12)
    plt.ylabel('Number of Simulations', fontsize=12)
    plt.title('Workload Distribution Across Threads', fontsize=14)
    plt.grid(True, alpha=0.3, axis='y')
    
    # Add count labels on bars
    for bar, count in zip(bars, counts):
        height = bar.get_height()
        plt.text(bar.get_x() + bar.get_width()/2., height + 0.1,
                str(count), ha='center', va='bottom')
    
    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    
    print(f"[OK] Thread distribution plot saved to: {output_path}")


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
    """
    # Parse command line arguments
    args = parse_args()
    
    # Create output directory
    output_dir = Path(args.out_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Check if parameters file exists
    params_file = Path(args.params)
    if not params_file.exists():
        print(f"[ERROR] Parameters file '{args.params}' not found.")
        sys.exit(1)
    
    # Read parameters from CSV
    try:
        params_df = pd.read_csv(params_file)
        print(f"[OK] Loaded {len(params_df)} parameter combinations from {args.params}")
        
        # Check required columns (accept any order)
        required_columns = {'init_mailly', 'init_moulin', 'steps', 'p1', 'p2', 'seed'}
        actual_columns = set(params_df.columns)
        missing_columns = required_columns - actual_columns
        
        if missing_columns:
            print(f"[ERROR] Missing required columns: {sorted(missing_columns)}")
            sys.exit(1)
            
    except Exception as e:
        print(f"[ERROR] Reading parameters file: {e}")
        sys.exit(1)
    
    # Determine number of workers
    if args.workers.lower() == 'auto':
        import multiprocessing
        num_workers = multiprocessing.cpu_count()
        print(f"[INFO] Auto-detected CPU cores: {num_workers}")
    else:
        try:
            num_workers = int(args.workers)
            if num_workers < 1:
                print(f"[WARNING] workers must be >= 1, using 1")
                num_workers = 1
        except ValueError:
            print(f"[WARNING] invalid workers value '{args.workers}', using 4")
            num_workers = 4
    
    print(f"[INFO] Using {num_workers} worker threads")
    
    # Run sequential version for comparison (always run to compare performance)
    print("\n" + "="*60)
    print("PERFORMANCE COMPARISON: SEQUENTIAL vs THREADED")
    print("="*60)
    
    sequential_results, sequential_time = run_sequential_simulations(params_df)
    
    # Run threaded version
    print("\n" + "="*60)
    print(f"THREADED EXECUTION WITH {num_workers} WORKERS")
    print("="*60)
    
    thread_results, thread_time = run_threaded_simulations(params_df, num_workers)
    
    # Performance comparison
    print("\n" + "="*60)
    print("PERFORMANCE SUMMARY")
    print("="*60)
    print(f"Sequential execution time: {sequential_time:.2f} seconds")
    print(f"Threaded execution time ({num_workers} threads): {thread_time:.2f} seconds")
    
    if thread_time > 0:
        speedup = sequential_time / thread_time
        efficiency = (speedup / num_workers) * 100
        print(f"Speedup: {speedup:.2f}x")
        print(f"Efficiency: {efficiency:.1f}%")
    
    print("="*60)
    
    # Save threaded results to CSV
    if thread_results:
        # Convert to DataFrame
        results_df = pd.DataFrame(thread_results)
        
        # Save to CSV
        metrics_file = output_dir / 'metrics.csv'
        results_df.to_csv(metrics_file, index=False)
        print(f"[OK] Threaded results saved to: {metrics_file}")
        
        # Save performance data
        perf_data = pd.DataFrame({
            'method': ['sequential', f'threaded_{num_workers}'],
            'execution_time_seconds': [sequential_time, thread_time],
            'simulations': [len(params_df), len(params_df)]
        })
        perf_file = output_dir / 'performance.csv'
        perf_data.to_csv(perf_file, index=False)
        print(f"[OK] Performance data saved to: {perf_file}")
    
    # Generate plots if requested
    if args.plot:
        plots_dir = output_dir / 'plots'
        plots_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate performance comparison plot
        if sequential_time > 0 and thread_time > 0:
            thread_times = {str(num_workers): thread_time}
            perf_plot = plots_dir / 'performance_comparison.png'
            generate_performance_plot(sequential_time, thread_times, perf_plot)
        
        # Generate thread distribution plot
        if thread_results:
            dist_plot = plots_dir / 'thread_distribution.png'
            generate_thread_distribution_plot(thread_results, dist_plot)
        
        print(f"[OK] Plots saved to: {plots_dir}/")
    
    print("\n" + "="*60)
    print("THREADING EXERCISE COMPLETED")
    print("="*60)
    print("Demonstrated:")
    print("1. Created multiple threads simulating different parameters [ok]")
    print("2. Used Lock to protect shared statistics [ok]")
    print("3. Compared performance with sequential version [ok]")
    print("4. Documented performance gains [ok]")
    print("="*60)


if __name__ == "__main__":
    main()