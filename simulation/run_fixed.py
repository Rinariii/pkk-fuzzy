import os
import sys
import pandas as pd

# Add project root to path to allow imports
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.append(project_root)

from simulation.sim_utils import traci, get_sumo_binary, get_incoming_lanes, ensure_network_and_routes
from evaluation.metrics import TrafficMetricsCollector

def run_fixed_simulation(traffic_level="medium", gui=False, sim_duration=3600, seed=42,
                         use_dataset=False, network="net_single1", cluster="c1", route_file=None):
    """
    Run a simulation with the baseline fixed-time controller.
    :param traffic_level: 'low', 'medium', or 'high'
    :param gui: True to run with sumo-gui, False to run headless
    :param sim_duration: Simulation duration in seconds
    :param seed: Random seed for routes
    :return: Dict of evaluation metrics
    """
    # 1. Ensure network and route files are built
    sumocfg_file = ensure_network_and_routes(
        traffic_level=traffic_level, seed=seed,
        use_dataset=use_dataset, network=network, cluster=cluster, route_file=route_file
    )
    
    # 2. Get sumo binary path
    sumo_binary = get_sumo_binary(gui)
    
    # 3. Start TraCI
    cmd = [
        sumo_binary,
        "-c", sumocfg_file,
        "--no-warnings", "true",
        "--waiting-time-memory", "1000",  # Retain waiting memory for accurate TraCI stats
        "--quit-on-end", "true"
    ]
    
    traci.start(cmd)
    
    # 4. Initialize metrics collector dynamically based on all traffic lights
    tls_ids = traci.trafficlight.getIDList()
    incoming_lanes = []
    for tls_id in tls_ids:
        controlled = traci.trafficlight.getControlledLanes(tls_id)
        incoming_lanes.extend(controlled)
    incoming_lanes = list(dict.fromkeys(incoming_lanes))
    metrics = TrafficMetricsCollector(incoming_lanes)
    
    # 5. Run simulation loop
    step = 0
    while traci.simulation.getMinExpectedNumber() > 0 and step < sim_duration:
        traci.simulationStep()
        
        # Get simulation time and active vehicle list
        current_time = traci.simulation.getTime()
        active_vehicles = traci.vehicle.getIDList()
        
        # Update metrics collector
        metrics.update(current_time, active_vehicles, traci)
        
        step += 1
        
    # 6. Close TraCI and get results
    traci.close()
    
    results = metrics.get_results()
    results["scenario"] = traffic_level
    results["controller"] = "Fixed-Time"
    
    return results

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Run SUMO simulation with fixed-time controller.")
    parser.add_argument("--traffic", type=str, default="medium", choices=["low", "medium", "high"], help="Traffic scenario level")
    parser.add_argument("--gui", action="store_true", help="Run with SUMO GUI")
    parser.add_argument("--duration", type=int, default=3600, help="Simulation duration (seconds)")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for route generation")
    parser.add_argument("--use-dataset", action="store_true", help="Use dataset files")
    parser.add_argument("--network", type=str, default="net_single1", help="Network name from dataset")
    parser.add_argument("--cluster", type=str, default="c1", help="Cluster subdirectory")
    parser.add_argument("--route-file", type=str, default=None, help="Specific route file")
    args = parser.parse_args()
    
    print(f"Starting Fixed-Time simulation (Traffic: {args.traffic}, Duration: {args.duration}s)...")
    results = run_fixed_simulation(
        traffic_level=args.traffic, gui=args.gui, sim_duration=args.duration, seed=args.seed,
        use_dataset=args.use_dataset, network=args.network, cluster=args.cluster, route_file=args.route_file
    )
    
    print("\n--- Simulation Results ---")
    for k, v in results.items():
        if isinstance(v, float):
            print(f"{k.replace('_', ' ').title()}: {v:.2f}")
        else:
            print(f"{k.replace('_', ' ').title()}: {v}")
            
    # Save results to csv in the results directory
    results_dir = os.path.join(project_root, "results")
    os.makedirs(results_dir, exist_ok=True)
    
    df = pd.DataFrame([results])
    output_path = os.path.join(results_dir, f"results_fixed_{args.traffic}.csv")
    df.to_csv(output_path, index=False)
    print(f"\nResults saved to {output_path}")
