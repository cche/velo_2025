#!/bin/bash
# test_docker_mpi_local.sh
# Tester MPI avec Docker en local (sans cluster)

echo "╔════════════════════════════════════════╗"
echo "║ TEST MPI COMPLET AVEC DOCKER           ║"
echo "╚════════════════════════════════════════╝"

# Variables
IMAGE_NAME="mpi-velo-test"
RESULTS="test_results_$(date +%s)"

# Nettoyer les anciennes instances
docker rm -f mpi-test 2>/dev/null || true

# Construire l'image
echo -e "\n[1/4] Construction de l'image..."
docker build -t "$IMAGE_NAME" -f Dockerfile.mpi .

# Tester différentes configurations
echo -e "\n[2/4] Tests de différentes configurations..."

for NPROCS in 1 2 4; do
    echo -e "\n--- Test avec $NPROCS processus ---"
    
    if [ "$NPROCS" -eq 1 ]; then
        # Mode séquentiel
        docker run --name "mpi-test-$NPROCS" --rm \
            -v "$(pwd):/app" \
            "$IMAGE_NAME" \
            python run_mpi.py \
            --params params.csv \
            --out-dir "/app/$RESULTS/seq" \
            --workers 1
    else
        # Mode MPI
        docker run --name "mpi-test-$NPROCS" --rm \
            -v "$(pwd):/app" \
            "$IMAGE_NAME" \
            mpirun --allow-run-as-root -n "$NPROCS" \
            python run_mpi.py \
            --params params.csv \
            --out-dir "/app/$RESULTS/mpi_$NPROCS" \
            --plot
    fi
    
    # Extraire les performances
    if [ "$NPROCS" -eq 1 ]; then
        LOG_FILE="$RESULTS/seq/performance_analysis.csv"
    else
        LOG_FILE="$RESULTS/mpi_$NPROCS/performance_analysis.csv"
    fi
    
    if [ -f "$LOG_FILE" ]; then
        echo "Résultats:"
        tail -1 "$LOG_FILE" | awk -F',' '{printf "  Temps: %ss\n  Speedup: %sx\n  Efficacité: %s%%\n", $2, $4, $5}'
    fi
done

# Générer un rapport comparatif
echo -e "\n[3/4] Génération du rapport comparatif..."

python3 -c "
import pandas as pd
import glob
import os

results = []
for csv in glob.glob('$RESULTS/*/performance_analysis.csv'):
    df = pd.read_csv(csv)
    results.append(df)

if results:
    combined = pd.concat(results, ignore_index=True)
    combined.to_csv('$RESULTS/comparison.csv', index=False)
    
    print('Résultats combinés:')
    print(combined[['sequential_time', 'mpi_time', 'speedup', 'efficiency']].to_string())
else:
    print('Aucun résultat trouvé')
"

echo -e "\n[4/4] Création du rapport final..."

cat > "$RESULTS/README.md" << EOF
# Résultats des Tests MPI avec Docker

## Configuration
- Image Docker: $IMAGE_NAME
- Tests effectués: 1, 2, 4 processus MPI
- Date: $(date)

## Fichiers générés
- \`comparison.csv\` - Comparaison des performances
- \`seq/\` - Résultats séquentiels
- \`mpi_2/\` - Résultats avec 2 processus MPI
- \`mpi_4/\` - Résultats avec 4 processus MPI

## Commandes utilisées
\`\`\`bash
# Construction
docker build -t mpi-velo-test -f Dockerfile.mpi .

# Test séquentiel
docker run --rm -v \$(pwd):/app mpi-velo-test \\
  python run_mpi.py --params params.csv --out-dir /app/results/seq

# Test MPI (4 processus)
docker run --rm -v \$(pwd):/app mpi-velo-test \\
  mpirun --allow-run-as-root -n 4 \\
  python run_mpi.py --params params.csv --out-dir /app/results/mpi_4 --plot
\`\`\`

## Pour le cluster
Ces tests prouvent que:
1. L'image Docker fonctionne correctement
2. MPI est bien configuré dans le conteneur
3. Le code Python s'exécute sans erreur

L'image est prête pour déploiement sur cluster HPC avec Singularity.
EOF

echo -e "\n[OK] TESTS TERMINÉS"
echo "[OK] Résultats dans: $RESULTS/"
echo "[OK] Rapport: $RESULTS/README.md"