#!/usr/bin/env python3
"""
Serial parameter sweep for bike-sharing system.
Gère les fichiers CSV avec différentes colonnes dans n'importe quel ordre.
"""
import argparse
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import sys
from typing import Dict, Any, List

from model import run_simulation


def parse_args():
    """Parse command line arguments for serial parameter sweep."""
    parser = argparse.ArgumentParser(
        description='Run serial parameter sweep for bike-sharing system.',
        formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )
    
    # Required arguments
    parser.add_argument(
        '--params',
        type=str,
        required=True,
        help='Path to CSV file with parameter combinations'
    )
    parser.add_argument(
        '--out-dir',
        type=str,
        default='results',
        help='Output directory for results'
    )
    
    # Optional arguments
    parser.add_argument(
        '--plot',
        action='store_true',
        help='Generate metrics_3plot.png showing mailly, moulin and balance for each simulation'
    )
    
    return parser.parse_args()


def create_example_params_file(output_path: str) -> None:
    """Create an example parameters CSV file."""
    example_data = {
        'init_mailly': [10, 15, 10, 20, 15],
        'init_moulin': [5, 5, 10, 10, 10],
        'steps': [100, 100, 100, 100, 100],  # Reduced for faster testing
        'p1': [0.3, 0.4, 0.5, 0.3, 0.45],
        'p2': [0.3, 0.3, 0.4, 0.4, 0.5],
        'seed': [42, 123, 456, 789, 999]
    }
    
    df = pd.DataFrame(example_data)
    df.to_csv(output_path, index=False)
    print(f"Created example parameters file: {output_path}")
    print("Columns required: init_mailly, init_moulin, steps, p1, p2, seed")


def validate_and_convert_params(row: pd.Series) -> Dict[str, Any]:
    """Validate and convert parameters to correct types."""
    # Convert to appropriate types
    params = {}
    
    try:
        # Required parameters with type conversion
        params['init_mailly'] = int(float(row['init_mailly'])) if pd.notna(row['init_mailly']) else 10
        params['init_moulin'] = int(float(row['init_moulin'])) if pd.notna(row['init_moulin']) else 5
        params['steps'] = int(float(row['steps'])) if pd.notna(row['steps']) else 1000
        params['p1'] = float(row['p1']) if pd.notna(row['p1']) else 0.5
        params['p2'] = float(row['p2']) if pd.notna(row['p2']) else 0.5
        params['seed'] = int(float(row['seed'])) if pd.notna(row['seed']) else 42
        
        # Validation
        if not 0 <= params['p1'] <= 1:
            raise ValueError(f"p1 must be between 0 and 1, got {params['p1']}")
        if not 0 <= params['p2'] <= 1:
            raise ValueError(f"p2 must be between 0 and 1, got {params['p2']}")
        if params['init_mailly'] < 0 or params['init_moulin'] < 0:
            raise ValueError("Initial bike counts must be non-negative")
        
        return params
        
    except (ValueError, TypeError) as e:
        raise ValueError(f"Parameter conversion error: {e}")


def run_single_simulation(params: Dict[str, Any], run_id: int) -> Dict[str, Any]:
    """Run a single simulation with given parameters."""
    try:
        # Run simulation
        metrics = run_simulation(
            initial_mailly=params['init_mailly'],
            initial_moulin=params['init_moulin'],
            steps=params['steps'],
            p1=params['p1'],
            p2=params['p2'],
            seed=params['seed']
        )
        
        # Calculate summary statistics
        result = {
            'run_id': run_id,
            'init_mailly': params['init_mailly'],
            'init_moulin': params['init_moulin'],
            'steps': params['steps'],
            'p1': params['p1'],
            'p2': params['p2'],
            'seed': params['seed'],
            
            # Final values
            'final_mailly': metrics['mailly'][-1],
            'final_moulin': metrics['moulin'][-1],
            'final_imbalance': metrics['imbalance'][-1],
            
            # Unmet demand
            'total_unmet_mailly': metrics['unmet_mailly'][-1],
            'total_unmet_moulin': metrics['unmet_moulin'][-1],
            'total_unmet': metrics['unmet_mailly'][-1] + metrics['unmet_moulin'][-1],
            
            # Averages
            'avg_mailly': float(np.mean(metrics['mailly'])),
            'avg_moulin': float(np.mean(metrics['moulin'])),
            'avg_imbalance': float(np.mean(metrics['imbalance'])),
            
            # Standard deviations
            'std_mailly': float(np.std(metrics['mailly'])),
            'std_moulin': float(np.std(metrics['moulin'])),
            'std_imbalance': float(np.std(metrics['imbalance'])),
            
            # Min/Max
            'min_mailly': int(np.min(metrics['mailly'])),
            'min_moulin': int(np.min(metrics['moulin'])),
            'max_mailly': int(np.max(metrics['mailly'])),
            'max_moulin': int(np.max(metrics['moulin'])),
            
            # Keep timeseries for plotting
            'timeseries': metrics
        }
        
        return result
        
    except Exception as e:
        print(f"Error in simulation {run_id}: {e}")
        return None


def generate_metrics_plot(all_results: List[Dict[str, Any]], output_path: Path) -> None:
    """Generate metrics_3plot.png showing mailly, moulin and balance for each simulation."""
    if not all_results:
        print("No results to plot")
        return
    
    plt.figure(figsize=(15, 10))
    
    # Create subplots
    fig, axes = plt.subplots(3, 1, figsize=(15, 12), sharex=True)
    
    # Define colors for different simulations
    colors = plt.cm.Set3(np.linspace(0, 1, len(all_results)))
    
    # Plot each simulation
    for i, result in enumerate(all_results):
        color = colors[i % len(colors)]
        label = f"Run {result['run_id']}"
        
        time_steps = list(range(len(result['timeseries']['mailly'])))
        
        # Plot Mailly
        axes[0].plot(time_steps, result['timeseries']['mailly'], 
                    color=color, alpha=0.7, linewidth=1.5, label=label)
        
        # Plot Moulin
        axes[1].plot(time_steps, result['timeseries']['moulin'],
                    color=color, alpha=0.7, linewidth=1.5, label=label)
        
        # Plot Imbalance
        axes[2].plot(time_steps, result['timeseries']['imbalance'],
                    color=color, alpha=0.7, linewidth=1.5, label=label)
    
    # Configure Mailly plot
    axes[0].set_ylabel('Mailly Bikes', fontsize=12)
    axes[0].set_title('Mailly Station - Bikes over Time', fontsize=14)
    axes[0].grid(True, alpha=0.3, linestyle='--')
    axes[0].legend(loc='upper right', fontsize=8, ncol=2)
    
    # Configure Moulin plot
    axes[1].set_ylabel('Moulin Bikes', fontsize=12)
    axes[1].set_title('Moulin Station - Bikes over Time', fontsize=14)
    axes[1].grid(True, alpha=0.3, linestyle='--')
    
    # Configure Imbalance plot
    axes[2].set_xlabel('Time Step', fontsize=12)
    axes[2].set_ylabel('Imbalance (Mailly - Moulin)', fontsize=12)
    axes[2].set_title('Station Imbalance over Time', fontsize=14)
    axes[2].grid(True, alpha=0.3, linestyle='--')
    axes[2].axhline(y=0, color='black', linestyle='-', alpha=0.3, linewidth=0.5)
    
    # Add overall title
    plt.suptitle('Parameter Sweep Results - All Simulations', fontsize=16, y=1.02)
    
    # Adjust layout and save
    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    
    print(f"[OK] Plot saved to: {output_path}")


def main():
    """Main function to run serial parameter sweep."""
    args = parse_args()
    
    # Create output directory
    output_dir = Path(args.out_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Check if parameters file exists
    params_file = Path(args.params)
    if not params_file.exists():
        print(f"Error: Parameters file '{args.params}' not found.")
        print("Creating example parameters file...")
        create_example_params_file('example_params.csv')
        print("\nExample file created. Run with:")
        print(f"  python run_serial.py --params example_params.csv --out-dir results")
        sys.exit(1)
    
    # Read parameters from CSV
    try:
        params_df = pd.read_csv(params_file)
        print(f"Loaded {len(params_df)} parameter combinations from {args.params}")
        print(f"Columns found: {list(params_df.columns)}")
        
        # Check required columns (accept any order)
        required_columns = {'init_mailly', 'init_moulin', 'steps', 'p1', 'p2', 'seed'}
        actual_columns = set(params_df.columns)
        missing_columns = required_columns - actual_columns
        
        if missing_columns:
            print(f"Error: Missing required columns in {args.params}:")
            print(f"  Missing: {sorted(missing_columns)}")
            print(f"  Required: {sorted(required_columns)}")
            print(f"  Found: {sorted(actual_columns)}")
            sys.exit(1)
            
    except Exception as e:
        print(f"Error reading parameters file: {e}")
        sys.exit(1)
    
    # Run simulations
    print(f"\nRunning {len(params_df)} simulations serially...")
    all_results = []
    
    for idx, row in params_df.iterrows():
        run_id = idx + 1
        
        try:
            # Validate and convert parameters
            params = validate_and_convert_params(row)
            
            # Show progress
            print(f"  Simulation {run_id}/{len(params_df)}: ", end="")
            print(f"Mailly={params['init_mailly']}, Moulin={params['init_moulin']}, ", end="")
            print(f"p1={params['p1']:.2f}, p2={params['p2']:.2f}, steps={params['steps']}, seed={params['seed']}")
            
            # Run simulation
            result = run_single_simulation(params, run_id)
            
            if result:
                all_results.append(result)
                print(f"    [OK] Completed: Final imbalance = {result['final_imbalance']}")
            else:
                print(f"    [FAILED]")
                
        except ValueError as e:
            print(f"  Simulation {run_id}/{len(params_df)}: Invalid parameters - {e}")
        except Exception as e:
            print(f"  Simulation {run_id}/{len(params_df)}: Unexpected error - {e}")
    
    print(f"\nCompleted {len(all_results)}/{len(params_df)} simulations successfully.")
    
    # Save metrics.csv if we have results
    if all_results:
        # Create summary DataFrame (excluding timeseries data)
        summary_data = []
        for result in all_results:
            # Create a copy without timeseries
            summary_row = {k: v for k, v in result.items() if k != 'timeseries'}
            summary_data.append(summary_row)
        
        summary_df = pd.DataFrame(summary_data)
        
        # Save metrics.csv
        metrics_file = output_dir / 'metrics.csv'
        summary_df.to_csv(metrics_file, index=False)
        print(f"[OK] metrics.csv saved to: {metrics_file}")
        
        # Generate plot if requested
        if args.plot:
            plot_file = output_dir / 'metrics_3plot.png'
            generate_metrics_plot(all_results, plot_file)
        
        # Print summary statistics
        print("\n" + "="*60)
        print("SUMMARY STATISTICS")
        print("="*60)
        
        # Calculate overall statistics
        imbalances = [r['final_imbalance'] for r in all_results]
        unmet_total = [r['total_unmet'] for r in all_results]
        
        print(f"Total simulations: {len(all_results)}")
        print(f"\nFinal Imbalance:")
        print(f"  Average: {np.mean(imbalances):.2f}")
        print(f"  Std Dev: {np.std(imbalances):.2f}")
        print(f"  Range: [{np.min(imbalances):.0f}, {np.max(imbalances):.0f}]")
        
        print(f"\nTotal Unmet Demand:")
        print(f"  Average: {np.mean(unmet_total):.2f}")
        print(f"  Std Dev: {np.std(unmet_total):.2f}")
        print(f"  Range: [{np.min(unmet_total):.0f}, {np.max(unmet_total):.0f}]")
        
        # Find best and worst configurations
        if imbalances:
            # Best: closest to 0 imbalance
            best_idx = np.argmin(np.abs(imbalances))
            worst_idx = np.argmax(np.abs(imbalances))
            
            print(f"\nBest Configuration (closest to balance):")
            print(f"  Run ID: {all_results[best_idx]['run_id']}")
            print(f"  Parameters: Mailly={all_results[best_idx]['init_mailly']}, "
                  f"Moulin={all_results[best_idx]['init_moulin']}, "
                  f"p1={all_results[best_idx]['p1']:.2f}, p2={all_results[best_idx]['p2']:.2f}")
            print(f"  Final imbalance: {all_results[best_idx]['final_imbalance']}")
            
            print(f"\nWorst Configuration (most imbalanced):")
            print(f"  Run ID: {all_results[worst_idx]['run_id']}")
            print(f"  Parameters: Mailly={all_results[worst_idx]['init_mailly']}, "
                  f"Moulin={all_results[worst_idx]['init_moulin']}, "
                  f"p1={all_results[worst_idx]['p1']:.2f}, p2={all_results[worst_idx]['p2']:.2f}")
            print(f"  Final imbalance: {all_results[worst_idx]['final_imbalance']}")
        
        print("="*60)
        
    else:
        print("\nNo simulations completed successfully.")


if __name__ == "__main__":
    main()