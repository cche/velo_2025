import csv
import random

def generate_params(n=100, filename="large_params.csv"):
    """Génère n lignes de paramètres aléatoires"""
    
    param_sets = []
    
    for i in range(n):
        # Varier la complexité
        steps = random.choice([10000, 20000, 30000, 50000, 100000])
        
        # Probabilités réalistes
        p1 = round(random.uniform(0.3, 0.7), 2)
        p2 = round(random.uniform(0.3, 0.7), 2)
        
        # Populations initiales variées
        init_mailly = random.randint(5, 20)
        init_moulin = random.randint(1, 10)
        
        # Seed unique
        seed = random.randint(1000, 9999)
        
        param_sets.append([steps, p1, p2, init_mailly, init_moulin, seed])
    
    # Écrire dans CSV
    with open(filename, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['steps', 'p1', 'p2', 'init_mailly', 'init_moulin', 'seed'])
        writer.writerows(param_sets)
    
    print(f" Généré {n} jeux de paramètres dans {filename}")
    print(f"   Première ligne: {param_sets[0]}")
    print(f"   Dernière ligne: {param_sets[-1]}")

if __name__ == "__main__":
    # Demander combien de lignes
    import sys
    if len(sys.argv) > 1:
        try:
            n = int(sys.argv[1])
            generate_params(n)
        except ValueError:
            print("Usage: python gen_params.py [nombre_de_lignes]")
            generate_params(100)  # Par défaut 100
    else:
        generate_params(100)
