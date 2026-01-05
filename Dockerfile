FROM continuumio/miniconda3

WORKDIR /app

# Copie UNIQUEMENT environment.yml d'abord (cache Docker)
COPY environment.yml .

# Création de l'environnement conda
RUN conda env create -f environment.yml

# Copie du reste du projet
COPY . .

# Utiliser l'environnement conda par défaut
SHELL ["conda", "run", "-n", "velo_env", "/bin/bash", "-c"]

CMD ["python", "1_basic_single_sim/run_single.py"]