# Dockerfile.mpi
FROM python:3.12-bullseye-slim

ENV DEBIAN_FRONTEND=noninteractive \
    OMPI_MCA_btl_vader_single_copy_mechanism=none

# Installer MPI et dépendances système
RUN apt-get update && apt-get install -y \
    build-essential \
    libopenmpi-dev \
    openmpi-bin \
    libgl1 \
    libglib2.0-0 \
    libfreetype6-dev \
    libpng-dev \
    wget \
    git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copier requirements d'abord pour meilleure utilisation du cache
COPY requirements.txt .

# Installer les dépendances Python
RUN pip install --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt \
    && pip install mpi4py

# Copier le code source
COPY . .

# Définir les variables d'environnement pour MPI
ENV PYTHONPATH=/app \
    OMPI_ALLOW_RUN_AS_ROOT=1 \
    OMPI_ALLOW_RUN_AS_ROOT_CONFIRM=1

# Commande par défaut
CMD ["python", "--version"]
