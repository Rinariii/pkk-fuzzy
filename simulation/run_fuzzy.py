import os
import sys
import pandas as pd

# Add project root to path to allow imports
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.append(project_root)

from simulation.sim_utils import traci, get_sumo_binary, get_incoming_lanes, get_lanes_by_phase, ensure_network_and_routes
from evaluation.metrics import TrafficMetricsCollector
from fuzzy.fuzzy_controller import FuzzyTrafficController

def get_queue_and_waiting(lanes):
    """
    Compute average queue length and maximum waiting time on the specified lanes.
    """
    total_halting = 0
    max_waiting = 0.0
    
    for lane_id in lanes:
        try:
            total_halting += traci.lane.getLastStepHaltingNumber(lane_id)
            
            # Find maximum waiting time of vehicles on this lane
            veh_ids = traci.lane.getLastStepVehicleIDs(lane_id)
            for veh_id in veh_ids:
                waiting_time = traci.vehicle.getAccumulatedWaitingTime(veh_id)
                if waiting_time > max_waiting:
                    max_waiting = waiting_time
        except Exception:
            # Handle possible lane removal or TraCI errors
            pass
            
    avg_queue = total_halting / len(lanes) if lanes else 0.0
    return avg_queue, max_waiting

def is_green_phase(state):
    """
    Classify a phase state string as green.
    A phase is green if it contains 'G' or 'g' and no yellow 'Y' or 'y'.
    """
    return ('G' in state or 'g' in state) and not ('Y' in state or 'y' in state)

def run_fuzzy_simulation(params=None, traffic_level="medium", gui=False, sim_duration=3600, seed=42, controller_name="Fuzzy",
                         use_dataset=False, network="net_single1", cluster="c1", route_file=None):
    """
    Run a simulation with the Fuzzy Logic traffic signal controller.
    :param params: Parameter vector for fuzzy membership functions (33 floats). None uses defaults.
    :param traffic_level: 'low', 'medium', or 'high'
    :param gui: True to run with sumo-gui, False to run headless
    :param sim_duration: Simulation duration in seconds
    :param seed: Random seed for routes
    :param controller_name: Label for the controller ('Fuzzy' or 'Fuzzy-GA')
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
        "--waiting-time-memory", "1000",
        "--quit-on-end", "true"
    ]
    
    traci.start(cmd)
    
    # 4. Initialize fuzzy controller and metrics collector dynamically
    fuzzy_ctrl = FuzzyTrafficController(params)
    
    tls_ids = traci.trafficlight.getIDList()
    if not tls_ids:
        sys.exit("Error: No traffic lights found in the network!")
        
    incoming_lanes = []
    for tls_id in tls_ids:
        controlled = traci.trafficlight.getControlledLanes(tls_id)
        incoming_lanes.extend(controlled)
    incoming_lanes = list(dict.fromkeys(incoming_lanes))
    metrics = TrafficMetricsCollector(incoming_lanes)
    
    # Initialize states for each traffic light
    tls_states = {}
    for tls_id in tls_ids:
        all_phases = traci.trafficlight.getAllProgramLogics(tls_id)[0].phases
        green_phases = [i for i, p in enumerate(all_phases) if is_green_phase(p.state)]
        if not green_phases:
            green_phases = [0]
            
        # Start at the first green phase
        current_phase = green_phases[0]
        traci.trafficlight.setPhase(tls_id, current_phase)
        
        # Get green lanes for the first phase
        controlled_lanes = traci.trafficlight.getControlledLanes(tls_id)
        state_str = all_phases[current_phase].state
        green_lanes = list(dict.fromkeys([controlled_lanes[i] for i, char in enumerate(state_str) if char in ('G', 'g')]))
        
        # Calculate initial green duration
        avg_q, max_w = get_queue_and_waiting(green_lanes)
        green_duration = fuzzy_ctrl.compute_green_time(avg_q, max_w)
        phase_timer = int(round(green_duration))
        
        tls_states[tls_id] = {
            "current_phase": current_phase,
            "phase_timer": phase_timer,
            "green_phases": green_phases,
            "all_phases": all_phases,
            "controlled_lanes": controlled_lanes
        }
    
    # 5. Run simulation loop
    step = 0
    while traci.simulation.getMinExpectedNumber() > 0 and step < sim_duration:
        # Update each traffic light
        for tls_id, state_info in tls_states.items():
            state_info["phase_timer"] -= 1
            if state_info["phase_timer"] <= 0:
                all_phases = state_info["all_phases"]
                num_phases = len(all_phases)
                next_phase = (state_info["current_phase"] + 1) % num_phases
                traci.trafficlight.setPhase(tls_id, next_phase)
                
                state_info["current_phase"] = next_phase
                
                if next_phase not in state_info["green_phases"]:
                    # Transitional/yellow phase -> use default duration defined in SUMO
                    state_info["phase_timer"] = int(round(all_phases[next_phase].duration))
                else:
                    # Green phase -> compute dynamic duration using fuzzy controller
                    controlled_lanes = state_info["controlled_lanes"]
                    state_str = all_phases[next_phase].state
                    green_lanes = list(dict.fromkeys([controlled_lanes[i] for i, char in enumerate(state_str) if char in ('G', 'g')]))
                    avg_q, max_w = get_queue_and_waiting(green_lanes)
                    green_duration = fuzzy_ctrl.compute_green_time(avg_q, max_w)
                    state_info["phase_timer"] = int(round(green_duration))
                    
        # Step the simulation
        traci.simulationStep()
        
        # Update metrics
        current_time = traci.simulation.getTime()
        active_vehicles = traci.vehicle.getIDList()
        metrics.update(current_time, active_vehicles, traci)
        
        step += 1
        
    # 6. Close TraCI and get results
    traci.close()
    
    results = metrics.get_results()
    results["scenario"] = traffic_level
    results["controller"] = controller_name
    
    return results

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Run SUMO simulation with Fuzzy Logic controller.")
    parser.add_argument("--traffic", type=str, default="medium", choices=["low", "medium", "high"], help="Traffic scenario level")
    parser.add_argument("--gui", action="store_true", help="Run with SUMO GUI")
    parser.add_argument("--duration", type=int, default=3600, help="Simulation duration (seconds)")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for route generation")
    parser.add_argument("--use-dataset", action="store_true", help="Use dataset files")
    parser.add_argument("--network", type=str, default="net_single1", help="Network name from dataset")
    parser.add_argument("--cluster", type=str, default="c1", help="Cluster subdirectory")
    parser.add_argument("--route-file", type=str, default=None, help="Specific route file")
    args = parser.parse_args()
    
    print(f"Starting Fuzzy simulation (Traffic: {args.traffic}, Duration: {args.duration}s)...")
    results = run_fuzzy_simulation(
        params=None, 
        traffic_level=args.traffic, 
        gui=args.gui, 
        sim_duration=args.duration, 
        seed=args.seed,
        controller_name="Fuzzy",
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
            
    # Save results to csv in the results directory
    results_dir = os.path.join(project_root, "results")
    os.makedirs(results_dir, exist_ok=True)
    
    df = pd.DataFrame([results])
    output_path = os.path.join(results_dir, f"results_fuzzy_{args.traffic}.csv")
    df.to_csv(output_path, index=False)
    print(f"\nResults saved to {output_path}")
