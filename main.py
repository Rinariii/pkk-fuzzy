import os
import sys
import argparse

# Add current directory to path
project_root = os.path.dirname(os.path.abspath(__file__))
if project_root not in sys.path:
    sys.path.append(project_root)

def print_banner():
    banner = """
=============================================================================
Optimization of Fuzzy Traffic Signal Controller Using Genetic Algorithm
                    in SUMO Simulation Environment
=============================================================================
Computational Intelligence Research Project Pipeline Orchestrator
"""
    print(banner)

def run_pipeline(args):
    # Determine scenario to cluster mapping
    if args.use_dataset:
        dataset_dir = os.path.join(project_root, "dataset")
        rou_net_dir = os.path.join(dataset_dir, "rou", args.network)
        if not os.path.exists(rou_net_dir):
            sys.exit(f"Error: Network '{args.network}' folder not found under dataset/rou")
        available_clusters = [d for d in os.listdir(rou_net_dir) if os.path.isdir(os.path.join(rou_net_dir, d))]
        
        scenarios = ["low", "medium", "high"]
        scen_to_cluster = {}
        for scen in scenarios:
            if scen == "low" and "c0" in available_clusters:
                scen_to_cluster[scen] = "c0"
            elif scen == "high" and "c2" in available_clusters:
                scen_to_cluster[scen] = "c2"
            else:
                scen_to_cluster[scen] = "c1" if "c1" in available_clusters else (available_clusters[0] if available_clusters else "")
        
        # Pre-select route files for each scenario using the seed for consistency
        scen_route_files = {}
        import random as rand
        for scen in scenarios:
            cluster = scen_to_cluster[scen]
            cluster_dir = os.path.join(rou_net_dir, cluster)
            files = sorted([f for f in os.listdir(cluster_dir) if f.endswith(".rou.xml")])
            if not files:
                sys.exit(f"Error: No route files found in {cluster_dir}")
            rand.seed(args.seed)
            scen_route_files[scen] = rand.choice(files)
            
        print(f"\nRunning pipeline using dataset: Network={args.network}")
        for scen in scenarios:
            print(f"  Scenario {scen.upper()} -> Cluster: {scen_to_cluster[scen]}, Route File: {scen_route_files[scen]}")
    else:
        print("Initializing project directories and building network structure...")
        
        # 1. Build the SUMO network and default routes
        from network.build_network import build_network, generate_routes, write_sumocfg
        build_network()
        
        # Generate route files and sumocfgs for all 3 scenarios
        scenarios = ["low", "medium", "high"]
        for scen in scenarios:
            routes_file = os.path.join(project_root, "network", f"routes_{scen}.rou.xml")
            net_file = os.path.join(project_root, "network", "intersection.net.xml")
            sumocfg_file = os.path.join(project_root, "network", f"sumo_{scen}.sumocfg")
            
            generate_routes(routes_file, traffic_level=scen, seed=args.seed)
            write_sumocfg(sumocfg_file, net_file, routes_file)

    # 2. Run Genetic Algorithm optimization first
    from ga.ga_optimizer import optimize
    print("\n[Step 1/3] Running Genetic Algorithm Optimization...")
    if args.use_dataset:
        # Optimize on the medium traffic level cluster (using pre-selected route file)
        optimize(
            pop_size=args.pop, n_gen=args.gen, eval_duration=args.eval_duration,
            use_dataset=True, network=args.network, cluster=scen_to_cluster["medium"], route_file=scen_route_files["medium"]
        )
    else:
        optimize(pop_size=args.pop, n_gen=args.gen, eval_duration=args.eval_duration)

    # 3. Run all evaluations (Fixed-Time, Fuzzy, Fuzzy-GA) across all 3 scenarios
    from simulation.run_fixed import run_fixed_simulation
    from simulation.run_fuzzy import run_fuzzy_simulation
    from simulation.run_fuzzy_ga import run_fuzzy_ga_simulation
    
    print("\n[Step 2/3] Evaluating controllers across all traffic scenarios...")
    results_dir = os.path.join(project_root, "results")
    os.makedirs(results_dir, exist_ok=True)
    
    import pandas as pd
    
    all_results = []
    
    for scen in scenarios:
        print(f"\n--- Scenario: {scen.upper()} Traffic ---")
        
        # 3.1 Run Fixed-Time Baseline
        print("Running Fixed-Time baseline...")
        if args.use_dataset:
            res_fixed = run_fixed_simulation(
                traffic_level=scen, gui=args.gui, sim_duration=args.duration, seed=args.seed,
                use_dataset=True, network=args.network, cluster=scen_to_cluster[scen], route_file=scen_route_files[scen]
            )
        else:
            res_fixed = run_fixed_simulation(traffic_level=scen, gui=args.gui, sim_duration=args.duration, seed=args.seed)
        all_results.append(res_fixed)
        pd.DataFrame([res_fixed]).to_csv(os.path.join(results_dir, f"results_fixed_{scen}.csv"), index=False)
        
        # 3.2 Run Fuzzy Controller Baseline (Hand-tuned parameters)
        print("Running Fuzzy Controller (Hand-Tuned)...")
        if args.use_dataset:
            res_fuzzy = run_fuzzy_simulation(
                params=None, traffic_level=scen, gui=args.gui, sim_duration=args.duration, seed=args.seed, controller_name="Fuzzy",
                use_dataset=True, network=args.network, cluster=scen_to_cluster[scen], route_file=scen_route_files[scen]
            )
        else:
            res_fuzzy = run_fuzzy_simulation(params=None, traffic_level=scen, gui=args.gui, sim_duration=args.duration, seed=args.seed, controller_name="Fuzzy")
        all_results.append(res_fuzzy)
        pd.DataFrame([res_fuzzy]).to_csv(os.path.join(results_dir, f"results_fuzzy_{scen}.csv"), index=False)
        
        # 3.3 Run Fuzzy-GA Controller (GA Optimized parameters)
        print("Running GA-Optimized Fuzzy Controller...")
        if args.use_dataset:
            res_fuzzy_ga = run_fuzzy_ga_simulation(
                traffic_level=scen, gui=args.gui, sim_duration=args.duration, seed=args.seed, force_opt=False, pop=args.pop, gen=args.gen,
                use_dataset=True, network=args.network, cluster=scen_to_cluster[scen], route_file=scen_route_files[scen]
            )
        else:
            res_fuzzy_ga = run_fuzzy_ga_simulation(traffic_level=scen, gui=args.gui, sim_duration=args.duration, seed=args.seed, force_opt=False, pop=args.pop, gen=args.gen)
        all_results.append(res_fuzzy_ga)
        pd.DataFrame([res_fuzzy_ga]).to_csv(os.path.join(results_dir, f"results_fuzzy_ga_{scen}.csv"), index=False)
        
    # Compile all results into one csv
    df_all = pd.DataFrame(all_results)
    results_csv_filename = f"results_{args.network}.csv" if args.use_dataset else "results.csv"
    df_all.to_csv(os.path.join(results_dir, results_csv_filename), index=False)
    
    # 4. Generate comparison plots
    from plots.generate_plots import generate_plots_and_csv
    print("\n[Step 3/3] Generating performance visualization plots...")
    if args.use_dataset:
        generate_plots_and_csv(use_dataset=True, network=args.network)
    else:
        generate_plots_and_csv()
    
    print("\n=============================================================================")
    print("Pipeline Execution Completed Successfully!")
    print(f"All outputs, plots, and CSV reports have been saved to: {results_dir}")
    print("=============================================================================")

if __name__ == "__main__":
    print_banner()
    
    # Check if dataset directory exists to set default for use-dataset
    default_use_dataset = os.path.exists(os.path.join(project_root, "dataset"))
    
    parser = argparse.ArgumentParser(description="Orchestrator for Fuzzy Traffic Signal Controller Optimization.")
    parser.add_argument("--run-all", action="store_true", help="Run the entire research pipeline (compile net, optimize GA, evaluate all, generate plots)")
    parser.add_argument("--pop", type=int, default=30, help="Population size for GA optimization")
    parser.add_argument("--gen", type=int, default=20, help="Generations for GA optimization")
    parser.add_argument("--duration", type=int, default=3600, help="Duration for final evaluation simulation (seconds)")
    parser.add_argument("--eval-duration", type=int, default=900, help="Duration for GA evaluation simulation (seconds)")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for traffic and GA reproducibility")
    parser.add_argument("--gui", action="store_true", help="Run final evaluation simulations with SUMO GUI")
    parser.add_argument("--use-dataset", action="store_true", default=default_use_dataset, help="Run pipeline using dataset files")
    parser.add_argument("--network", type=str, default="net_single1", help="Network name from dataset")
    parser.add_argument("--cluster", type=str, default="c1", help="Cluster subdirectory for GA optimization")
    
    args = parser.parse_args()
    
    if args.run_all or (len(sys.argv) == 1):
        if len(sys.argv) == 1:
            print("No arguments provided. Running the entire pipeline by default...\n")
            args.run_all = True
        run_pipeline(args)
    else:
        parser.print_help()
