#!/bin/bash
# prepare_for_cluster.sh
# Script pour préparer l'environnement pour le cluster

echo "╔════════════════════════════════════════╗"
echo "║ PRÉPARATION POUR CLUSTER HPC           ║"
echo "╚════════════════════════════════════════╝"

# Configuration
REGISTRY="docker.io"
USERNAME="yourusername"  # Remplacez par votre nom d'utilisateur
IMAGE_NAME="mpi-velo"
TAG="latest"
CLUSTER_USER="yaya-toure"
CLUSTER_HOST="cluster.universite.fr"  # À adapter
CLUSTER_DIR="~/mpi_exercise"

# 1. Construire l'image Docker localement
echo -e "\n[1/4] CONSTRUCTION DE L'IMAGE DOCKER"
docker build -t "$IMAGE_NAME:$TAG" -f Dockerfile.mpi .

# 2. Tester localement
echo -e "\n[2/4] TEST LOCAL"
docker run --rm "$IMAGE_NAME:$TAG" python -c "import mpi4py; print('MPI4Py OK')"

# 3. Tag et push vers le registre
echo -e "\n[3/4] PUBLICATION SUR DOCKER HUB"
read -p "Votre nom d'utilisateur Docker Hub: " DOCKER_USER
read -s -p "Votre token/mot de passe Docker Hub: " DOCKER_PASS
echo

# Se connecter à Docker Hub
echo "$DOCKER_PASS" | docker login --username "$DOCKER_USER" --password-stdin

# Tagger et pousser
docker tag "$IMAGE_NAME:$TAG" "$DOCKER_USER/$IMAGE_NAME:$TAG"
docker push "$DOCKER_USER/$IMAGE_NAME:$TAG"

# 4. Préparer les fichiers pour le cluster
echo -e "\n[4/4] PRÉPARATION DES FICHIERS"

# Créer un package
PACKAGE_DIR="cluster_package_$(date +%Y%m%d)"
mkdir -p "$PACKAGE_DIR"

# Copier les fichiers nécessaires
cp run_mpi.py "$PACKAGE_DIR/"
cp params.csv "$PACKAGE_DIR/"
cp submit_mpi_singularity.sbatch "$PACKAGE_DIR/"
cp requirements.txt "$PACKAGE_DIR/"

# Créer un README
cat > "$PACKAGE_DIR/README.md" << EOF
# Package pour Cluster HPC - Exercice 3 MPI

## Contenu
1. \`run_mpi.py\` - Script MPI principal
2. \`params.csv\` - Paramètres de simulation
3. \`submit_mpi_singularity.sbatch\` - Script SLURM avec Singularity
4. \`requirements.txt\` - Dépendances Python

## Image Docker
L'image Docker est disponible sur: \`docker://$DOCKER_USER/$IMAGE_NAME:$TAG\`

## Instructions d'exécution

### 1. Transférer les fichiers
\`\`\`bash
scp -r $PACKAGE_DIR $CLUSTER_USER@$CLUSTER_HOST:$CLUSTER_DIR
ssh $CLUSTER_USER@$CLUSTER_HOST
cd $CLUSTER_DIR/$PACKAGE_DIR
\`\`\`

### 2. Adapter le script SLURM
Éditez \`submit_mpi_singularity.sbatch\`:
- Modifiez \`DOCKER_IMAGE\` à la ligne 17
- Ajustez les modules (lignes 30-45)
- Ajustez la partition si nécessaire

### 3. Soumettre le job
\`\`\`bash
sbatch submit_mpi_singularity.sbatch
\`\`\`

### 4. Surveiller
\`\`\`bash
squeue -u \$USER
tail -f slurm_logs/job_<ID>.out
\`\`\`

## Vérifications
Sur le cluster, vérifiez que:
1. Singularity/Apptainer est disponible
2. OpenMPI est disponible
3. Vous avez les droits d'exécution
EOF

# Créer un script de transfert
cat > "transfer_to_cluster.sh" << EOF
#!/bin/bash
# Script de transfert vers le cluster

echo "Transfert vers le cluster..."
echo "Nom d'utilisateur: $CLUSTER_USER"
echo "Hôte: $CLUSTER_HOST"
echo "Répertoire: $CLUSTER_DIR"

# Copier les fichiers
scp -r "$PACKAGE_DIR" "$CLUSTER_USER@$CLUSTER_HOST:$CLUSTER_DIR"

echo ""
echo "[OK] Transfert terminé"
echo "Connectez-vous au cluster:"
echo "  ssh $CLUSTER_USER@$CLUSTER_HOST"
echo "Puis allez dans:"
echo "  cd $CLUSTER_DIR/$PACKAGE_DIR"
EOF

chmod +x "transfer_to_cluster.sh"

echo -e "\n[OK] PRÉPARATION TERMINÉE"
echo "[OK] Package créé: $PACKAGE_DIR/"
echo "[OK] Script de transfert: transfer_to_cluster.sh"
echo ""
echo "Prochaines étapes:"
echo "1. Exécutez: ./transfer_to_cluster.sh"
echo "2. Connectez-vous au cluster"
echo "3. Adaptez submit_mpi_singularity.sbatch"
echo "4. Soumettez avec: sbatch submit_mpi_singularity.sbatch"