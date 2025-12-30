#!/usr/bin/env python3
"""
Parallel parameter sweep using MPI (Message Passing Interface).
Exercise 3: Distributed version with MPI.
"""
import argparse
from pathlib import Path
import mpi4py
from mpi4py import MPI
import pandas as pd
import matplotlib.pyplot as plt
import time
import sys
import os
from typing import Dict, List, Tuple, Any, Optional
from collections import Counter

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
    parser = argparse.ArgumentParser(
        description='Run distributed parameter sweep using MPI.',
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
        default='mpi_results',
        help='Output directory for results'
    )
    parser.add_argument(
        '--workers',
        type=str,
        default='auto',
        help='Number of worker processes (ignored for MPI, determined by mpirun -n)'
    )
    parser.add_argument(
        '--plot',
        action='store_true',
        help='Generate plots after run'
    )
    
    return parser.parse_args()


class MPIMaster:
    """Master process that distributes work and collects results using MPI."""
    
    def __init__(self, comm: MPI.Comm, args):
        self.comm = comm
        self.args = args
        self.world_size = comm.Get_size()
        self.num_workers = self.world_size - 1
        
        # Create output directory
        self.output_dir = Path(args.out_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
    def load_parameters(self) -> pd.DataFrame:
        """Load simulation parameters from CSV file."""
        params_file = Path(self.args.params)
        if not params_file.exists():
            print(f"[ERROR] Parameters file '{self.args.params}' not found.")
            # Broadcast error to all processes
            for i in range(1, self.world_size):
                self.comm.send(None, dest=i, tag=0)
            sys.exit(1)
        
        try:
            params_df = pd.read_csv(params_file)
            print(f"[OK] Loaded {len(params_df)} parameter combinations from {self.args.params}")
            
            # Check required columns
            required_columns = {'init_mailly', 'init_moulin', 'steps', 'p1', 'p2', 'seed'}
            actual_columns = set(params_df.columns)
            missing_columns = required_columns - actual_columns
            
            if missing_columns:
                print(f"[ERROR] Missing required columns: {sorted(missing_columns)}")
                for i in range(1, self.world_size):
                    self.comm.send(None, dest=i, tag=0)
                sys.exit(1)
                
            return params_df
            
        except Exception as e:
            print(f"[ERROR] Reading parameters file: {e}")
            for i in range(1, self.world_size):
                self.comm.send(None, dest=i, tag=0)
            sys.exit(1)
    
    def run_sequential_comparison(self, params_df: pd.DataFrame) -> float:
        """Run sequential simulations for performance comparison."""
        print("\n" + "="*60)
        print("SEQUENTIAL EXECUTION FOR COMPARISON")
        print("="*60)
        
        print("Running sequential simulations...")
        start_time = time.time()
        
        for idx, row in params_df.iterrows():
            task_id = idx + 1
            
            if task_id % 10 == 0 or task_id == len(params_df):
                print(f"  Sequential: {task_id}/{len(params_df)}")
            
            try:
                run_simulation(
                    initial_mailly=int(row['init_mailly']),
                    initial_moulin=int(row['init_moulin']),
                    steps=int(row['steps']),
                    p1=float(row['p1']),
                    p2=float(row['p2']),
                    seed=int(row['seed'])
                )
            except Exception as e:
                print(f"  Error in sequential simulation {task_id}: {e}")
        
        sequential_time = time.time() - start_time
        print(f"Sequential execution time: {sequential_time:.2f} seconds")
        
        return sequential_time
    
    def distribute_tasks(self, params_df: pd.DataFrame) -> Tuple[List[Dict], float]:
        """Distribute tasks to workers and collect results."""
        print("\n" + "="*60)
        print(f"MPI DISTRIBUTED EXECUTION WITH {self.num_workers} WORKERS")
        print("="*60)
        
        start_time = time.time()
        
        # Prepare tasks with unique IDs
        tasks = []
        for idx, row in params_df.iterrows():
            task_id = idx + 1
            task = {
                'task_id': task_id,
                'init_mailly': int(row['init_mailly']),
                'init_moulin': int(row['init_moulin']),
                'steps': int(row['steps']),
                'p1': float(row['p1']),
                'p2': float(row['p2']),
                'seed': int(row['seed'])
            }
            tasks.append(task)
        
        print(f"[MASTER] Total tasks: {len(tasks)}")
        print(f"[MASTER] Workers available: {self.num_workers}")
        
        # Send initial tasks to workers
        active_workers = min(self.num_workers, len(tasks))
        for worker_rank in range(1, active_workers + 1):
            task = tasks.pop(0)
            self.comm.send(task, dest=worker_rank, tag=1)
            print(f"[MASTER] Sent task {task['task_id']} to worker {worker_rank}")
        
        # Collect results
        results = []
        completed = 0
        
        while completed < len(params_df):
            # Receive result from any worker
            status = MPI.Status()
            result = self.comm.recv(source=MPI.ANY_SOURCE, tag=2, status=status)
            worker_rank = status.Get_source()
            
            results.append(result)
            completed += 1
            
            # Show progress
            if completed % 20 == 0 or completed == len(params_df):
                print(f"[MASTER] Completed {completed}/{len(params_df)} simulations")
            
            # Send next task or termination signal
            if tasks:
                next_task = tasks.pop(0)
                self.comm.send(next_task, dest=worker_rank, tag=1)
            else:
                # Send termination signal
                self.comm.send(None, dest=worker_rank, tag=0)
        
        # Ensure all workers receive termination signal
        for worker_rank in range(1, self.world_size):
            try:
                self.comm.send(None, dest=worker_rank, tag=0)
            except:
                pass
        
        mpi_time = time.time() - start_time
        print(f"MPI execution time: {mpi_time:.2f} seconds")
        
        return results, mpi_time
    
    def analyze_performance(self, sequential_time: float, mpi_time: float, 
                           num_tasks: int) -> Dict[str, Any]:
        """Analyze distributed performance metrics."""
        analysis = {}
        
        # Calculate performance metrics
        speedup = sequential_time / mpi_time if mpi_time > 0 else 0
        efficiency = (speedup / self.num_workers) * 100 if self.num_workers > 0 else 0
        
        # Communication analysis
        ideal_time = sequential_time / self.num_workers if self.num_workers > 0 else 0
        overhead = mpi_time - ideal_time if ideal_time > 0 else 0
        overhead_percentage = (overhead / mpi_time) * 100 if mpi_time > 0 else 0
        
        # Scalability
        ideal_speedup = self.num_workers
        scalability = (speedup / ideal_speedup) * 100 if ideal_speedup > 0 else 0
        
        # Bottleneck analysis
        bottlenecks = []
        if speedup < 1:
            bottlenecks.append("MPI overhead exceeds parallel benefits")
        elif efficiency < 50:
            bottlenecks.append(f"Low parallel efficiency ({efficiency:.1f}%)")
        
        if overhead_percentage > 30:
            bottlenecks.append(f"High communication overhead ({overhead_percentage:.1f}%)")
        
        analysis.update({
            'sequential_time': sequential_time,
            'mpi_time': mpi_time,
            'speedup': speedup,
            'efficiency': efficiency,
            'num_workers': self.num_workers,
            'num_tasks': num_tasks,
            'overhead': overhead,
            'overhead_percentage': overhead_percentage,
            'scalability': scalability,
            'bottlenecks': bottlenecks,
        })
        
        return analysis
    
    def save_results(self, results: List[Dict], analysis: Dict[str, Any]):
        """Save simulation results and performance analysis."""
        # Save simulation metrics
        if results:
            results_df = pd.DataFrame(results)
            metrics_file = self.output_dir / 'metrics.csv'
            results_df.to_csv(metrics_file, index=False)
            print(f"[OK] Results saved to: {metrics_file}")
            
            # Save work distribution
            if 'worker_rank' in results_df.columns:
                distribution = results_df['worker_rank'].value_counts()
                dist_df = pd.DataFrame({
                    'worker_rank': distribution.index,
                    'tasks_completed': distribution.values,
                    'percentage': (distribution.values / len(results)) * 100
                })
                dist_file = self.output_dir / 'distribution.csv'
                dist_df.to_csv(dist_file, index=False)
                print(f"[OK] Work distribution saved to: {dist_file}")
        
        # Save performance analysis
        perf_df = pd.DataFrame([analysis])
        perf_file = self.output_dir / 'performance_analysis.csv'
        perf_df.to_csv(perf_file, index=False)
        print(f"[OK] Performance analysis saved to: {perf_file}")
    
    def generate_plots(self, results: List[Dict], analysis: Dict[str, Any]):
        """Generate performance and analysis plots."""
        plots_dir = self.output_dir / 'plots'
        plots_dir.mkdir(parents=True, exist_ok=True)
        
        # Plot 1: Performance comparison
        fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(14, 10))
        
        # Execution times
        labels = ['Sequential', f'MPI ({self.num_workers} workers)']
        times = [analysis['sequential_time'], analysis['mpi_time']]
        ax1.bar(labels, times, color=['blue', 'green'])
        ax1.set_ylabel('Execution Time (seconds)')
        ax1.set_title('Execution Time Comparison')
        ax1.grid(True, alpha=0.3, axis='y')
        
        for i, v in enumerate(times):
            ax1.text(i, v + 0.1, f'{v:.2f}s', ha='center')
        
        # Speedup
        ax2.bar(['Speedup'], [analysis['speedup']], color='orange')
        ax2.set_ylabel('Speedup (vs Sequential)')
        ax2.set_title(f'Speedup with {self.num_workers} Workers')
        ax2.grid(True, alpha=0.3, axis='y')
        ax2.axhline(y=self.num_workers, color='red', linestyle='--', 
                   alpha=0.5, label=f'Ideal ({self.num_workers}x)')
        ax2.text(0, analysis['speedup'] + 0.1, f'{analysis["speedup"]:.2f}x', ha='center')
        ax2.legend()
        
        # Efficiency
        ax3.bar(['Efficiency'], [analysis['efficiency']], color='purple')
        ax3.set_ylabel('Efficiency (%)')
        ax3.set_title('Parallel Efficiency')
        ax3.grid(True, alpha=0.3, axis='y')
        ax3.axhline(y=100, color='red', linestyle='--', alpha=0.5, label='Ideal')
        ax3.text(0, analysis['efficiency'] + 1, f'{analysis["efficiency"]:.1f}%', ha='center')
        ax3.set_ylim([0, max(analysis['efficiency'] * 1.2, 120)])
        ax3.legend()
        
        # Work distribution
        if results and 'worker_rank' in results[0]:
            worker_counts = Counter([r['worker_rank'] for r in results])
            workers = sorted(worker_counts.keys())
            counts = [worker_counts[w] for w in workers]
            
            ax4.bar([str(w) for w in workers], counts, color='skyblue')
            ax4.set_xlabel('Worker Rank')
            ax4.set_ylabel('Tasks Completed')
            ax4.set_title('Work Distribution Across MPI Workers')
            ax4.grid(True, alpha=0.3, axis='y')
        
        plt.tight_layout()
        plt.savefig(plots_dir / 'performance_comparison.png', dpi=150)
        plt.close()
        
        print(f"[OK] Plots saved to: {plots_dir}/")
    
    def run(self):
        """Execute the master process workflow."""
        print(f"[MASTER] Starting MPI master process")
        print(f"[MASTER] MPI World Size: {self.world_size}")
        print(f"[MASTER] Worker processes: {self.num_workers}")
        
        # Load parameters
        params_df = self.load_parameters()
        
        # Run sequential comparison (estimate if too many tasks)
        if len(params_df) <= 100:  # Only run sequential if manageable
            sequential_time = self.run_sequential_comparison(params_df)
        else:
            # Estimate sequential time
            print("\n[INFO] Too many tasks for full sequential comparison")
            print("[INFO] Using estimated sequential time")
            sequential_time = len(params_df) * 0.18  # Approx 0.18s per simulation
        
        # Run MPI distributed execution
        results, mpi_time = self.distribute_tasks(params_df)
        
        # Performance analysis
        print("\n" + "="*60)
        print("PERFORMANCE SUMMARY")
        print("="*60)
        
        analysis = self.analyze_performance(sequential_time, mpi_time, len(params_df))
        
        print(f"Sequential execution time: {analysis['sequential_time']:.2f} seconds")
        print(f"MPI execution time: {analysis['mpi_time']:.2f} seconds")
        print(f"Speedup: {analysis['speedup']:.2f}x")
        print(f"Efficiency: {analysis['efficiency']:.1f}%")
        print(f"Number of workers: {analysis['num_workers']}")
        print(f"Communication overhead: {analysis['overhead']:.2f}s ({analysis['overhead_percentage']:.1f}%)")
        
        if analysis['bottlenecks']:
            print("\nIdentified bottlenecks:")
            for i, bottleneck in enumerate(analysis['bottlenecks'], 1):
                print(f"  {i}. {bottleneck}")
        
        print("="*60)
        
        # Save results
        self.save_results(results, analysis)
        
        # Generate plots if requested
        if self.args.plot:
            self.generate_plots(results, analysis)
        
        # Final summary
        print("\n" + "="*60)
        print("MPI EXERCISE COMPLETED")
        print("="*60)
        print("Demonstrated:")
        print("1. Master-worker pattern implemented [OK]")
        print("2. Parameters distributed across MPI processes [OK]")
        print("3. Results collected and aggregated [OK]")
        print("4. Distributed performance documented [OK]")
        print("="*60)


class MPIWorker:
    """Worker process that receives tasks and runs simulations."""
    
    def __init__(self, comm: MPI.Comm, rank: int):
        self.comm = comm
        self.rank = rank
    
    def run(self):
        """Execute the worker process workflow."""
        print(f"[WORKER {self.rank}] Worker process started")
        
        while True:
            try:
                # Receive task from master
                task = self.comm.recv(source=0, tag=MPI.ANY_TAG)
                
                # Check for termination signal
                if task is None:
                    print(f"[WORKER {self.rank}] Received termination signal, exiting")
                    break
                
                # Run simulation
                try:
                    task_id = task['task_id']
                    print(f"[WORKER {self.rank}] Starting simulation {task_id}")
                    
                    metrics = run_simulation(
                        initial_mailly=task['init_mailly'],
                        initial_moulin=task['init_moulin'],
                        steps=task['steps'],
                        p1=task['p1'],
                        p2=task['p2'],
                        seed=task['seed']
                    )
                    
                    # Prepare result
                    result = {
                        'task_id': task_id,
                        'worker_rank': self.rank,
                        'init_mailly': task['init_mailly'],
                        'init_moulin': task['init_moulin'],
                        'steps': task['steps'],
                        'p1': task['p1'],
                        'p2': task['p2'],
                        'seed': task['seed'],
                        'final_mailly': metrics['mailly'][-1],
                        'final_moulin': metrics['moulin'][-1],
                        'final_imbalance': metrics['final_imbalance'],
                    }
                    
                    # Send result back to master
                    self.comm.send(result, dest=0, tag=2)
                    print(f"[WORKER {self.rank}] Completed simulation {task_id}")
                    
                except Exception as e:
                    print(f"[WORKER {self.rank}] Error in simulation: {e}")
                    error_result = {
                        'task_id': task.get('task_id', 0),
                        'worker_rank': self.rank,
                        'error': str(e)
                    }
                    self.comm.send(error_result, dest=0, tag=2)
                    
            except Exception as e:
                print(f"[WORKER {self.rank}] Communication error: {e}")
                break
        
        print(f"[WORKER {self.rank}] Worker process finished")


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
        - Use the mpi4py module for parallel processing
    """
    # Initialize MPI
    comm = MPI.COMM_WORLD
    rank = comm.Get_rank()
    
    # Only rank 0 parses arguments
    args = None
    if rank == 0:
        args = parse_args()
    
    # Broadcast arguments to all processes
    args = comm.bcast(args, root=0)
    
    # Run appropriate process
    if rank == 0:
        # Master process
        master = MPIMaster(comm, args)
        master.run()
    else:
        # Worker process
        worker = MPIWorker(comm, rank)
        worker.run()


if __name__ == "__main__":
    # Check if running with MPI
    comm = MPI.COMM_WORLD
    
    if comm.Get_size() < 2:
        print("[WARNING] Running MPI with only 1 process.")
        print("Usage: mpirun -n 4 python run_mpi.py --params params.csv --out-dir mpi_results")
        print("Running in sequential mode instead...")
        
        # Parse arguments and run sequentially
        args = parse_args()
        
        # Load parameters
        params_file = Path(args.params)
        if not params_file.exists():
            print(f"[ERROR] Parameters file '{args.params}' not found.")
            sys.exit(1)
        
        params_df = pd.read_csv(params_file)
        print(f"[OK] Loaded {len(params_df)} parameter combinations")
        
        # Run sequentially
        start_time = time.time()
        results = []
        
        for idx, row in params_df.iterrows():
            task_id = idx + 1
            
            if task_id % 10 == 0 or task_id == len(params_df):
                print(f"Sequential: {task_id}/{len(params_df)}")
            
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
                    'task_id': task_id,
                    'worker_rank': 0,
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
                print(f"Error in simulation {task_id}: {e}")
        
        exec_time = time.time() - start_time
        print(f"Sequential execution time: {exec_time:.2f} seconds")
        
        # Save results
        output_dir = Path(args.out_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        if results:
            results_df = pd.DataFrame(results)
            metrics_file = output_dir / 'metrics.csv'
            results_df.to_csv(metrics_file, index=False)
            print(f"[OK] Results saved to: {metrics_file}")
        
        print("\nNote: For MPI execution, use: mpirun -n 4 python run_mpi.py ...")
    else:
        main()