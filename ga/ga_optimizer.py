import os
import sys
import random
import numpy as np
import json
import pandas as pd
from deap import base, creator, tools, algorithms

# Add project root to path to allow imports
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.append(project_root)

from simulation.run_fuzzy import run_fuzzy_simulation

# Set random seed for reproducibility
RANDOM_SEED = 42
random.seed(RANDOM_SEED)
np.random.seed(RANDOM_SEED)

# Default hand-tuned parameters (33 parameters)
DEFAULT_CHROMOSOME = [
    # Queue Length (low, med, high)
    0.0, 0.0, 30.0,
    15.0, 40.0, 65.0,
    50.0, 100.0, 100.0,
    # Waiting Time (short, med, long)
    0.0, 0.0, 40.0,
    20.0, 50.0, 80.0,
    60.0, 120.0, 120.0,
    # Green Time (vshort, short, med, long, vlong)
    10.0, 10.0, 20.0,
    12.0, 20.0, 32.0,
    25.0, 35.0, 45.0,
    38.0, 50.0, 58.0,
    50.0, 60.0, 60.0
]

# Create types for DEAP
if not hasattr(creator, "FitnessMin"):
    creator.create("FitnessMin", base.Fitness, weights=(-1.0,))
if not hasattr(creator, "Individual"):
    creator.create("Individual", list, fitness=creator.FitnessMin)

def init_individual(icls):
    """
    Initialize an individual by perturbing the default chromosome with Gaussian noise.
    Ensures that the initial population consists of functional, slightly modified fuzzy controllers.
    """
    ind = list(DEFAULT_CHROMOSOME)
    for i in range(len(ind)):
        # Apply Gaussian noise based on the parameter's universe range
        if i < 9:  # Queue bounds [0, 100]
            ind[i] += random.gauss(0, 5.0)
            ind[i] = max(0.0, min(100.0, ind[i]))
        elif i < 18:  # Waiting bounds [0, 120]
            ind[i] += random.gauss(0, 6.0)
            ind[i] = max(0.0, min(120.0, ind[i]))
        else:  # Green bounds [10, 60]
            ind[i] += random.gauss(0, 2.5)
            ind[i] = max(10.0, min(60.0, ind[i]))
    return icls(ind)

def evaluate(individual, eval_duration=900, use_dataset=False, network="net_single1", cluster="c1", route_file=None):
    """
    Fitness function: runs SUMO simulation and evaluates performance.
    fitness = average_waiting_time + 0.5 * average_queue_length
    We evaluate on 'medium' traffic with a fixed seed to reduce stochastic noise.
    """
    try:
        results = run_fuzzy_simulation(
            params=individual,
            traffic_level="medium",
            gui=False,
            sim_duration=eval_duration,
            seed=RANDOM_SEED,
            controller_name="Fuzzy-GA-Eval",
            use_dataset=use_dataset,
            network=network,
            cluster=cluster,
            route_file=route_file
        )
        
        avg_waiting = results["average_waiting_time"]
        avg_queue = results["average_queue_length"]
        
        # Calculate fitness
        fitness = avg_waiting + 0.5 * avg_queue
    except Exception as e:
        print(f"Error evaluating individual: {e}")
        # Severe penalty for failed simulation
        fitness = 9999.0
        
    return (fitness,)

def custom_mutate(individual, indpb=0.15):
    """
    Custom mutation function with bounded mutation steps tailored to each variable's range.
    """
    for i in range(len(individual)):
        if random.random() < indpb:
            if i < 9:  # Queue Length (0-100)
                individual[i] += random.gauss(0, 5.0)
                individual[i] = max(0.0, min(100.0, individual[i]))
            elif i < 18:  # Waiting Time (0-120)
                individual[i] += random.gauss(0, 6.0)
                individual[i] = max(0.0, min(120.0, individual[i]))
            else:  # Green Time (10-60)
                individual[i] += random.gauss(0, 2.5)
                individual[i] = max(10.0, min(60.0, individual[i]))
    return (individual,)

def setup_toolbox(eval_duration=900, use_dataset=False, network="net_single1", cluster="c1", route_file=None):
    """Set up the DEAP toolbox with GA operators."""
    toolbox = base.Toolbox()
    
    # Registration of generators
    toolbox.register("individual", init_individual, creator.Individual)
    toolbox.register("population", tools.initRepeat, list, toolbox.individual)
    
    # Registration of operators
    toolbox.register("evaluate", evaluate, eval_duration=eval_duration,
                     use_dataset=use_dataset, network=network, cluster=cluster, route_file=route_file)
    toolbox.register("mate", tools.cxTwoPoint)
    toolbox.register("mutate", custom_mutate, indpb=0.15)
    toolbox.register("select", tools.selTournament, tournsize=3)
    
    return toolbox

def optimize(pop_size=30, n_gen=20, eval_duration=900, use_dataset=False, network="net_single1", cluster="c1", route_file=None):
    """
    Run Genetic Algorithm optimization.
    """
    print(f"Setting up GA Optimization (Pop Size: {pop_size}, Generations: {n_gen}, Eval Duration: {eval_duration}s)...")
    toolbox = setup_toolbox(
        eval_duration=eval_duration,
        use_dataset=use_dataset, network=network, cluster=cluster, route_file=route_file
    )
    
    # Create population
    pop = toolbox.population(n=pop_size)
    
    # Evaluate the initial population
    print("Evaluating initial population...")
    invalid_ind = [ind for ind in pop if not ind.fitness.valid]
    fitnesses = list(map(toolbox.evaluate, invalid_ind))
    for ind, fit in zip(invalid_ind, fitnesses):
        ind.fitness.values = fit
        
    # Hall of Fame to keep track of the best individual
    hof = tools.HallOfFame(1)
    hof.update(pop)
    
    # Stats to log progress
    stats = tools.Statistics(lambda ind: ind.fitness.values[0])
    stats.register("min", np.min)
    stats.register("avg", np.mean)
    stats.register("max", np.max)
    
    # Track logs manually to export to CSV
    history = []
    
    # Run the generations
    for gen in range(1, n_gen + 1):
        print(f"\n--- Generation {gen}/{n_gen} ---")
        
        # Select the next generation individuals
        offspring = toolbox.select(pop, len(pop))
        offspring = list(map(toolbox.clone, offspring))
        
        # Apply crossover and mutation
        # Crossover (probability CXPB = 0.5)
        for child1, child2 in zip(offspring[::2], offspring[1::2]):
            if random.random() < 0.5:
                toolbox.mate(child1, child2)
                del child1.fitness.values
                del child2.fitness.values
                
        # Mutation (probability MUTPB = 0.2)
        for mutant in offspring:
            if random.random() < 0.2:
                toolbox.mutate(mutant)
                del mutant.fitness.values
                
        # Evaluate offspring with invalid fitness
        invalid_ind = [ind for ind in offspring if not ind.fitness.valid]
        fitnesses = list(map(toolbox.evaluate, invalid_ind))
        for ind, fit in zip(invalid_ind, fitnesses):
            ind.fitness.values = fit
            
        # Replace population with offspring
        pop[:] = offspring
        
        # Update Hall of Fame
        hof.update(pop)
        
        # Record stats
        record = stats.compile(pop)
        print(f"Gen {gen}: Min Fitness = {record['min']:.2f}, Avg Fitness = {record['avg']:.2f}")
        
        history.append({
            "generation": gen,
            "min_fitness": record["min"],
            "avg_fitness": record["avg"],
            "max_fitness": record["max"]
        })
        
    best_ind = hof[0]
    print(f"\nGA Optimization Complete!")
    print(f"Best Fitness achieved: {best_ind.fitness.values[0]:.2f}")
    
    # Save best parameters
    results_dir = os.path.join(project_root, "results")
    os.makedirs(results_dir, exist_ok=True)
    
    params_filename = f"best_params_{network}.json" if use_dataset else "best_params.json"
    best_params_path = os.path.join(results_dir, params_filename)
    with open(best_params_path, "w") as f:
        json.dump(list(best_ind), f, indent=4)
    print(f"Best parameters saved to {best_params_path}")
    
    # Save history to CSV
    history_df = pd.DataFrame(history)
    history_filename = f"ga_convergence_{network}.csv" if use_dataset else "ga_convergence.csv"
    history_path = os.path.join(results_dir, history_filename)
    history_df.to_csv(history_path, index=False)
    print(f"Convergence history saved to {history_path}")
    
    return list(best_ind)

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Optimize fuzzy membership functions using DEAP.")
    parser.add_argument("--pop", type=int, default=30, help="Population size")
    parser.add_argument("--gen", type=int, default=20, help="Number of generations")
    parser.add_argument("--eval-duration", type=int, default=900, help="Duration of evaluation simulation")
    parser.add_argument("--use-dataset", action="store_true", help="Use dataset files")
    parser.add_argument("--network", type=str, default="net_single1", help="Network name from dataset")
    parser.add_argument("--cluster", type=str, default="c1", help="Cluster subdirectory")
    parser.add_argument("--route-file", type=str, default=None, help="Specific route file")
    args = parser.parse_args()
    
    optimize(
        pop_size=args.pop, n_gen=args.gen, eval_duration=args.eval_duration,
        use_dataset=args.use_dataset, network=args.network, cluster=args.cluster, route_file=args.route_file
    )
