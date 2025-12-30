#!/usr/bin/env python3
"""
Générateur de rapport PDF pour l'Exercice 3 MPI
Produit un rapport professionnel avec tous les résultats
"""
import argparse
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
from datetime import datetime
import subprocess
import sys
import os
from pathlib import Path
from matplotlib.backends.backend_pdf import PdfPages

# Configuration matplotlib pour rapports professionnels
plt.rcParams.update({
    'font.size': 11,
    'axes.titlesize': 12,
    'axes.labelsize': 11,
    'xtick.labelsize': 10,
    'ytick.labelsize': 10,
    'legend.fontsize': 10,
    'figure.titlesize': 14,
    'figure.dpi': 150,
    'savefig.dpi': 300,
    'savefig.bbox': 'tight',
    'axes.grid': True,
    'grid.alpha': 0.3,
})


class MPIReportGenerator:
    """Générateur de rapports PDF pour les performances MPI"""
    
    def __init__(self, results_dir="results", output_pdf="mpi_performance_report.pdf"):
        self.results_dir = Path(results_dir)
        self.output_pdf = output_pdf
        self.metadata = self._collect_metadata()
        
    def _collect_metadata(self):
        """Collecte les métadonnées système"""
        metadata = {
            'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'python_version': sys.version,
            'hostname': subprocess.getoutput('hostname'),
            'system': subprocess.getoutput('uname -a'),
            'cpu_info': subprocess.getoutput('lscpu | grep "Model name" | cut -d: -f2').strip(),
            'memory_info': subprocess.getoutput('free -h | head -2'),
        }
        return metadata
    
    def load_results(self):
        """Charge tous les résultats MPI"""
        self.results = {}
        
        # Chercher tous les fichiers performance_analysis.csv
        for perf_file in self.results_dir.glob('**/performance_analysis.csv'):
            nprocs = perf_file.parent.name.replace('nprocs_', '')
            try:
                df = pd.read_csv(perf_file)
                if not df.empty:
                    self.results[nprocs] = df.iloc[-1].to_dict()
            except:
                continue
        
        # Charger aussi les résultats de distribution
        self.distributions = {}
        for dist_file in self.results_dir.glob('**/distribution.csv'):
            nprocs = dist_file.parent.name.replace('nprocs_', '')
            try:
                self.distributions[nprocs] = pd.read_csv(dist_file)
            except:
                continue
    
    def create_cover_page(self, pdf):
        """Crée la page de couverture"""
        fig, ax = plt.subplots(figsize=(8.27, 11.69))  # A4
        
        # Désactiver les axes
        ax.axis('off')
        
        # Titre principal
        ax.text(0.5, 0.7, 'RAPPORT DE PERFORMANCE MPI', 
                fontsize=24, fontweight='bold',
                ha='center', va='center',
                transform=ax.transAxes)
        
        # Sous-titre
        ax.text(0.5, 0.63, 'Exercice 3: Version Distribuée avec MPI',
                fontsize=18, fontstyle='italic',
                ha='center', va='center',
                transform=ax.transAxes)
        
        # Informations
        info_text = f"""
Date: {self.metadata['date']}
Système: {self.metadata['hostname']}
Python: {self.metadata['python_version'].split()[0]}
        
        """
        ax.text(0.5, 0.45, info_text,
                fontsize=12,
                ha='center', va='center',
                transform=ax.transAxes,
                multialignment='center')
        
        # Logo ou diagramme MPI
        ax.text(0.5, 0.2, '⚡ MPI Master-Worker Pattern ⚡',
                fontsize=14,
                ha='center', va='center',
                transform=ax.transAxes,
                bbox=dict(boxstyle='round', facecolor='lightblue', alpha=0.5))
        
        pdf.savefig(fig)
        plt.close()
    
    def create_summary_table(self, pdf):
        """Crée un tableau récapitulatif des performances"""
        if not self.results:
            return
        
        fig, ax = plt.subplots(figsize=(10, 6))
        ax.axis('tight')
        ax.axis('off')
        
        # Préparer les données
        data = []
        for nprocs, res in sorted(self.results.items(), key=lambda x: int(x[0])):
            data.append([
                nprocs,
                f"{res.get('sequential_time', 0):.2f}s",
                f"{res.get('mpi_time', 0):.2f}s",
                f"{res.get('speedup', 0):.2f}x",
                f"{res.get('efficiency', 0):.1f}%",
                f"{res.get('overhead_percentage', 0):.1f}%",
            ])
        
        # Créer le tableau
        columns = ['Processus', 'Temps Seq.', 'Temps MPI', 'Speedup', 'Efficacité', 'Overhead']
        table = ax.table(cellText=data,
                        colLabels=columns,
                        cellLoc='center',
                        loc='center',
                        colColours=['#f2f2f2']*len(columns))
        
        # Style du tableau
        table.auto_set_font_size(False)
        table.set_fontsize(10)
        table.scale(1.2, 1.5)
        
        # Titre
        ax.set_title('Tableau Récapitulatif des Performances MPI', 
                    fontsize=14, fontweight='bold', pad=20)
        
        pdf.savefig(fig)
        plt.close()
    
    def create_scaling_plots(self, pdf):
        """Crée les graphiques de scalabilité"""
        if len(self.results) < 2:
            return
        
        fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(11.69, 8.27))
        
        # Trier par nombre de processus
        sorted_results = sorted(self.results.items(), key=lambda x: int(x[0]))
        nprocs = [int(k) for k, _ in sorted_results]
        
        # 1. Graphique de speedup
        speedups = [v.get('speedup', 0) for _, v in sorted_results]
        ax1.plot(nprocs, nprocs, 'r--', label='Speedup idéal', linewidth=2)
        ax1.plot(nprocs, speedups, 'bo-', linewidth=2, markersize=6, label='Speedup mesuré')
        ax1.set_xlabel('Nombre de processus MPI')
        ax1.set_ylabel('Speedup')
        ax1.set_title('Scalabilité - Speedup', fontweight='bold')
        ax1.legend()
        ax1.grid(True, alpha=0.3)
        
        # Ajouter les valeurs sur les points
        for i, (x, y) in enumerate(zip(nprocs, speedups)):
            ax1.text(x, y, f'{y:.2f}x', ha='center', va='bottom', fontsize=9)
        
        # 2. Graphique d'efficacité
        efficiencies = [v.get('efficiency', 0) for _, v in sorted_results]
        ax2.axhline(y=100, color='r', linestyle='--', label='Efficacité idéale')
        ax2.plot(nprocs, efficiencies, 'go-', linewidth=2, markersize=6, label='Efficacité mesurée')
        ax2.set_xlabel('Nombre de processus MPI')
        ax2.set_ylabel('Efficacité (%)')
        ax2.set_title('Efficacité Parallèle', fontweight='bold')
        ax2.legend()
        ax2.grid(True, alpha=0.3)
        
        # 3. Temps d'exécution
        seq_times = [v.get('sequential_time', 0) for _, v in sorted_results]
        mpi_times = [v.get('mpi_time', 0) for _, v in sorted_results]
        
        x = np.arange(len(nprocs))
        width = 0.35
        ax3.bar(x - width/2, seq_times, width, label='Séquentiel', color='blue', alpha=0.7)
        ax3.bar(x + width/2, mpi_times, width, label='MPI', color='green', alpha=0.7)
        ax3.set_xlabel('Nombre de processus')
        ax3.set_ylabel('Temps (s)')
        ax3.set_title('Comparaison des Temps d\'Exécution', fontweight='bold')
        ax3.set_xticks(x)
        ax3.set_xticklabels(nprocs)
        ax3.legend()
        ax3.grid(True, alpha=0.3, axis='y')
        
        # 4. Distribution de charge (pour le meilleur cas)
        if self.distributions:
            best_nprocs = max(self.results.items(), 
                            key=lambda x: x[1].get('efficiency', 0))[0]
            if best_nprocs in self.distributions:
                dist_data = self.distributions[best_nprocs]
                ax4.bar(dist_data['worker_rank'], dist_data['tasks_completed'], 
                       color='skyblue', edgecolor='black')
                ax4.set_xlabel('Rang du Worker')
                ax4.set_ylabel('Tâches Complétées')
                ax4.set_title(f'Distribution de Charge ({best_nprocs} processus)', 
                            fontweight='bold')
                ax4.grid(True, alpha=0.3, axis='y')
                
                # Ajouter les pourcentages
                for i, (rank, pct) in enumerate(zip(dist_data['worker_rank'], 
                                                   dist_data['percentage'])):
                    ax4.text(rank, dist_data['tasks_completed'][i], 
                            f'{pct:.1f}%', ha='center', va='bottom', fontsize=9)
        
        plt.tight_layout()
        pdf.savefig(fig)
        plt.close()
    
    def create_analysis_page(self, pdf):
        """Crée la page d'analyse et recommandations"""
        fig, ax = plt.subplots(figsize=(8.27, 11.69))
        ax.axis('off')
        
        if not self.results:
            return
        
        # Calculer les métriques globales
        avg_efficiency = np.mean([r.get('efficiency', 0) for r in self.results.values()])
        max_speedup = max([r.get('speedup', 0) for r in self.results.values()])
        best_config = max(self.results.items(), key=lambda x: x[1].get('efficiency', 0))
        
        # Titre
        ax.text(0.5, 0.95, 'ANALYSE ET RECOMMANDATIONS',
                fontsize=16, fontweight='bold',
                ha='center', va='center',
                transform=ax.transAxes)
        
        # Métriques clés
        metrics_text = f"""
MÉTRIQUES CLÉS
──────────────
• Efficacité moyenne: {avg_efficiency:.1f}%
• Speedup maximum: {max_speedup:.2f}x
• Meilleure configuration: {best_config[0]} processus
• Temps séquentiel: {best_config[1].get('sequential_time', 0):.2f}s
• Temps MPI optimal: {best_config[1].get('mpi_time', 0):.2f}s
        """
        
        ax.text(0.1, 0.8, metrics_text,
                fontsize=12, fontfamily='monospace',
                va='top', transform=ax.transAxes)
        
        # Analyse
        analysis_text = """
ANALYSE DE PERFORMANCE
──────────────────────
"""
        
        if avg_efficiency > 90:
            analysis_text += "✓ EXCELLENTE SCALABILITÉ\n"
            analysis_text += "  L'implémentation MPI montre une scalabilité quasi-linéaire.\n"
            analysis_text += "  Les communications sont bien optimisées.\n\n"
        elif avg_efficiency > 70:
            analysis_text += "✓ BONNE SCALABILITÉ\n"
            analysis_text += "  L'application parallèle est efficace.\n"
            analysis_text += "  Possibilité d'amélioration sur l'overhead de communication.\n\n"
        else:
            analysis_text += "⚠ SCALABILITÉ LIMITÉE\n"
            analysis_text += "  L'efficacité diminue avec l'augmentation des processus.\n"
            analysis_text += "  Analyse des goulots d'étranglement recommandée.\n\n"
        
        # Recommandations
        rec_text = """
RECOMMANDATIONS
───────────────
"""
        
        if max_speedup < 2:
            rec_text += "1. Augmenter le nombre de simulations pour mieux amortir l'overhead\n"
            rec_text += "2. Implémenter le pattern MPI par lots (batch processing)\n"
            rec_text += "3. Équilibrer dynamiquement la charge entre workers\n"
        elif avg_efficiency > 80:
            rec_text += "1. Tester avec plus de processus (16, 32, 64)\n"
            rec_text += "2. Optimiser les transferts de données (MPI_Isend/MPI_Irecv)\n"
            rec_text += "3. Implémenter la compression des résultats\n"
        else:
            rec_text += "1. Profiler les communications avec mpiP ou TAU\n"
            rec_text += "2. Réduire la taille des messages MPI\n"
            rec_text += "3. Explorer l'hybridation MPI+OpenMP\n"
        
        # Conclusions
        concl_text = """
CONCLUSION
──────────
"""
        
        if best_config[1].get('efficiency', 0) > 100:
            concl_text += "Performance exceptionnelle avec super-linear speedup.\n"
            concl_text += "Indique une excellente utilisation des caches CPU.\n"
        else:
            concl_text += "L'implémentation MPI démontre une accélération significative.\n"
            concl_text += "Le pattern master-worker est adapté à ce type de simulations.\n"
        
        # Assembler tout le texte
        full_text = metrics_text + "\n" + analysis_text + rec_text + "\n" + concl_text
        
        ax.text(0.1, 0.75, full_text,
                fontsize=11,
                va='top', transform=ax.transAxes,
                bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.2))
        
        # Code d'exemple
        code_text = """
EXEMPLE DE CODE OPTIMISÉ:
─────────────────────────
# Communication par lots
batch_size = 10
if rank == 0:  # Master
    for i in range(0, len(tasks), batch_size):
        batch = tasks[i:i+batch_size]
        comm.send(batch, dest=worker, tag=1)
else:  # Worker
    while True:
        batch = comm.recv(source=0, tag=1)
        for task in batch:
            result = process_task(task)
            comm.send(result, dest=0, tag=2)
"""
        
        ax.text(0.1, 0.2, code_text,
                fontsize=9, fontfamily='monospace',
                va='top', transform=ax.transAxes,
                bbox=dict(boxstyle='round', facecolor='lightgray', alpha=0.5))
        
        pdf.savefig(fig)
        plt.close()
    
    def create_appendix(self, pdf):
        """Crée l'annexe avec les détails techniques"""
        fig, ax = plt.subplots(figsize=(8.27, 11.69))
        ax.axis('off')
        
        # Titre
        ax.text(0.5, 0.95, 'ANNEXE TECHNIQUE',
                fontsize=16, fontweight='bold',
                ha='center', va='center',
                transform=ax.transAxes)
        
        # Informations système
        sys_text = """
INFORMATIONS SYSTÈME
────────────────────
"""
        for key, value in self.metadata.items():
            if key not in ['date', 'python_version']:
                sys_text += f"{key}: {value}\n"
        
        # Configuration SLURM (si disponible)
        slurm_text = """
CONFIGURATION SLURM
───────────────────
"""
        slurm_vars = ['SLURM_JOB_ID', 'SLURM_JOB_NUM_NODES', 
                     'SLURM_NTASKS_PER_NODE', 'SLURM_CPUS_PER_TASK']
        
        for var in slurm_vars:
            value = os.getenv(var, 'N/A')
            slurm_text += f"{var}: {value}\n"
        
        # Commandes d'exécution
        cmd_text = """
COMMANDES D'EXÉCUTION
─────────────────────
# Test local
mpirun -n 4 python run_mpi.py --params params.csv

# Soumission SLURM
sbatch submit_final.sbatch

# Analyse des résultats
python generate_report.py --results-dir results/
"""
        
        # Assembler le tout
        full_text = sys_text + "\n" + slurm_text + "\n" + cmd_text
        
        ax.text(0.1, 0.85, full_text,
                fontsize=10, fontfamily='monospace',
                va='top', transform=ax.transAxes,
                bbox=dict(boxstyle='round', facecolor='white', alpha=0.8))
        
        pdf.savefig(fig)
        plt.close()
    
    def generate(self):
        """Génère le rapport PDF complet"""
        print(f"Génération du rapport PDF: {self.output_pdf}")
        
        # Charger les résultats
        self.load_results()
        
        # Créer le PDF
        with PdfPages(self.output_pdf) as pdf:
            # Page de couverture
            self.create_cover_page(pdf)
            
            # Tableau récapitulatif
            if self.results:
                self.create_summary_table(pdf)
                
                # Graphiques
                self.create_scaling_plots(pdf)
                
                # Analyse
                self.create_analysis_page(pdf)
            
            # Annexe technique
            self.create_appendix(pdf)
            
            # Métadonnées
            pdf.infodict()['Title'] = 'Rapport de Performance MPI - Exercice 3'
            pdf.infodict()['Author'] = f'Utilisateur: {os.getenv("USER", "Unknown")}'
            pdf.infodict()['Subject'] = 'Analyse des performances MPI pour simulation vélo'
            pdf.infodict()['Keywords'] = 'MPI, Performance, Scalabilité, HPC'
            pdf.infodict()['CreationDate'] = datetime.now()
        
        print(f"✓ Rapport généré: {self.output_pdf}")
        print(f"✓ Nombre de configurations analysées: {len(self.results)}")
        
        # Générer aussi un rapport texte
        self.generate_text_report()
    
    def generate_text_report(self):
        """Génère aussi un rapport texte"""
        txt_file = self.output_pdf.replace('.pdf', '.txt')
        
        with open(txt_file, 'w') as f:
            f.write("="*70 + "\n")
            f.write("RAPPORT DE PERFORMANCE MPI - EXERCICE 3\n")
            f.write("="*70 + "\n\n")
            
            f.write("SYNTHÈSE\n")
            f.write("-"*40 + "\n")
            
            if self.results:
                for nprocs, res in sorted(self.results.items(), key=lambda x: int(x[0])):
                    f.write(f"\nConfiguration {nprocs} processus:\n")
                    f.write(f"  Speedup: {res.get('speedup', 0):.2f}x\n")
                    f.write(f"  Efficacité: {res.get('efficiency', 0):.1f}%\n")
                    f.write(f"  Overhead: {res.get('overhead_percentage', 0):.1f}%\n")
            
            f.write("\n" + "="*70 + "\n")
            f.write("Rapport généré le: " + self.metadata['date'] + "\n")
            f.write("="*70 + "\n")
        
        print(f"✓ Rapport texte généré: {txt_file}")


def main():
    parser = argparse.ArgumentParser(description='Générateur de rapport PDF MPI')
    parser.add_argument('--results-dir', default='results',
                       help='Répertoire contenant les résultats')
    parser.add_argument('--output', default='mpi_performance_report.pdf',
                       help='Nom du fichier PDF de sortie')
    
    args = parser.parse_args()
    
    # Vérifier que le répertoire existe
    if not Path(args.results_dir).exists():
        print(f"Erreur: Le répertoire {args.results_dir} n'existe pas.")
        print("Exécutez d'abord le script SLURM pour générer des résultats.")
        sys.exit(1)
    
    # Générer le rapport
    generator = MPIReportGenerator(args.results_dir, args.output)
    generator.generate()


if __name__ == '__main__':
    main()