import os
import sys
import json
import pandas as pd

# Add project root to path to allow imports
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.append(project_root)

from simulation.run_fuzzy import run_fuzzy_simulation
from ga.ga_optimizer import optimize

def run_fuzzy_ga_simulation(traffic_level="medium", gui=False, sim_duration=3600, seed=42, force_opt=False, pop=30, gen=20,
                            use_dataset=False, network="net_single1", cluster="c1", route_file=None):
    """
    Run a simulation with the Genetic-Algorithm optimized Fuzzy controller.
    :param traffic_level: 'low', 'medium', or 'high'
    :param gui: True to run with sumo-gui, False to run headless
    :param sim_duration: Simulation duration in seconds
    :param seed: Random seed for routes
    :param force_opt: True to force GA re-optimization even if parameters exist
    :param pop: Population size for GA
    :param gen: Generation count for GA
    :return: Dict of evaluation metrics
    """
    results_dir = os.path.join(project_root, "results")
    params_filename = f"best_params_{network}.json" if use_dataset else "best_params.json"
    best_params_path = os.path.join(results_dir, params_filename)
    
    # 1. Run GA optimization if needed
    if force_opt or not os.path.exists(best_params_path):
        print("Optimized parameters not found or optimization forced. Running GA optimization...")
        best_params = optimize(
            pop_size=pop, n_gen=gen, eval_duration=900,
            use_dataset=use_dataset, network=network, cluster=cluster, route_file=route_file
        )
    else:
        print(f"Loading pre-optimized parameters from: {best_params_path}")
        with open(best_params_path, "r") as f:
            best_params = json.load(f)
            
    # 2. Run simulation with best parameters
    print(f"Running simulation with GA-optimized Fuzzy controller (Traffic: {traffic_level}, Duration: {sim_duration}s)...")
    results = run_fuzzy_simulation(
        params=best_params,
        traffic_level=traffic_level,
        gui=gui,
        sim_duration=sim_duration,
        seed=seed,
        controller_name="Fuzzy-GA",
        use_dataset=use_dataset,
        network=network,
        cluster=cluster,
        route_file=route_file
    )
    
    return results

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Run SUMO simulation with GA-optimized Fuzzy controller.")
    parser.add_argument("--traffic", type=str, default="medium", choices=["low", "medium", "high"], help="Traffic scenario level")
    parser.add_argument("--gui", action="store_true", help="Run with SUMO GUI")
    parser.add_argument("--duration", type=int, default=3600, help="Simulation duration (seconds)")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for route generation")
    parser.add_argument("--force-opt", action="store_true", help="Force GA optimization to run first")
    parser.add_argument("--pop", type=int, default=30, help="Population size for GA")
    parser.add_argument("--gen", type=int, default=20, help="Number of generations for GA")
    parser.add_argument("--use-dataset", action="store_true", help="Use dataset files")
    parser.add_argument("--network", type=str, default="net_single1", help="Network name from dataset")
    parser.add_argument("--cluster", type=str, default="c1", help="Cluster subdirectory")
    parser.add_argument("--route-file", type=str, default=None, help="Specific route file")
    args = parser.parse_args()
    
    results = run_fuzzy_ga_simulation(
        traffic_level=args.traffic,
        gui=args.gui,
        sim_duration=args.duration,
        seed=args.seed,
        force_opt=args.force_opt,
        pop=args.pop,
        gen=args.gen,
        use_dataset=args.use_dataset,
        network=args.network,
        cluster=args.cluster,
        route_file=args.route_file
    )
    
    print("\n--- Simulation Results ---")
    for k, v in results.items():
        if isinstance(v, float):
            print(f"{k.replace('_', ' ').title()}: {v:.2f}")
        else:
            print(f"{k.replace('_', ' ').title()}: {v}")
            
    # Save results to csv
    results_dir = os.path.join(project_root, "results")
    os.makedirs(results_dir, exist_ok=True)
    
    df = pd.DataFrame([results])
    output_path = os.path.join(results_dir, f"results_fuzzy_ga_{args.traffic}.csv")
    df.to_csv(output_path, index=False)
    print(f"\nResults saved to {output_path}")
