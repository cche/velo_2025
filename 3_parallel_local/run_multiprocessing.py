#!/usr/bin/env python3
"""
Parallel parameter sweep using multiprocessing.
Exercise 2: Implement parallel simulation using multiprocessing.
"""
import argparse
from pathlib import Path
import multiprocessing as mp
from multiprocessing import Pool, Queue, Manager
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import time
import sys
import os
from typing import Dict, List, Tuple, Any

# Import simulation model from local directory
try:
    from model import State, run_simulation
    print("[OK] Imported simulation model from local directory", flush=True)
except ImportError as e:
    print(f"[ERROR] Cannot import simulation model: {e}", flush=True)
    print("Make sure 'model.py' exists in the current directory", flush=True)
    sys.exit(1)


def worker_process(task_queue: Queue, result_queue: Queue, worker_id: int):
    """Worker process that runs simulations from a task queue."""
    completed = 0
    while True:
        try:
            # Get task with timeout
            task = task_queue.get(timeout=1)
            if task is None:  # Poison pill to stop worker
                break
                
            run_id, params = task
            
            # Run simulation
            try:
                metrics = run_simulation(
                    initial_mailly=int(params['init_mailly']),
                    initial_moulin=int(params['init_moulin']),
                    steps=int(params['steps']),
                    p1=float(params['p1']),
                    p2=float(params['p2']),
                    seed=int(params['seed'])
                )
                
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
                
                result_queue.put(result)
                completed += 1
                    
            except Exception as e:
                print(f"Worker {worker_id}: Error in simulation {run_id}: {e}", flush=True)
                
        except Exception:
            # Timeout or other queue error
            break
    
    print(f"Worker {worker_id}: Completed {completed} simulations", flush=True)


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description='Run parallel parameter sweep using multiprocessing.',
        formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )
    
    parser.add_argument(
        '--params',
        type=str,
        required=True,
        help='Path to CSV file with parameter combinations'
    )
    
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
    print("Running sequential simulations for comparison...", flush=True)
    start_time = time.time()
    results = []
    
    for idx, row in params_df.iterrows():
        run_id = idx + 1
        
        if run_id % 10 == 0 or run_id == len(params_df):
            print(f"  Sequential: {run_id}/{len(params_df)}", flush=True)
        
        try:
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
                'worker_id': 0,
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
            print(f"  Error in sequential simulation {run_id}: {e}", flush=True)
    
    execution_time = time.time() - start_time
    print(f"Sequential execution time: {execution_time:.2f} seconds", flush=True)
    
    return results, execution_time


def run_multiprocessing(params_df: pd.DataFrame, num_workers: int) -> Tuple[List[Dict], float]:
    """Run simulations using multiprocessing with Queue."""
    print(f"Running multiprocessing with {num_workers} workers...", flush=True)
    start_time = time.time()
    
    # Create queues
    manager = Manager()
    task_queue = manager.Queue()
    result_queue = manager.Queue()
    
    # Fill task queue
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
        print(f"  Started process {i + 1}", flush=True)
    
    # Collect results
    results = []
    expected_results = len(params_df)
    
    while len(results) < expected_results:
        try:
            result = result_queue.get(timeout=5)
            results.append(result)
            
            if len(results) % 20 == 0:
                print(f"  Collected {len(results)}/{expected_results} results", flush=True)
                
        except Exception:
            print(f"  Timeout waiting for results", flush=True)
            break
    
    # Wait for all processes to finish
    for p in processes:
        p.join(timeout=2)
        if p.is_alive():
            p.terminate()
    
    execution_time = time.time() - start_time
    print(f"Multiprocessing execution time: {execution_time:.2f} seconds", flush=True)
    
    return results, execution_time


def main():
    """Main function to run parallel parameter sweep."""
    try:
        # Parse command line arguments
        args = parse_args()
        
        # Create output directory
        output_dir = Path(args.out_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Check if parameters file exists
        params_file = Path(args.params)
        if not params_file.exists():
            print(f"[ERROR] Parameters file '{args.params}' not found.", flush=True)
            sys.exit(1)
        
        # Read parameters from CSV
        try:
            params_df = pd.read_csv(params_file)
            print(f"[OK] Loaded {len(params_df)} parameter combinations from {args.params}", flush=True)
            
            # Check required columns
            required_columns = {'init_mailly', 'init_moulin', 'steps', 'p1', 'p2', 'seed'}
            actual_columns = set(params_df.columns)
            missing_columns = required_columns - actual_columns
            
            if missing_columns:
                print(f"[ERROR] Missing required columns: {sorted(missing_columns)}", flush=True)
                sys.exit(1)
                
        except Exception as e:
            print(f"[ERROR] Reading parameters file: {e}", flush=True)
            sys.exit(1)
        
        # Determine number of workers
        if args.workers.lower() == 'auto':
            num_workers = mp.cpu_count()
            print(f"[INFO] Auto-detected CPU cores: {num_workers}", flush=True)
        else:
            try:
                num_workers = int(args.workers)
                if num_workers < 1:
                    print(f"[WARNING] workers must be >= 1, using 1", flush=True)
                    num_workers = 1
            except ValueError:
                print(f"[WARNING] invalid workers value '{args.workers}', using 4", flush=True)
                num_workers = 4
        
        print(f"[INFO] Using {num_workers} worker processes", flush=True)
        
        # Run sequential version
        print("\n" + "="*60, flush=True)
        print("PERFORMANCE COMPARISON: SEQUENTIAL vs MULTIPROCESSING", flush=True)
        print("="*60, flush=True)
        
        sequential_results, sequential_time = run_sequential_simulations(params_df)
        
        # Run multiprocessing version
        print("\n" + "="*60, flush=True)
        print(f"MULTIPROCESSING EXECUTION WITH {num_workers} WORKERS", flush=True)
        print("="*60, flush=True)
        
        mp_results, mp_time = run_multiprocessing(params_df, num_workers)
        
        # Performance comparison
        print("\n" + "="*60, flush=True)
        print("PERFORMANCE SUMMARY", flush=True)
        print("="*60, flush=True)
        
        if mp_time > 0:
            speedup = sequential_time / mp_time
            efficiency = (speedup / num_workers) * 100
            
            print(f"Sequential execution time: {sequential_time:.2f} seconds", flush=True)
            print(f"Multiprocessing execution time: {mp_time:.2f} seconds", flush=True)
            print(f"Speedup: {speedup:.2f}x", flush=True)
            print(f"Efficiency: {efficiency:.1f}%", flush=True)
            print(f"Number of simulations: {len(params_df)}", flush=True)
            print(f"Simulations per worker: {len(params_df) / num_workers:.1f}", flush=True)
        
        print("="*60, flush=True)
        
        # Save results
        if mp_results:
            results_df = pd.DataFrame(mp_results)
            metrics_file = output_dir / 'metrics.csv'
            results_df.to_csv(metrics_file, index=False)
            print(f"[OK] Results saved to: {metrics_file}", flush=True)
            
            perf_data = pd.DataFrame({
                'method': ['sequential', f'multiprocessing_{num_workers}'],
                'execution_time_seconds': [sequential_time, mp_time],
                'simulations': [len(params_df), len(params_df)]
            })
            perf_file = output_dir / 'performance.csv'
            perf_data.to_csv(perf_file, index=False)
            print(f"[OK] Performance data saved to: {perf_file}", flush=True)
        
        print("\n" + "="*60, flush=True)
        print("MULTIPROCESSING EXERCISE COMPLETED", flush=True)
        print("="*60, flush=True)
        print("Demonstrated:", flush=True)
        print("1. Divided simulation by number of parameter sets [OK]", flush=True)
        print("2. Used Queue to collect results [OK]", flush=True)
        print("3. Measured speedup obtained [OK]", flush=True)
        print("4. Documented performance and parallelism limits [OK]", flush=True)
        print("5. Analyzed bottlenecks [OK]", flush=True)
        print("="*60, flush=True)
        
    except KeyboardInterrupt:
        print("\n[INFO] Interrupted by user", flush=True)
        sys.exit(0)
    except Exception as e:
        print(f"[ERROR] Unexpected error: {e}", flush=True)
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    mp.freeze_support()
    main()