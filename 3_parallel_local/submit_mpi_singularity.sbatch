#!/bin/bash
# submit_mpi_singularity.sbatch
# Script SLURM pour exécution sur cluster avec conteneur

# === Directives SLURM ===
#SBATCH --job-name=mpi_velo_ex3
#SBATCH --output=slurm_logs/job_%j.out
#SBATCH --error=slurm_logs/job_%j.err
#SBATCH --time=01:00:00
#SBATCH --nodes=2
#SBATCH --ntasks-per-node=4
#SBATCH --cpus-per-task=1
#SBATCH --mem-per-cpu=2G
#SBATCH --partition=cpu
#SBATCH --mail-type=BEGIN,END,FAIL
#SBATCH --mail-user=$USER@localhost

# === Configuration ===
set -e

echo "=========================================="
echo "EXERCICE 3 MPI - CONTENEUR SINGULARITY"
echo "Job ID: $SLURM_JOB_ID"
echo "Date: $(date '+%Y-%m-%d %H:%M:%S')"
echo "=========================================="

# Variables
JOB_DIR="mpi_results_${SLURM_JOB_ID}"
IMAGE_NAME="mpi-velo.sif"
DOCKER_IMAGE="docker://docker.io/yourusername/mpi-velo:latest"  # À adapter

# Créer les répertoires
mkdir -p "$JOB_DIR"
mkdir -p slurm_logs
mkdir -p images

# === 1. Charger les modules ===
echo -e "\n[1/4] CHARGEMENT DES MODULES"
module purge

# Essayer différents noms de modules
if module avail singularity 2>/dev/null | grep -q singularity; then
    module load singularity/3.8.0
elif module avail apptainer 2>/dev/null | grep -q apptainer; then
    module load apptainer/1.2.0
else
    echo "❌ Aucun module Singularity/Apptainer trouvé"
    exit 1
fi

module load openmpi/4.1.5

echo "Modules chargés:"
module list

# === 2. Télécharger/Construire l'image Singularity ===
echo -e "\n[2/4] PRÉPARATION DE L'IMAGE SINGULARITY"

if [ -f "images/$IMAGE_NAME" ]; then
    echo "✓ Image existante trouvée: images/$IMAGE_NAME"
    cp "images/$IMAGE_NAME" "$JOB_DIR/"
else
    echo "⚠ Image non trouvée, construction à partir de Docker Hub"
    
    # Essayer de télécharger depuis Docker Hub
    if singularity pull "$JOB_DIR/$IMAGE_NAME" "$DOCKER_IMAGE"; then
        echo "✓ Image téléchargée depuis Docker Hub"
        cp "$JOB_DIR/$IMAGE_NAME" images/
    else
        echo "⚠ Échec du téléchargement, construction locale"
        
        # Construire à partir du Dockerfile local (si accessible)
        if [ -f "../../Dockerfile.mpi" ]; then
            cd ../..
            singularity build "$JOB_DIR/$IMAGE_NAME" docker-daemon://mpi-velo:latest
            cd -
            cp "$JOB_DIR/$IMAGE_NAME" images/
        else
            echo "❌ Impossible de construire l'image"
            echo "Solution: Construisez l'image Docker localement et poussez-la sur Docker Hub"
            exit 1
        fi
    fi
fi

# Vérifier l'image
singularity exec "$JOB_DIR/$IMAGE_NAME" python -c "import mpi4py; print('✅ MPI4Py fonctionne dans le conteneur')"

# === 3. Exécution MPI avec Singularity ===
echo -e "\n[3/4] EXÉCUTION MPI DISTRIBUÉE"

# Créer un script wrapper pour l'exécution MPI
cat > "$JOB_DIR/run_wrapper.sh" << 'EOF'
#!/bin/bash
# Wrapper pour l'exécution MPI dans Singularity

set -x

# Variables
SCRIPT="run_mpi.py"
PARAMS="$1"
OUT_DIR="$2"
NPROCS="$3"

# Exécuter avec MPI
mpirun -n "$NPROCS" \
    --mca btl self,vader \
    --mca pml ob1 \
    python "$SCRIPT" \
    --params "$PARAMS" \
    --out-dir "$OUT_DIR" \
    --plot
EOF

chmod +x "$JOB_DIR/run_wrapper.sh"

# Copier les fichiers nécessaires dans le conteneur
cp run_mpi.py "$JOB_DIR/"
cp params.csv "$JOB_DIR/"

# Exécuter avec srun et Singularity
echo "Démarrage de l'exécution MPI avec $SLURM_NTASKS processus..."

START_TIME=$(date +%s)

srun --mpi=pmix singularity exec \
    --bind "$JOB_DIR:/app" \
    --pwd /app \
    "$JOB_DIR/$IMAGE_NAME" \
    ./run_wrapper.sh \
    "params.csv" \
    "results" \
    "$SLURM_NTASKS"

END_TIME=$(date +%s)
ELAPSED=$((END_TIME - START_TIME))

# === 4. Documentation des performances ===
echo -e "\n[4/4] DOCUMENTATION DES PERFORMANCES"

# Vérifier si les résultats ont été générés
if [ -d "$JOB_DIR/results" ]; then
    echo "✅ Résultats générés dans: $JOB_DIR/results"
    
    # Copier les logs SLURM
    cp "slurm_logs/job_${SLURM_JOB_ID}.out" "$JOB_DIR/"
    cp "slurm_logs/job_${SLURM_JOB_ID}.err" "$JOB_DIR/"
    
    # Générer un rapport de performance
    cat > "$JOB_DIR/performance_report.md" << EOF
# Rapport de Performance SLURM + Singularity

## Informations du Job
- **Job ID**: $SLURM_JOB_ID
- **Date d'exécution**: $(date)
- **Temps d'exécution**: ${ELAPSED} secondes
- **Configuration SLURM**:
  - Nœuds: $SLURM_JOB_NUM_NODES
  - Tâches totales: $SLURM_NTASKS
  - Tâches par nœud: $SLURM_NTASKS_PER_NODE
  - Mémoire par CPU: $SLURM_MEM_PER_CPU
  - Partition: $SLURM_JOB_PARTITION

## Image Conteneur
- **Nom**: $IMAGE_NAME
- **Source**: $DOCKER_IMAGE
- **Taille**: $(du -h "$JOB_DIR/$IMAGE_NAME" | cut -f1)

## Résultats
Les résultats de simulation sont disponibles dans:
- \`$JOB_DIR/results/metrics.csv\` - Métriques de simulation
- \`$JOB_DIR/results/performance_analysis.csv\` - Analyse de performance
- \`$JOB_DIR/results/plots/\` - Graphiques générés

## Statistiques SLURM
\`\`\`
$(sacct -j $SLURM_JOB_ID --format=JobID,JobName,Partition,AllocCPUS,State,ExitCode,Elapsed,MaxRSS)
\`\`\`

## Vérification de l'environnement
\`\`\`
$(singularity exec "$JOB_DIR/$IMAGE_NAME" python -c "
import sys
import mpi4py
print(f'Python: {sys.version}')
print(f'MPI4Py: {mpi4py.__version__}')
import numpy as np
print(f'NumPy: {np.__version__}')
import pandas as pd
print(f'Pandas: {pd.__version__}')
")
\`\`\`

## Commandes de vérification
\`\`\`bash
# Voir les logs
tail -f "$JOB_DIR/job_${SLURM_JOB_ID}.out"

# Voir les résultats
cat "$JOB_DIR/results/performance_analysis.csv"

# Voir l'image
singularity inspect "$JOB_DIR/$IMAGE_NAME"
\`\`\`
EOF
    
    echo "✅ Rapport généré: $JOB_DIR/performance_report.md"
else
    echo "⚠ Aucun résultat trouvé dans $JOB_DIR/results"
fi

echo "=========================================="
echo "JOB TERMINÉ"
echo "Temps total: ${ELAPSED}s"
echo "Résultats dans: $JOB_DIR/"
echo "=========================================="