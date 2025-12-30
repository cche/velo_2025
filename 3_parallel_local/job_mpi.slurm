#!/bin/bash
#SBATCH --job-name=mpi_exercise_3
#SBATCH --output=mpi_results/job_%j.out
#SBATCH --error=mpi_results/job_%j.err
#SBATCH --time=00:30:00
#SBATCH --nodes=2
#SBATCH --ntasks-per-node=4
#SBATCH --cpus-per-task=1
#SBATCH --mem-per-cpu=2G
#SBATCH --partition=normal

# === Configuration du conteneur ===
CONTAINER_NAME="mpi_velo.sif"
DOCKERFILE="Dockerfile"
PYTHON_SCRIPT="velo_2025/3_run_mpi.py"
PARAMS_FILE="params.csv"
RESULTS_DIR="mpi_results_${SLURM_JOB_ID}"

# === 1. Construction du conteneur (si nécessaire) ===
echo "=== Étape 1/3: Construction du conteneur ==="
if [ ! -f "${CONTAINER_NAME}" ]; then
    echo "Construction de l'image Docker..."
    docker build -t mpi_velo:latest -f ${DOCKERFILE} .
    
    echo "Conversion en format Singularity..."
    module load singularity/3.8.0
    singularity build ${CONTAINER_NAME} docker-daemon://mpi_velo:latest
else
    echo "Conteneur existant trouvé: ${CONTAINER_NAME}"
fi

# === 2. Préparation de l'environnement ===
echo -e "\n=== Étape 2/3: Préparation de l'environnement ==="

# Création du répertoire de résultats
mkdir -p ${RESULTS_DIR}
mkdir -p mpi_results

# Vérification des fichiers nécessaires
if [ ! -f "${PARAMS_FILE}" ]; then
    echo "ERREUR: Fichier de paramètres ${PARAMS_FILE} introuvable!"
    echo "Créez un fichier CSV avec les colonnes: init_mailly,init_moulin,steps,p1,p2,seed"
    exit 1
fi

if [ ! -f "${PYTHON_SCRIPT}" ]; then
    echo "ERREUR: Script Python ${PYTHON_SCRIPT} introuvable!"
    exit 1
fi

# Copie des fichiers nécessaires dans le conteneur (via bind)
export SINGULARITY_BINDPATH="$(pwd):/app,/tmp:/tmp"

# === 3. Exécution MPI avec Singularity ===
echo -e "\n=== Étape 3/3: Exécution MPI distribuée ==="
echo "Configuration:"
echo "- Nœuds: ${SLURM_JOB_NUM_NODES}"
echo "- Tâches par nœud: ${SLURM_NTASKS_PER_NODE}"
echo "- Tâches totales: ${SLURM_NTASKS}"
echo "- Partition: ${SLURM_JOB_PARTITION}"

# Commande MPI avec Singularity
mpirun -np ${SLURM_NTASKS} \
    singularity exec ${CONTAINER_NAME} \
    python ${PYTHON_SCRIPT} \
    --params ${PARAMS_FILE} \
    --out-dir ${RESULTS_DIR} \
    --plot

# === 4. Documentation des performances ===
echo -e "\n=== Documentation des performances ==="

if [ -f "${RESULTS_DIR}/performance_analysis.csv" ]; then
    echo -e "\nRésumé des performances:"
    cat ${RESULTS_DIR}/performance_analysis.csv | head -5
    
    # Génération d'un rapport simple
    echo -e "\n=== RAPPORT SLURM ===" > ${RESULTS_DIR}/slurm_report.txt
    echo "Job ID: ${SLURM_JOB_ID}" >> ${RESULTS_DIR}/slurm_report.txt
    echo "Date: $(date)" >> ${RESULTS_DIR}/slurm_report.txt
    echo "Nœuds utilisés: ${SLURM_JOB_NUM_NODES}" >> ${RESULTS_DIR}/slurm_report.txt
    echo "Tâches MPI: ${SLURM_NTASKS}" >> ${RESULTS_DIR}/slurm_report.txt
    echo "Temps alloué: ${SLURM_JOB_PARTITION}" >> ${RESULTS_DIR}/slurm_report.txt
    
    # Récupération des statistiques d'utilisation
    echo -e "\nUtilisation des ressources:" >> ${RESULTS_DIR}/slurm_report.txt
    sacct -j ${SLURM_JOB_ID} --format=JobID,JobName,Partition,AllocCPUS,Elapsed,MaxRSS >> ${RESULTS_DIR}/slurm_report.txt
    
    echo "Rapport de performance généré: ${RESULTS_DIR}/slurm_report.txt"
fi

echo -e "\n=== Job terminé avec succès ==="
echo "Résultats dans: ${RESULTS_DIR}"
echo "Logs SLURM: mpi_results/job_${SLURM_JOB_ID}.{out,err}"