
#!/usr/bin/env python3
import argparse
import json
import sys
from pathlib import Path
from typing import Dict, Any
import pandas as pd
import matplotlib.pyplot as plt

from model import State, run_simulation


def parse_args():
    """Parse command line arguments for single simulation run.
    
    Returns:
        Parsed arguments containing:
        - steps: Number of simulation steps
        - p1: Probability of movement from Mailly to Moulin
        - p2: Probability of movement from Moulin to Mailly
        - init_mailly: Initial bikes at Mailly station
        - init_moulin: Initial bikes at Moulin station
        - seed: Random seed (default: 0)
        - out_csv: Output CSV file path
        - plot: Boolean flag to generate plots
    
    Note:
        Use argparse.ArgumentParser to define all required and optional arguments
    """
    parser = argparse.ArgumentParser(
        description='Run a single bike-sharing system simulation between two stations.',
        formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )
    
    # Required simulation parameters
    parser.add_argument(
        '--steps', '-s',
        type=int,
        required=True,
        help='Number of simulation steps to run'
    )
    parser.add_argument(
        '--p1',
        type=float,
        required=True,
        help='Probability of movement from Mailly to Moulin (0 to 1)'
    )
    parser.add_argument(
        '--p2',
        type=float,
        required=True,
        help='Probability of movement from Moulin to Mailly (0 to 1)'
    )
    
    # Optional simulation parameters
    parser.add_argument(
        '--init-mailly',
        type=int,
        default=10,
        help='Initial number of bikes at Mailly station'
    )
    parser.add_argument(
        '--init-moulin',
        type=int,
        default=5,
        help='Initial number of bikes at Moulin station'
    )
    parser.add_argument(
        '--seed',
        type=int,
        default=0,
        help='Random seed for reproducibility'
    )
    
    # Output options
    parser.add_argument(
        '--out-csv',
        type=str,
        default='results.csv',
        help='Output CSV file path for time series data'
    )
    parser.add_argument(
        '--out-metrics',
        type=str,
        default='metrics.csv',
        help='Output file path for simulation metrics'
    )
    parser.add_argument(
        '--plot',
        action='store_true',
        help='Generate and save plots'
    )
    parser.add_argument(
        '--plot-file',
        type=str,
        default='mailly.png',
        help='Output file path for plot'
    )
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Print detailed simulation information'
    )
    
    return parser.parse_args()


def save_metrics(metrics: Dict[str, Any], output_path: str) -> None:
    """Save metrics to a file.
    
    Args:
        metrics: Dictionary containing simulation metrics
        output_path: Path to save the metrics file
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Convert metrics to DataFrame for easy CSV export
    metrics_df = pd.DataFrame([metrics])
    
    # Save as CSV
    if output_path.suffix.lower() == '.csv':
        metrics_df.to_csv(output_path, index=False)
    # Save as JSON for structured data
    elif output_path.suffix.lower() == '.json':
        with open(output_path, 'w') as f:
            json.dump(metrics, f, indent=2)
    # Default to CSV
    else:
        metrics_df.to_csv(output_path.with_suffix('.csv'), index=False)


def generate_plot(df: pd.DataFrame, output_path: str, metrics: Dict[str, Any]) -> None:
    """Generate and save a plot of bike counts over time.
    
    Args:
        df: DataFrame with time series data (columns: time, mailly, moulin)
        output_path: Path to save the plot
        metrics: Dictionary containing simulation metrics for plot title
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    plt.figure(figsize=(12, 8))
    
    # Plot bike counts
    plt.plot(df['time'], df['mailly'], label='Mailly', linewidth=2, color='blue')
    plt.plot(df['time'], df['moulin'], label='Moulin', linewidth=2, color='red')
    
    # Add horizontal lines for initial values
    plt.axhline(y=metrics['initial_mailly'], color='blue', linestyle='--', alpha=0.5, label='Initial Mailly')
    plt.axhline(y=metrics['initial_moulin'], color='red', linestyle='--', alpha=0.5, label='Initial Moulin')
    
    # Add horizontal line at 0 to highlight empty stations
    plt.axhline(y=0, color='black', linestyle='-', alpha=0.3)
    
    # Customize plot
    plt.xlabel('Time Step', fontsize=12)
    plt.ylabel('Number of Bikes', fontsize=12)
    plt.title(
        f'Bike Sharing System Simulation\n'
        f'Mailly→Moulin: p={metrics["p1"]}, Moulin→Mailly: p={metrics["p2"]}\n'
        f'Steps: {metrics["steps"]}, Seed: {metrics["seed"]}',
        fontsize=14
    )
    plt.legend(fontsize=11)
    plt.grid(True, alpha=0.3)
    
    # Add text box with key metrics
    text_str = (
        f'Initial: Mailly={metrics["initial_mailly"]}, Moulin={metrics["initial_moulin"]}\n'
        f'Final: Mailly={metrics["mailly"]}, Moulin={metrics["moulin"]}\n'
        f'Unmet: Mailly={metrics["unmet_mailly"]}, Moulin={metrics["unmet_moulin"]}\n'
        f'Imbalance: {metrics["final_imbalance"]}'
    )
    plt.text(
        0.02, 0.98, text_str,
        transform=plt.gca().transAxes,
        fontsize=10,
        verticalalignment='top',
        bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8)
    )
    
    # Save plot
    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    
    print(f"Plot saved to: {output_path}")


def print_simulation_summary(metrics: Dict[str, Any]) -> None:
    """Print a summary of the simulation results.
    
    Args:
        metrics: Dictionary containing simulation metrics
    """
    print("\n" + "="*60)
    print("SIMULATION SUMMARY")
    print("="*60)
    print(f"Parameters:")
    print(f"  Steps: {metrics['steps']}")
    print(f"  p1 (Mailly→Moulin): {metrics['p1']}")
    print(f"  p2 (Moulin→Mailly): {metrics['p2']}")
    print(f"  Initial bikes - Mailly: {metrics['initial_mailly']}, Moulin: {metrics['initial_moulin']}")
    print(f"  Random seed: {metrics['seed']}")
    print(f"\nResults:")
    print(f"  Final bikes - Mailly: {metrics['mailly']}, Moulin: {metrics['moulin']}")
    print(f"  Unmet demand - Mailly: {metrics['unmet_mailly']}, Moulin: {metrics['unmet_moulin']}")
    print(f"  Final imbalance (Mailly - Moulin): {metrics['final_imbalance']}")
    
    # Calculate some additional statistics
    total_unmet = metrics['unmet_mailly'] + metrics['unmet_moulin']
    unmet_percentage = (total_unmet / metrics['steps']) * 100 if metrics['steps'] > 0 else 0
    print(f"  Total unmet demand: {total_unmet} ({unmet_percentage:.2f}% of steps)")
    print("="*60)


def main():
    """Main function to run a single bike-sharing simulation.
    
    This function should:
    1. Parse command line arguments
    2. Run the simulation with specified parameters
    3. Save results to CSV files (timeseries and metrics)
    4. Optionally generate and save plots
    
    Output files:
    - Timeseries data: CSV with time, mailly, moulin columns
    - Metrics data: CSV with key-value pairs of simulation metrics
    - Optional plot: PNG showing bike counts over time for both stations
    
    Note:
        Create output directories if they don't exist
        Save metrics as tab-separated key-value pairs
    """
    # Parse command line arguments
    args = parse_args()
    
    try:
        # Run simulation
        print(f"Starting simulation with {args.steps} steps...")
        df, metrics = run_simulation(
            initial_mailly=args.init_mailly,
            initial_moulin=args.init_moulin,
            steps=args.steps,
            p1=args.p1,
            p2=args.p2,
            seed=args.seed
        )
        
        # Create output directories if they don't exist
        out_csv_path = Path(args.out_csv)
        out_csv_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Save time series data
        df.to_csv(out_csv_path, index=False)
        print(f"Time series data saved to: {out_csv_path}")
        
        # Save metrics
        save_metrics(metrics, args.out_metrics)
        print(f"Metrics saved to: {args.out_metrics}")
        
        # Generate and save plot if requested
        if args.plot:
            generate_plot(df, args.plot_file, metrics)
        
        # Print summary if verbose
        if args.verbose:
            print_simulation_summary(metrics)
        
        # Always print a brief summary
        print(f"\nSimulation completed successfully!")
        print(f"Final: Mailly={metrics['mailly']}, Moulin={metrics['moulin']}")
        print(f"Unmet demand: Mailly={metrics['unmet_mailly']}, Moulin={metrics['unmet_moulin']}")
        
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Unexpected error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()





# #!/usr/bin/env python3
# """
# Single simulation runner for bike-sharing system.
# Generates 6 separate plots for better readability.
# """
# import argparse
# import sys
# from pathlib import Path
# from typing import Dict, Any
# import pandas as pd
# import numpy as np
# import matplotlib.pyplot as plt

# from model import run_simulation


# def parse_args():
#     """Parse command line arguments for single simulation run."""
#     parser = argparse.ArgumentParser(
#         description='Run a single bike-sharing system simulation between two stations.',
#         formatter_class=argparse.ArgumentDefaultsHelpFormatter
#     )
    
#     # Required simulation parameters
#     parser.add_argument(
#         '--steps', '-s',
#         type=int,
#         required=True,
#         help='Number of simulation steps to run'
#     )
#     parser.add_argument(
#         '--p1',
#         type=float,
#         required=True,
#         help='Probability of movement from Mailly to Moulin (0 to 1)'
#     )
#     parser.add_argument(
#         '--p2',
#         type=float,
#         required=True,
#         help='Probability of movement from Moulin to Mailly (0 to 1)'
#     )
    
#     # Optional simulation parameters
#     parser.add_argument(
#         '--init-mailly',
#         type=int,
#         default=10,
#         help='Initial number of bikes at Mailly station'
#     )
#     parser.add_argument(
#         '--init-moulin',
#         type=int,
#         default=5,
#         help='Initial number of bikes at Moulin station'
#     )
#     parser.add_argument(
#         '--seed',
#         type=int,
#         default=0,
#         help='Random seed for reproducibility'
#     )
    
#     # Output options
#     parser.add_argument(
#         '--out-csv',
#         type=str,
#         default='results.csv',
#         help='Output CSV file path for time series data'
#     )
    
#     # Plot options
#     parser.add_argument(
#         '--plot',
#         action='store_true',
#         help='Generate and save plots'
#     )
#     parser.add_argument(
#         '--multi-plot',
#         action='store_true',
#         help='Generate 6 separate plots for better readability'
#     )
#     parser.add_argument(
#         '--plot-file',
#         type=str,
#         default='mailly.png',
#         help='Output file path for main plot (if not using multi-plot)'
#     )
#     parser.add_argument(
#         '--plots-dir',
#         type=str,
#         default='plots',
#         help='Directory to save multiple plots (if using multi-plot)'
#     )
    
#     # Additional options
#     parser.add_argument(
#         '--verbose', '-v',
#         action='store_true',
#         help='Print detailed simulation information'
#     )
    
#     return parser.parse_args()


# def save_metrics(metrics: Dict[str, Any], output_path: str) -> None:
#     """Save metrics to a CSV file."""
#     output_path = Path(output_path)
#     output_path.parent.mkdir(parents=True, exist_ok=True)
    
#     # Save as CSV
#     metrics_df = pd.DataFrame([metrics])
#     metrics_df.to_csv(output_path, index=False)


# def create_single_plot(df: pd.DataFrame, output_path: str, metrics: Dict[str, Any]) -> None:
#     """Create a single combined plot (original style)."""
#     plt.figure(figsize=(12, 8))
    
#     plt.plot(df['time'], df['mailly'], label='Mailly', linewidth=2, color='blue')
#     plt.plot(df['time'], df['moulin'], label='Moulin', linewidth=2, color='red')
    
#     plt.axhline(y=metrics['initial_mailly'], color='blue', linestyle='--', alpha=0.5, label='Initial Mailly')
#     plt.axhline(y=metrics['initial_moulin'], color='red', linestyle='--', alpha=0.5, label='Initial Moulin')
#     plt.axhline(y=0, color='black', linestyle='-', alpha=0.3)
    
#     plt.xlabel('Time Step', fontsize=12)
#     plt.ylabel('Number of Bikes', fontsize=12)
#     plt.title(
#         f'Bike Sharing System Simulation\n'
#         f'Mailly→Moulin: p={metrics["p1"]:.2f}, Moulin→Mailly: p={metrics["p2"]:.2f}\n'
#         f'Steps: {metrics["steps"]}, Seed: {metrics["seed"]}',
#         fontsize=14
#     )
#     plt.legend(fontsize=11)
#     plt.grid(True, alpha=0.3)
    
#     # Add statistics box
#     text_str = (
#         f'Initial: Mailly={metrics["initial_mailly"]}, Moulin={metrics["initial_moulin"]}\n'
#         f'Final: Mailly={metrics["mailly"]}, Moulin={metrics["moulin"]}\n'
#         f'Unmet: Mailly={metrics["unmet_mailly"]}, Moulin={metrics["unmet_moulin"]}\n'
#         f'Imbalance: {metrics["final_imbalance"]}'
#     )
#     plt.text(
#         0.02, 0.98, text_str,
#         transform=plt.gca().transAxes,
#         fontsize=10,
#         verticalalignment='top',
#         bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8)
#     )
    
#     plt.tight_layout()
#     plt.savefig(output_path, dpi=150, bbox_inches='tight')
#     plt.close()


# def create_combined_plot(df: pd.DataFrame, output_path: str, metrics: Dict[str, Any]) -> None:
#     """Create combined plot (both stations)."""
#     plt.figure(figsize=(14, 8))
    
#     plt.plot(df['time'], df['mailly'], label='Mailly', linewidth=2.5, color='blue', alpha=0.8)
#     plt.plot(df['time'], df['moulin'], label='Moulin', linewidth=2.5, color='red', alpha=0.8)
    
#     plt.axhline(y=metrics['initial_mailly'], color='blue', linestyle='--', alpha=0.5, linewidth=1.5)
#     plt.axhline(y=metrics['initial_moulin'], color='red', linestyle='--', alpha=0.5, linewidth=1.5)
#     plt.axhline(y=0, color='black', linestyle='-', alpha=0.3, linewidth=0.5)
    
#     plt.xlabel('Time Step', fontsize=13)
#     plt.ylabel('Number of Bikes', fontsize=13)
#     plt.title(
#         f'Bike Sharing System - Combined View\n'
#         f'p(Mailly→Moulin) = {metrics["p1"]:.2f}, p(Moulin→Mailly) = {metrics["p2"]:.2f}',
#         fontsize=15, fontweight='bold'
#     )
#     plt.legend(fontsize=12, loc='upper right')
#     plt.grid(True, alpha=0.3)
    
#     # Set y-axis limits
#     all_values = np.concatenate([df['mailly'].values, df['moulin'].values])
#     y_min = max(0, np.min(all_values) - 1)
#     y_max = np.max(all_values) + 2
#     plt.ylim(y_min, y_max)
    
#     plt.tight_layout()
#     plt.savefig(output_path, dpi=150, bbox_inches='tight')
#     plt.close()


# def create_separate_plot(df: pd.DataFrame, output_path: str, metrics: Dict[str, Any]) -> None:
#     """Create separate subplots for each station."""
#     fig, axes = plt.subplots(2, 1, figsize=(14, 10), sharex=True)
    
#     # Mailly station
#     axes[0].plot(df['time'], df['mailly'], linewidth=2, color='blue')
#     axes[0].axhline(y=metrics['initial_mailly'], color='blue', linestyle='--', alpha=0.5, label='Initial')
#     axes[0].axhline(y=0, color='black', linestyle='-', alpha=0.2)
#     axes[0].fill_between(df['time'], df['mailly'], alpha=0.3, color='blue')
#     axes[0].set_ylabel('Bikes at Mailly', fontsize=12)
#     axes[0].set_title('Mailly Station - Bike Count Over Time', fontsize=14, fontweight='bold')
#     axes[0].legend(fontsize=11)
#     axes[0].grid(True, alpha=0.3)
    
#     # Add statistics for Mailly
#     mailly_stats = f"Min: {df['mailly'].min()}, Max: {df['mailly'].max()}, Mean: {df['mailly'].mean():.2f}"
#     axes[0].text(0.02, 0.95, mailly_stats, transform=axes[0].transAxes, 
#                 fontsize=10, bbox=dict(boxstyle='round', facecolor='lightblue', alpha=0.8))
    
#     # Moulin station
#     axes[1].plot(df['time'], df['moulin'], linewidth=2, color='red')
#     axes[1].axhline(y=metrics['initial_moulin'], color='red', linestyle='--', alpha=0.5, label='Initial')
#     axes[1].axhline(y=0, color='black', linestyle='-', alpha=0.2)
#     axes[1].fill_between(df['time'], df['moulin'], alpha=0.3, color='red')
#     axes[1].set_xlabel('Time Step', fontsize=12)
#     axes[1].set_ylabel('Bikes at Moulin', fontsize=12)
#     axes[1].set_title('Moulin Station - Bike Count Over Time', fontsize=14, fontweight='bold')
#     axes[1].legend(fontsize=11)
#     axes[1].grid(True, alpha=0.3)
    
#     # Add statistics for Moulin
#     moulin_stats = f"Min: {df['moulin'].min()}, Max: {df['moulin'].max()}, Mean: {df['moulin'].mean():.2f}"
#     axes[1].text(0.02, 0.95, moulin_stats, transform=axes[1].transAxes, 
#                 fontsize=10, bbox=dict(boxstyle='round', facecolor='lightcoral', alpha=0.8))
    
#     plt.suptitle(f'Bike Sharing System - Separate Station Views\nSteps: {metrics["steps"]}, Seed: {metrics["seed"]}', 
#                 fontsize=16, fontweight='bold')
#     plt.tight_layout()
#     plt.savefig(output_path, dpi=150, bbox_inches='tight')
#     plt.close()


# def create_imbalance_plot(df: pd.DataFrame, output_path: str, metrics: Dict[str, Any]) -> None:
#     """Create imbalance plot (difference between stations)."""
#     plt.figure(figsize=(14, 6))
    
#     # Calculate imbalance
#     imbalance = df['mailly'] - df['moulin']
    
#     plt.plot(df['time'], imbalance, linewidth=2, color='purple', label='Mailly - Moulin')
#     plt.axhline(y=0, color='black', linestyle='-', alpha=0.3, linewidth=1)
#     plt.axhline(y=metrics['final_imbalance'], color='green', linestyle='--', alpha=0.7, 
#                 linewidth=1.5, label=f'Final Imbalance: {metrics["final_imbalance"]}')
    
#     # Fill area above/below zero
#     plt.fill_between(df['time'], imbalance, 0, where=(imbalance >= 0), 
#                      alpha=0.3, color='blue', label='Mailly has more bikes')
#     plt.fill_between(df['time'], imbalance, 0, where=(imbalance < 0), 
#                      alpha=0.3, color='red', label='Moulin has more bikes')
    
#     plt.xlabel('Time Step', fontsize=12)
#     plt.ylabel('Imbalance (Mailly - Moulin)', fontsize=12)
#     plt.title('Station Imbalance Over Time', fontsize=14, fontweight='bold')
#     plt.legend(fontsize=11, loc='upper right')
#     plt.grid(True, alpha=0.3)
    
#     plt.tight_layout()
#     plt.savefig(output_path, dpi=150, bbox_inches='tight')
#     plt.close()


# def create_trend_plot(df: pd.DataFrame, output_path: str, metrics: Dict[str, Any]) -> None:
#     """Create trend analysis plot with moving averages."""
#     plt.figure(figsize=(14, 8))
    
#     # Calculate moving averages
#     window_size = min(100, len(df) // 10)
#     df['mailly_ma'] = df['mailly'].rolling(window=window_size, center=True).mean()
#     df['moulin_ma'] = df['moulin'].rolling(window=window_size, center=True).mean()
    
#     # Plot raw data with transparency
#     plt.plot(df['time'], df['mailly'], color='blue', alpha=0.2, label='Mailly (raw)')
#     plt.plot(df['time'], df['moulin'], color='red', alpha=0.2, label='Moulin (raw)')
    
#     # Plot moving averages
#     plt.plot(df['time'], df['mailly_ma'], color='blue', linewidth=2.5, label=f'Mailly (MA{window_size})')
#     plt.plot(df['time'], df['moulin_ma'], color='red', linewidth=2.5, label=f'Moulin (MA{window_size})')
    
#     plt.xlabel('Time Step', fontsize=12)
#     plt.ylabel('Number of Bikes', fontsize=12)
#     plt.title('Trend Analysis with Moving Averages', fontsize=14, fontweight='bold')
#     plt.legend(fontsize=11)
#     plt.grid(True, alpha=0.3)
    
#     plt.tight_layout()
#     plt.savefig(output_path, dpi=150, bbox_inches='tight')
#     plt.close()


# def create_distribution_plot(df: pd.DataFrame, output_path: str, metrics: Dict[str, Any]) -> None:
#     """Create histogram of bike counts distribution."""
#     fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    
#     # Mailly distribution
#     axes[0].hist(df['mailly'], bins=20, color='blue', alpha=0.7, edgecolor='black')
#     axes[0].axvline(x=df['mailly'].mean(), color='red', linestyle='--', linewidth=2, 
#                    label=f'Mean: {df["mailly"].mean():.2f}')
#     axes[0].axvline(x=metrics['initial_mailly'], color='green', linestyle=':', linewidth=2,
#                    label=f'Initial: {metrics["initial_mailly"]}')
#     axes[0].set_xlabel('Number of Bikes', fontsize=11)
#     axes[0].set_ylabel('Frequency', fontsize=11)
#     axes[0].set_title('Mailly Station - Distribution', fontsize=13)
#     axes[0].legend(fontsize=10)
#     axes[0].grid(True, alpha=0.3)
    
#     # Moulin distribution
#     axes[1].hist(df['moulin'], bins=20, color='red', alpha=0.7, edgecolor='black')
#     axes[1].axvline(x=df['moulin'].mean(), color='blue', linestyle='--', linewidth=2,
#                    label=f'Mean: {df["moulin"].mean():.2f}')
#     axes[1].axvline(x=metrics['initial_moulin'], color='green', linestyle=':', linewidth=2,
#                    label=f'Initial: {metrics["initial_moulin"]}')
#     axes[1].set_xlabel('Number of Bikes', fontsize=11)
#     axes[1].set_ylabel('Frequency', fontsize=11)
#     axes[1].set_title('Moulin Station - Distribution', fontsize=13)
#     axes[1].legend(fontsize=10)
#     axes[1].grid(True, alpha=0.3)
    
#     plt.suptitle('Distribution Analysis of Bike Counts', fontsize=15, fontweight='bold')
#     plt.tight_layout()
#     plt.savefig(output_path, dpi=150, bbox_inches='tight')
#     plt.close()


# def create_phase_plot(df: pd.DataFrame, output_path: str, metrics: Dict[str, Any]) -> None:
#     """Create phase space plot (Mailly vs Moulin)."""
#     plt.figure(figsize=(10, 8))
    
#     # Scatter plot with time color coding
#     scatter = plt.scatter(df['mailly'], df['moulin'], 
#                          c=df['time'], cmap='viridis', alpha=0.6, s=10)
#     plt.colorbar(scatter, label='Time Step')
    
#     # Add starting and ending points
#     plt.scatter(df['mailly'].iloc[0], df['moulin'].iloc[0], 
#                color='green', s=200, marker='o', label='Start', edgecolors='black')
#     plt.scatter(df['mailly'].iloc[-1], df['moulin'].iloc[-1], 
#                color='red', s=200, marker='X', label='End', edgecolors='black')
    
#     # Add diagonal line
#     max_bikes = max(df['mailly'].max(), df['moulin'].max())
#     plt.plot([0, max_bikes], [0, max_bikes], 'k--', alpha=0.3, label='Equal bikes')
    
#     plt.xlabel('Bikes at Mailly', fontsize=12)
#     plt.ylabel('Bikes at Moulin', fontsize=12)
#     plt.title('Phase Space: Mailly vs Moulin', fontsize=14, fontweight='bold')
#     plt.legend(fontsize=11)
#     plt.grid(True, alpha=0.3)
    
#     plt.tight_layout()
#     plt.savefig(output_path, dpi=150, bbox_inches='tight')
#     plt.close()


# def generate_all_plots(df: pd.DataFrame, plots_dir: str, metrics: Dict[str, Any]) -> None:
#     """Generate all 6 plots for comprehensive analysis."""
#     plots_dir = Path(plots_dir)
#     plots_dir.mkdir(parents=True, exist_ok=True)
    
#     # List of plot functions and their output filenames
#     plot_functions = [
#         (create_combined_plot, '01_combined_plot.png'),
#         (create_separate_plot, '02_separate_stations_plot.png'),
#         (create_imbalance_plot, '03_imbalance_plot.png'),
#         (create_trend_plot, '04_trend_analysis_plot.png'),
#         (create_distribution_plot, '05_distribution_plot.png'),
#         (create_phase_plot, '06_phase_space_plot.png')
#     ]
    
#     print("Generating 6 plots for better readability:")
#     for i, (plot_func, filename) in enumerate(plot_functions, 1):
#         output_path = plots_dir / filename
#         try:
#             plot_func(df, str(output_path), metrics)
#             print(f"  [{i}/6] [OK] {filename}")
#         except Exception as e:
#             print(f"  [{i}/6] [NO] {filename} - Error: {e}")


# def print_simulation_summary(metrics: Dict[str, Any]) -> None:
#     """Print a summary of the simulation results."""
#     print("\n" + "="*60)
#     print("SIMULATION SUMMARY")
#     print("="*60)
#     print(f"Parameters:")
#     print(f"  Steps: {metrics['steps']}")
#     print(f"  p1 (Mailly→Moulin): {metrics['p1']:.3f}")
#     print(f"  p2 (Moulin→Mailly): {metrics['p2']:.3f}")
#     print(f"  Initial bikes - Mailly: {metrics['initial_mailly']}, Moulin: {metrics['initial_moulin']}")
#     print(f"  Random seed: {metrics['seed']}")
#     print(f"\nResults:")
#     print(f"  Final bikes - Mailly: {metrics['mailly']}, Moulin: {metrics['moulin']}")
#     print(f"  Unmet demand - Mailly: {metrics['unmet_mailly']}, Moulin: {metrics['unmet_moulin']}")
#     print(f"  Final imbalance (Mailly - Moulin): {metrics['final_imbalance']}")
    
#     total_unmet = metrics['unmet_mailly'] + metrics['unmet_moulin']
#     unmet_percentage = (total_unmet / metrics['steps']) * 100 if metrics['steps'] > 0 else 0
#     print(f"  Total unmet demand: {total_unmet} ({unmet_percentage:.2f}% of steps)")
#     print("="*60)


# def main():
#     """Main function to run a single bike-sharing simulation."""
#     args = parse_args()
    
#     try:
#         # Run simulation
#         print(f"Starting simulation with {args.steps} steps...")
#         df, metrics = run_simulation(
#             initial_mailly=args.init_mailly,
#             initial_moulin=args.init_moulin,
#             steps=args.steps,
#             p1=args.p1,
#             p2=args.p2,
#             seed=args.seed
#         )
        
#         # Save time series data
#         out_csv_path = Path(args.out_csv)
#         out_csv_path.parent.mkdir(parents=True, exist_ok=True)
#         df.to_csv(out_csv_path, index=False)
#         print(f"[OK] Time series data saved to: {out_csv_path}")
        
#         # Save metrics
#         metrics_path = out_csv_path.parent / 'metrics.csv'
#         save_metrics(metrics, str(metrics_path))
#         print(f"[OK] Metrics saved to: {metrics_path}")
        
#         # Generate and save plot(s)
#         if args.plot:
#             if args.multi_plot:
#                 print("\n" + "="*60)
#                 generate_all_plots(df, args.plots_dir, metrics)
#                 print(f"\n[OK] All 6 plots saved to directory: {args.plots_dir}/")
#                 print("="*60)
                
#                 # Also save a simple main plot
#                 plot_file_path = Path(args.plot_file)
#                 plot_file_path.parent.mkdir(parents=True, exist_ok=True)
#                 create_single_plot(df, str(plot_file_path), metrics)
#             else:
#                 print("\nGenerating single plot...")
#                 plot_file_path = Path(args.plot_file)
#                 plot_file_path.parent.mkdir(parents=True, exist_ok=True)
#                 create_single_plot(df, str(plot_file_path), metrics)
#                 print(f"[OK] Plot saved to: {plot_file_path}")
        
#         # Print summary
#         if args.verbose:
#             print_simulation_summary(metrics)
#         else:
#             print(f"\n[OK] Simulation completed successfully!")
#             print(f"  Final: Mailly={metrics['mailly']}, Moulin={metrics['moulin']}")
#             print(f"  Unmet: Mailly={metrics['unmet_mailly']}, Moulin={metrics['unmet_moulin']}")
        
#     except ValueError as e:
#         print(f"Error: {e}", file=sys.stderr)
#         sys.exit(1)
#     except Exception as e:
#         print(f"Unexpected error: {e}", file=sys.stderr)
#         sys.exit(1)


# if __name__ == "__main__":
#     main()