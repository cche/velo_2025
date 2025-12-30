#!/bin/bash
# build_and_test.sh
# Script pour construire et tester le conteneur MPI localement

set -e

echo "╔════════════════════════════════════════╗"
echo "║ DOCKER MPI - EXERCICE 3                ║"
echo "╚════════════════════════════════════════╝"

# Configuration
IMAGE_NAME="mpi-velo"
TAG="latest"
DOCKERFILE="Dockerfile.mpi"
RESULTS_DIR="docker_results_$(date +%Y%m%d_%H%M%S)"

# Créer le répertoire de résultats
mkdir -p "$RESULTS_DIR"

# 1. Construire l'image Docker
echo -e "\n[1/4] CONSTRUCTION DE L'IMAGE DOCKER"
docker build -t "$IMAGE_NAME:$TAG" -f "$DOCKERFILE" .

# 2. Tester l'image
echo -e "\n[2/4] TEST DE L'IMAGE"
docker run --rm "$IMAGE_NAME:$TAG" python -c "from mpi4py import MPI; print('✅ MPI4Py fonctionnel')"

# 3. Exécuter des tests MPI localement avec Docker
echo -e "\n[3/4] TESTS MPI LOCAUX AVEC DOCKER"

# Test avec 1 processus (séquentiel)
echo "--- Test séquentiel ---"
docker run --rm -v "$(pwd):/app" "$IMAGE_NAME:$TAG" \
    python run_mpi.py \
    --params params.csv \
    --out-dir "/app/$RESULTS_DIR/sequential" \
    --workers 1 2>&1 | tee "$RESULTS_DIR/docker_sequential.log"

# Test avec 4 processus MPI
echo -e "\n--- Test MPI avec 4 processus ---"
docker run --rm -v "$(pwd):/app" "$IMAGE_NAME:$TAG" \
    mpirun --allow-run-as-root -n 4 python run_mpi.py \
    --params params.csv \
    --out-dir "/app/$RESULTS_DIR/mpi_4" \
    --plot 2>&1 | tee "$RESULTS_DIR/docker_mpi_4.log"

# 4. Générer un rapport
echo -e "\n[4/4] GÉNÉRATION DU RAPPORT"

# Extraire les performances
extract_perf() {
    local log_file="$1"
    grep -E "(Sequential execution time|MPI execution time|Speedup:|Efficiency:)" "$log_file" || echo "Non trouvé"
}

cat > "$RESULTS_DIR/RAPPORT_DOCKER.md" << EOF
# Exercice 3 MPI - Résultats avec Docker

## Informations de construction
- **Image Docker**: $IMAGE_NAME:$TAG
- **Dockerfile**: $DOCKERFILE
- **Date**: $(date)
- **Système hôte**: $(uname -a)

## Résultats des tests

### Test séquentiel
\`\`\`
$(extract_perf "$RESULTS_DIR/docker_sequential.log")
\`\`\`

### Test MPI (4 processus)
\`\`\`
$(extract_perf "$RESULTS_DIR/docker_mpi_4.log")
\`\`\`

## Fichiers générés
- \`$RESULTS_DIR/sequential/\` : Résultats séquentiels
- \`$RESULTS_DIR/mpi_4/\` : Résultats MPI avec 4 processus
- \`$RESULTS_DIR/docker_*.log\` : Logs d'exécution

## Prochaines étapes pour le cluster
1. Pousser l'image sur un registre Docker
2. Utiliser Singularity/Apptainer sur le cluster
3. Soumettre le job avec le script SLURM fourni

\`\`\`bash
# Pousser l'image
docker tag $IMAGE_NAME:$TAG votre-registre/$IMAGE_NAME:$TAG
docker push votre-registre/$IMAGE_NAME:$TAG

# Sur le cluster, convertir en Singularity
singularity pull docker://votre-registre/$IMAGE_NAME:$TAG
\`\`\`
EOF

echo -e "\n[OK] CONSTRUCTION ET TESTS TERMINÉS"
echo "[OK] Résultats dans: $RESULTS_DIR/"
echo "[OK] Rapport: $RESULTS_DIR/RAPPORT_DOCKER.md"