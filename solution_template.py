from pysat.solvers import Glucose3
import random

# --- FONCTIONS UTILITAIRES ---

def get_var(r, c, t, M, N):
    """Mappe (row, col, time) vers un entier unique > 0."""
    return t * (M * N) + r * N + c + 1

def get_coords(var, M, N):
    """Inverse du mapping : entier -> (row, col, time)."""
    v = var - 1
    t = v // (M * N)
    rem = v % (M * N)
    r = rem // N
    c = rem % N
    return r, c, t

def get_valid_moves(r, c, M, N):
    """Retourne la liste des coordonnées voisines valides pour un cavalier."""
    moves = [
        (r - 2, c - 1), (r - 2, c + 1),
        (r - 1, c - 2), (r - 1, c + 2),
        (r + 1, c - 2), (r + 1, c + 2),
        (r + 2, c - 1), (r + 2, c + 1)
    ]
    valid = []
    for rr, cc in moves:
        if 0 <= rr < M and 0 <= cc < N:
            valid.append((rr, cc))
    return valid

def generate_cnf(M, N, i0=None, j0=None):
    """
    Génère les clauses CNF de base pour le problème.
    Retourne (clauses, mapping_info).
    i0, j0 sont optionnels (pour Q3 on ne fixe pas le départ).
    """
    clauses = []
    
    # 1. À chaque instant t, le cavalier est sur exactement une case.
    for t in range(M * N):
        # Au moins une case
        clauses.append([get_var(r, c, t, M, N) for r in range(M) for c in range(N)])
        
        # Au plus une case (Paire par paire)
        # Note: Pour l'efficacité sur 8x8, c'est la partie lourde.
        cells = [(r, c) for r in range(M) for c in range(N)]
        for i in range(len(cells)):
            for j in range(i + 1, len(cells)):
                r1, c1 = cells[i]
                r2, c2 = cells[j]
                clauses.append([-get_var(r1, c1, t, M, N), -get_var(r2, c2, t, M, N)])

    # 2. Chaque case est visitée exactement une fois.
    for r in range(M):
        for c in range(N):
            # Au moins une fois
            clauses.append([get_var(r, c, t, M, N) for t in range(M * N)])
            
            # Au plus une fois
            for t1 in range(M * N):
                for t2 in range(t1 + 1, M * N):
                    clauses.append([-get_var(r, c, t1, M, N), -get_var(r, c, t2, M, N)])

    # 3. Contraintes de mouvement (Validité).
    # Si à l'instant t on est en (r,c), alors à t+1 on doit être dans un voisin.
    for t in range(M * N - 1):
        for r in range(M):
            for c in range(N):
                # Clause: NOT(X_r,c,t) OR (Voisins à t+1...)
                current_var = get_var(r, c, t, M, N)
                neighbors = get_valid_moves(r, c, M, N)
                clause = [-current_var]
                for (nr, nc) in neighbors:
                    clause.append(get_var(nr, nc, t + 1, M, N))
                clauses.append(clause)

    # 4. Position initiale (si spécifiée)
    if i0 is not None and j0 is not None:
        clauses.append([get_var(i0, j0, 0, M, N)])

    return clauses

# --- QUESTIONS ---

def parse_solution(model, M, N):
    """Transforme le modèle booléen en grille de solution."""
    if not model:
        return [[-1]*N for _ in range(M)]
    
    sol = [[-1]*N for _ in range(M)]
    for val in model:
        if val > 0:
            r, c, t = get_coords(val, M, N)
            sol[r][c] = t
    return sol

def question1(M, N, i0, j0):
    solver = Glucose3()
    
    # Génération des clauses
    clauses = generate_cnf(M, N, i0, j0)
    for c in clauses:
        solver.add_clause(c)
    
    is_sat = solver.solve()
    solution = []
    variables = [] # Liste de toutes les vars utilisées (pour debug/info)
    
    if is_sat:
        model = solver.get_model()
        solution = parse_solution(model, M, N)
        # On stocke juste les IDs des variables positives pour référence
        variables = [v for v in model if v > 0]
    else:
        solution = parse_solution(None, M, N)
        
    # Note: L'énoncé demande de renvoyer 'variables' comme "la liste des variables utilisées".
    # Dans pysat, ce sont implicitement les entiers 1..max_var.
    # Ici, nous retournons le mapping complet ou juste le max index si nécessaire.
    # Pour respecter la signature et l'esprit :
    variables = list(range(1, M*N*M*N + 1))
    
    return solution, solver, variables


def question3():
    # M=3, N=4, Count solutions, start not imposed.
    M, N = 3, 4
    solver = Glucose3()
    
    # Générer CNF sans fixer le départ
    clauses = generate_cnf(M, N, i0=None, j0=None)
    for c in clauses:
        solver.add_clause(c)
        
    nb_sol = 0
    while solver.solve():
        nb_sol += 1
        model = solver.get_model()
        
        # Créer une clause bloquante pour ne pas retrouver exactement la même solution
        # Une solution est définie par la séquence de positions.
        # On bloque la conjonction des variables VRAIES actuelles.
        blocking_clause = [-v for v in model if v > 0]
        solver.add_clause(blocking_clause)
        
    return nb_sol

def question4():
    # M=3, N=4, Count solutions up to symmetry
    M, N = 3, 4
    solver = Glucose3()
    clauses = generate_cnf(M, N, i0=None, j0=None)
    for c in clauses:
        solver.add_clause(c)
    
    solutions_found = [] # Liste de listes (trajectoires)
    
    while solver.solve():
        model = solver.get_model()
        
        # Extraire la trajectoire : liste de (r,c) triée par t
        path = [None] * (M*N)
        true_vars = [v for v in model if v > 0]
        blocking_clause = [-v for v in true_vars]
        solver.add_clause(blocking_clause) # Toujours bloquer pour avancer
        
        for v in true_vars:
            r, c, t = get_coords(v, M, N)
            path[t] = (r, c)
            
        # Vérification des symétries
        # Générer toutes les variantes symétriques de ce chemin
        # Symétries du rectangle 3x4 : Identité, Miroir Vertical (x), Miroir Horizontal (y), Rotation centrale (180°)
        
        is_new = True
        
        # Transformations
        # Original: (r, c)
        # Vert Mirror (axe milieu colonnes): (r, N-1-c)
        # Horz Mirror (axe milieu lignes): (M-1-r, c)
        # Central (Rot 180): (M-1-r, N-1-c)
        
        transforms = []
        # 1. Identity
        transforms.append(tuple(path))
        # 2. Vertical Mirror
        transforms.append(tuple([(r, N - 1 - c) for (r, c) in path]))
        # 3. Horizontal Mirror
        transforms.append(tuple([(M - 1 - r, c) for (r, c) in path]))
        # 4. Central Point
        transforms.append(tuple([(M - 1 - r, N - 1 - c) for (r, c) in path]))
        
        # Vérifier si l'une de ces transformations a déjà été vue
        for t_path in transforms:
            if t_path in solutions_found:
                is_new = False
                break
        
        if is_new:
            solutions_found.append(tuple(path))

    return len(solutions_found)

def question5(M, N,i0,j0):
	# 1. Obtenir une solution initiale S
    sol_grid, solver_initial, _ = question1(M, N, i0, j0)
    
    if sol_grid[0][0] == -1:
        return [] # Pas de solution
    
    # Extraire la trajectoire S sous forme de contraintes [(t, r, c)]
    # S est unique si on force toutes les positions.
    initial_constraints = []
    for r in range(M):
        for c in range(N):
            t = sol_grid[r][c]
            initial_constraints.append((t, r, c))
    
    # On mélange pour la "fairness"
    random.shuffle(initial_constraints)
    
    # Algorithme de minimisation (deletion-based)
    # On commence avec l'ensemble complet (qui garantit l'unicité).
    # On essaie d'enlever un élément. Si l'unicité est préservée, on le jette.
    
    final_constraints = list(initial_constraints)
    
    # Pour vérifier l'unicité efficacement :
    # On crée une instance SAT avec les règles du jeu + les contraintes qu'on garde.
    # On cherche UNE solution (ce sera S).
    # On ajoute une clause bloquant S.
    # Si UNSAT -> S est unique. Si SAT -> S n'est pas unique.
    
    # Optimisation : On ne recharge pas toutes les règles du jeu à chaque fois.
    # On peut utiliser des assumptions ou recréer le solver. Recréer est plus sûr pour éviter les effets de bord dans cette API simple.
    
    base_clauses = generate_cnf(M, N, i0, j0)
    
    # On itère sur une copie pour pouvoir modifier final_constraints
    for constr in list(final_constraints):
        # On tente de retirer 'constr'
        candidate_set = [c for c in final_constraints if c != constr]
        
        # Vérifions si candidate_set suffit à garantir l'unicité
        # 1. Construire solver
        check_solver = Glucose3()
        for c in base_clauses:
            check_solver.add_clause(c)
            
        # 2. Ajouter les contraintes candidates (Unit clauses)
        for (t, r, c) in candidate_set:
            check_solver.add_clause([get_var(r, c, t, M, N)])
            
        # 3. Chercher la première solution (normalement c'est notre S original)
        if check_solver.solve():
            model = check_solver.get_model()
            
            # 4. Bloquer cette solution
            blocking = [-v for v in model if v > 0]
            check_solver.add_clause(blocking)
            
            # 5. Chercher une DEUXIÈME solution
            if not check_solver.solve():
                # Pas de seconde solution -> L'unicité est préservée sans 'constr'
                final_constraints.remove(constr)
            else:
                # Une autre solution existe -> 'constr' était nécessaire
                pass
        else:
            # Cela ne devrait pas arriver si S était valide au départ
            pass
            
        check_solver.delete()

    return final_constraints
		



