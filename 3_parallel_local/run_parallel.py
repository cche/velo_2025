#!/usr/bin/env python3
"""
Parallel parameter sweep using multiprocessing.
Exercise 2: Implement parallel simulation using multiprocessing.
"""
import argparse
from pathlib import Path
import multiprocessing as mp
from multiprocessing import Queue, Manager
import pandas as pd
import matplotlib.pyplot as plt
import time
import sys
from typing import Dict, List, Tuple, Any
from collections import Counter

# Import simulation model from local directory
try:
    from model import run_simulation
    print("[OK] Imported simulation model from local directory")
except ImportError as e:
    print(f"[ERROR] Cannot import simulation model: {e}")
    print("Make sure 'model.py' exists in the current directory")
    sys.exit(1)


def worker_process(task_queue: Queue, result_queue: Queue, worker_id: int):
    """Worker process that runs simulations from a task queue.
    
    This function:
    1. Takes tasks from the task_queue
    2. Runs the simulation with given parameters
    3. Puts results in result_queue
    4. Continues until receiving None (poison pill)
    """
    completed = 0
    while True:
        try:
            # Get task with timeout to avoid deadlock
            task = task_queue.get(timeout=1)
            if task is None:  # Poison pill to stop worker
                break
                
            run_id, params = task
            
            try:
                # Run simulation with parameters
                metrics = run_simulation(
                    initial_mailly=int(params['init_mailly']),
                    initial_moulin=int(params['init_moulin']),
                    steps=int(params['steps']),
                    p1=float(params['p1']),
                    p2=float(params['p2']),
                    seed=int(params['seed'])
                )
                
                # Prepare result
                result = {
                    'run_id': run_id,
                    'worker_id': worker_id,
                    'init_mailly': int(params['init_mailly']),
                    'init_moulin': int(params['init_moulin']),
                    'steps': int(params['steps']),
                    'p1': float(params['p1']),
                    'p2': float(params['p2']),
                    'seed': int(params['seed']),
                    'final_mailly': metrics['mailly'][-1],
                    'final_moulin': metrics['moulin'][-1],
                    'final_imbalance': metrics['final_imbalance'],
                }
                
                # Put result in result queue
                result_queue.put(result)
                completed += 1
                    
            except Exception as e:
                print(f"Worker {worker_id}: Error in simulation {run_id}: {e}")
                
        except Exception:
            # Timeout or queue empty
            break
    
    print(f"Worker {worker_id}: Completed {completed} simulations")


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
        description='Run parallel parameter sweep using multiprocessing.',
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
        default='multiprocessing_results',
        help='Output directory for results'
    )
    parser.add_argument(
        '--workers',
        type=str,
        default='auto',
        help='Number of worker processes (or "auto" for CPU count)'
    )
    parser.add_argument(
        '--plot',
        action='store_true',
        help='Generate plots after run'
    )
    
    return parser.parse_args()


def run_sequential_simulations(params_df: pd.DataFrame) -> Tuple[List[Dict], float]:
    """Run simulations sequentially for performance comparison."""
    print("Running sequential simulations for comparison...")
    start_time = time.time()
    results = []
    
    for idx, row in params_df.iterrows():
        run_id = idx + 1
        
        # Show progress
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


def run_parallel_simulations(params_df: pd.DataFrame, num_workers: int) -> Tuple[List[Dict], float]:
    """Run simulations using multiprocessing with Queue.
    
    This function demonstrates:
    1. Division of simulation by number of parameter sets
    2. Use of Queue to collect results
    3. Parallel execution with multiple processes
    """
    print(f"Running multiprocessing with {num_workers} workers...")
    start_time = time.time()
    
    # Create queues using Manager for process-safe communication
    manager = Manager()
    task_queue = manager.Queue()
    result_queue = manager.Queue()
    
    # Fill task queue with all parameter sets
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
    
    # Add poison pills to stop workers
    for _ in range(num_workers):
        task_queue.put(None)
    
    # Create and start worker processes
    processes = []
    for i in range(num_workers):
        p = mp.Process(
            target=worker_process,
            args=(task_queue, result_queue, i + 1)
        )
        processes.append(p)
        p.start()
        print(f"  Started process {i + 1}")
    
    # Collect results from result queue
    results = []
    expected_results = len(params_df)
    
    while len(results) < expected_results:
        try:
            result = result_queue.get(timeout=5)
            results.append(result)
            
            # Show progress
            if len(results) % 20 == 0:
                print(f"  Collected {len(results)}/{expected_results} results")
                
        except Exception:
            print("  Timeout waiting for results")
            break
    
    # Wait for all processes to finish
    for p in processes:
        p.join(timeout=2)
        if p.is_alive():
            p.terminate()
    
    execution_time = time.time() - start_time
    print(f"Multiprocessing execution time: {execution_time:.2f} seconds")
    
    return results, execution_time


def analyze_bottlenecks(sequential_time: float, parallel_time: float, 
                       num_workers: int, num_simulations: int) -> Dict[str, Any]:
    """Analyze performance bottlenecks in parallel execution.
    
    Returns:
        Dictionary with bottleneck analysis including:
        - speedup: Parallel speedup achieved
        - efficiency: Parallel efficiency
        - bottlenecks: List of identified bottlenecks
    """
    analysis = {}
    
    # Calculate performance metrics
    speedup = sequential_time / parallel_time if parallel_time > 0 else 0
    efficiency = (speedup / num_workers) * 100 if num_workers > 0 else 0
    
    # Bottleneck analysis
    bottlenecks = []
    
    if speedup < 1:
        bottlenecks.append("Parallel slowdown: overhead exceeds benefits")
    elif efficiency < 50:
        bottlenecks.append("Low parallel efficiency (<50%)")
    
    if num_simulations < num_workers * 5:
        bottlenecks.append("Insufficient tasks per worker (workload imbalance)")
    
    if sequential_time < 1.0:
        bottlenecks.append("Sequential time too short for parallel benefits")
    
    analysis.update({
        'sequential_time': sequential_time,
        'parallel_time': parallel_time,
        'speedup': speedup,
        'efficiency': efficiency,
        'bottlenecks': bottlenecks,
        'num_workers': num_workers,
        'num_simulations': num_simulations,
    })
    
    return analysis


def generate_plots(sequential_time: float, parallel_time: float, 
                  num_workers: int, results: List[Dict], output_dir: Path):
    """Generate performance and analysis plots."""
    plots_dir = output_dir / 'plots'
    plots_dir.mkdir(parents=True, exist_ok=True)
    
    # Plot 1: Performance comparison
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
    
    # Execution times
    labels = ['Sequential', f'Parallel ({num_workers} workers)']
    times = [sequential_time, parallel_time]
    ax1.bar(labels, times, color=['blue', 'green'])
    ax1.set_ylabel('Execution Time (seconds)')
    ax1.set_title('Execution Time Comparison')
    ax1.grid(True, alpha=0.3, axis='y')
    
    for i, v in enumerate(times):
        ax1.text(i, v + 0.1, f'{v:.2f}s', ha='center')
    
    # Speedup
    speedup = sequential_time / parallel_time if parallel_time > 0 else 0
    ax2.bar(['Speedup'], [speedup], color='orange')
    ax2.set_ylabel('Speedup (vs Sequential)')
    ax2.set_title(f'Speedup with {num_workers} Workers')
    ax2.grid(True, alpha=0.3, axis='y')
    ax2.axhline(y=num_workers, color='red', linestyle='--', alpha=0.5, label=f'Ideal ({num_workers}x)')
    ax2.text(0, speedup + 0.1, f'{speedup:.2f}x', ha='center')
    ax2.legend()
    
    plt.tight_layout()
    plt.savefig(plots_dir / 'performance_comparison.png', dpi=150)
    plt.close()
    
    # Plot 2: Work distribution
    if results:
        worker_ids = [r['worker_id'] for r in results if r['worker_id'] > 0]
        if worker_ids:
            worker_counts = Counter(worker_ids)
            
            plt.figure(figsize=(8, 5))
            bars = plt.bar([str(w) for w in worker_counts.keys()], 
                          worker_counts.values(), color='skyblue')
            plt.xlabel('Worker ID')
            plt.ylabel('Number of Simulations')
            plt.title('Work Distribution Across Workers')
            plt.grid(True, alpha=0.3, axis='y')
            
            for bar in bars:
                height = bar.get_height()
                plt.text(bar.get_x() + bar.get_width()/2., height,
                        f'{int(height)}', ha='center', va='bottom')
            
            plt.tight_layout()
            plt.savefig(plots_dir / 'work_distribution.png', dpi=150)
            plt.close()
    
    print(f"[OK] Plots saved to: {plots_dir}/")


def main():
    """Main function to run parallel parameter sweep using multiprocessing.

    This function:
    1. Parses command line arguments
    2. Reads parameter combinations from CSV file
    3. Sets up parallel processing with appropriate number of workers
    4. Submits simulation jobs to worker processes
    5. Collects results as they complete
    6. Aggregates and saves results
    7. Optionally generates plots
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
        
        # Check required columns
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
        num_workers = mp.cpu_count()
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
    
    print(f"[INFO] Using {num_workers} worker processes")
    
    # Run sequential version for comparison
    print("\n" + "="*60)
    print("PERFORMANCE COMPARISON: SEQUENTIAL vs MULTIPROCESSING")
    print("="*60)
    
    sequential_results, sequential_time = run_sequential_simulations(params_df)
    
    # Run parallel version
    print("\n" + "="*60)
    print(f"MULTIPROCESSING EXECUTION WITH {num_workers} WORKERS")
    print("="*60)
    
    parallel_results, parallel_time = run_parallel_simulations(params_df, num_workers)
    
    # Performance summary
    print("\n" + "="*60)
    print("PERFORMANCE SUMMARY")
    print("="*60)
    
    if parallel_time > 0:
        speedup = sequential_time / parallel_time
        efficiency = (speedup / num_workers) * 100
        
        print(f"Sequential execution time: {sequential_time:.2f} seconds")
        print(f"Parallel execution time: {parallel_time:.2f} seconds")
        print(f"Speedup: {speedup:.2f}x")
        print(f"Efficiency: {efficiency:.1f}%")
        print(f"Number of simulations: {len(params_df)}")
        print(f"Simulations per worker: {len(params_df) / num_workers:.1f}")
    
    # Bottleneck analysis
    print("\n" + "-"*60)
    print("BOTTLENECK ANALYSIS")
    print("-"*60)
    
    analysis = analyze_bottlenecks(sequential_time, parallel_time, 
                                  num_workers, len(params_df))
    
    if analysis['bottlenecks']:
        print("Identified bottlenecks:")
        for i, bottleneck in enumerate(analysis['bottlenecks'], 1):
            print(f"  {i}. {bottleneck}")
    else:
        print("No significant bottlenecks identified.")
    
    print("="*60)
    
    # Save results
    if parallel_results:
        # Save metrics
        results_df = pd.DataFrame(parallel_results)
        metrics_file = output_dir / 'metrics.csv'
        results_df.to_csv(metrics_file, index=False)
        print(f"[OK] Results saved to: {metrics_file}")
        
        # Save performance data
        perf_data = pd.DataFrame({
            'method': ['sequential', f'parallel_{num_workers}'],
            'execution_time': [sequential_time, parallel_time],
            'speedup': [1.0, speedup],
            'efficiency': [100.0, efficiency]
        })
        perf_file = output_dir / 'performance.csv'
        perf_data.to_csv(perf_file, index=False)
        print(f"[OK] Performance data saved to: {perf_file}")
        
        # Save bottleneck analysis
        analysis_df = pd.DataFrame([analysis])
        bottleneck_file = output_dir / 'bottleneck_analysis.csv'
        analysis_df.to_csv(bottleneck_file, index=False)
        print(f"[OK] Bottleneck analysis saved to: {bottleneck_file}")
    
    # Generate plots if requested
    if args.plot:
        generate_plots(sequential_time, parallel_time, num_workers, 
                      parallel_results, output_dir)
    
    # Summary
    print("\n" + "="*60)
    print("MULTIPROCESSING EXERCISE COMPLETED")
    print("="*60)
    print("Demonstrated:")
    print("1. Divided simulation by number of parameter sets [OK]")
    print("2. Used Queue to collect results [OK]")
    print("3. Measured speedup obtained [OK]")
    print("4. Documented performance and parallelism limits [OK]")
    print("5. Analyzed bottlenecks [OK]")
    print("="*60)


if __name__ == "__main__":
    mp.freeze_support()
    main()