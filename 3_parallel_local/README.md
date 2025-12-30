# 3_parallel_local

Goal: accelerate the sweep using local CPU cores by using the three approaches.

- Threading
- Multiprocessing
- MPI

Run:

```bash
python run_threads.py --params params.csv --workers auto --out-dir thread/
python run_parallel.py --params params.csv --workers auto --out-dir multiprocessing/
python run_mpi.py --params params.csv --workers auto --out-dir mpi/
```


## Note
Les dossiers de résultats volumineux (MPI, multiprocessing, tests de charge)
sont volontairement ignorés via `.gitignore`.
Seuls les résultats synthétiques (CSV, PNG) nécessaires à l’analyse sont versionnés.


# Avec 4 paramètres (démonstration)
python run_parallel.py --params params.csv --workers auto --out-dir multiprocessing/

# Avec 100 paramètres (performance réelle)
python run_parallel.py --params many_params.csv --workers auto --out-dir multiprocessing/ --plot



mpirun -n 4 --oversubscribe python run_mpi.py --params params.csv --out-dir mpi_results --plot

# 1. Vérifiez le nombre de cœurs
nproc
# Si ça retourne 2, alors vous avez 2 cœurs

# 2. Testez avec 2 processus (optimal pour votre machine)
mpirun -n 2 python run_mpi.py --params params.csv --out-dir mpi_optimal

# 3. Testez avec 4 processus en oversubscribe (pour la démo)
mpirun -n 4 --oversubscribe python run_mpi.py --params params.csv --out-dir mpi_demo --plot