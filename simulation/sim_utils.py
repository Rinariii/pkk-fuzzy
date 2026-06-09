import os
import sys

# Ensure SUMO_HOME is set and tools are in path
def setup_sumo_env():
    """Set up SUMO_HOME path and import traci."""
    if "SUMO_HOME" in os.environ:
        tools = os.path.join(os.environ["SUMO_HOME"], "tools")
        if tools not in sys.path:
            sys.path.append(tools)
    else:
        # Try common default paths on Windows
        default_paths = [
            r"C:\Program Files (x86)\Eclipse\Sumo",
            r"C:\Program Files\Eclipse\Sumo"
        ]
        sumo_found = False
        for path in default_paths:
            if os.path.exists(path):
                os.environ["SUMO_HOME"] = path
                tools = os.path.join(path, "tools")
                if tools not in sys.path:
                    sys.path.append(tools)
                sumo_found = True
                break
        
        if not sumo_found:
            sys.exit("Error: Please set the SUMO_HOME environment variable to your SUMO installation directory.")
            
    # Try importing traci
    try:
        import traci
        import sumolib
        return traci, sumolib
    except ImportError:
        sys.exit("Error: Could not import 'traci' or 'sumolib'. Ensure SUMO is correctly installed and in PATH.")

# Setup environment
traci, sumolib = setup_sumo_env()

def get_sumo_binary(gui=False):
    """Get path to the sumo or sumo-gui executable."""
    sumo_home = os.environ.get("SUMO_HOME")
    binary_name = "sumo-gui" if gui else "sumo"
    
    if sumo_home:
        binary = os.path.join(sumo_home, "bin", binary_name)
        if os.name == "nt":
            binary += ".exe"
        if os.path.exists(binary):
            return binary
            
    # Try finding in system path
    import shutil
    binary_path = shutil.which(binary_name)
    if binary_path:
        return binary_path
        
    return binary_name # Fallback to name directly

def get_incoming_lanes():
    """Return incoming lane IDs for the 4-way intersection."""
    # Based on our network design:
    return [
        "N2C_0", "N2C_1",
        "S2C_0", "S2C_1",
        "E2C_0", "E2C_1",
        "W2C_0", "W2C_1"
    ]

def get_lanes_by_phase(phase):
    """
    Return the incoming lanes that have the green light for the given phase.
    Phase 0: North-South Green (lanes: N2C, S2C)
    Phase 2: East-West Green (lanes: E2C, W2C)
    """
    if phase == 0:
        return ["N2C_0", "N2C_1", "S2C_0", "S2C_1"]
    elif phase == 2:
        return ["E2C_0", "E2C_1", "W2C_0", "W2C_1"]
    else:
        return []

def ensure_network_and_routes(traffic_level="medium", seed=42, use_dataset=False, network="net_single1", cluster="c1", route_file=None):
    """
    Ensure the SUMO network is compiled and routes file for the specific traffic level is generated.
    If use_dataset is True, dynamically generates a sumo config using dataset files.
    """
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    network_dir = os.path.join(project_root, "network")
    
    if use_dataset:
        dataset_dir = os.path.join(project_root, "dataset")
        
        # 1. Map scenario/traffic_level to cluster if needed
        # (This is handled in main.py, but we ensure robustness here)
        if traffic_level == "low" and not cluster:
            cluster = "c0"
        elif traffic_level == "high" and not cluster:
            cluster = "c2"
        elif not cluster:
            cluster = "c1"
            
        # 2. Check cluster dir in dataset
        rou_net_dir = os.path.join(dataset_dir, "rou", network)
        if not os.path.exists(rou_net_dir):
            sys.exit(f"Error: Dataset routing folder for network '{network}' not found at {rou_net_dir}")
            
        available_clusters = [d for d in os.listdir(rou_net_dir) if os.path.isdir(os.path.join(rou_net_dir, d))]
        if cluster not in available_clusters:
            # Fallback to c1 or whatever is available
            cluster = "c1" if "c1" in available_clusters else (available_clusters[0] if available_clusters else "")
            
        cluster_dir = os.path.join(rou_net_dir, cluster)
        if not os.path.exists(cluster_dir):
            sys.exit(f"Error: Cluster folder '{cluster}' not found at {cluster_dir}")
            
        # 3. Dynamic selection of route file if not provided
        if not route_file:
            files = sorted([f for f in os.listdir(cluster_dir) if f.endswith(".rou.xml")])
            if not files:
                sys.exit(f"Error: No route files found in {cluster_dir}")
            import random as rand
            rand.seed(seed)
            route_file = rand.choice(files)
            
        net_file = os.path.join(dataset_dir, "net", f"{network}.net.xml")
        full_route_file = os.path.join(cluster_dir, route_file)
        add_file = os.path.join(dataset_dir, "add", f"{network}.add.xml")
        
        if not os.path.exists(net_file):
            sys.exit(f"Error: Network file '{net_file}' not found.")
        if not os.path.exists(full_route_file):
            sys.exit(f"Error: Route file '{full_route_file}' not found.")
            
        # 4. Generate the sumo configuration file for the dataset run
        sumocfg_file = os.path.join(network_dir, f"sumo_dataset_{network}_{cluster}.sumocfg")
        
        # Use forward slashes for paths in sumocfg to avoid Windows path escaping issues
        net_val = net_file.replace("\\", "/")
        route_val = full_route_file.replace("\\", "/")
        
        additional_line = ""
        if os.path.exists(add_file):
            add_val = add_file.replace("\\", "/")
            additional_line = f'<additional-files value="{add_val}"/>'
            
        content = f"""<configuration>
    <input>
        <net-file value="{net_val}"/>
        <route-files value="{route_val}"/>
        {additional_line}
    </input>
    <time>
        <begin value="0"/>
        <end value="3600"/>
    </time>
    <processing>
        <time-to-teleport value="-1"/>
    </processing>
</configuration>
"""
        os.makedirs(os.path.dirname(sumocfg_file), exist_ok=True)
        with open(sumocfg_file, "w") as f:
            f.write(content)
            
        return sumocfg_file

    # Paths for standard generated single intersection
    net_file = os.path.join(network_dir, "intersection.net.xml")
    routes_file = os.path.join(network_dir, f"routes_{traffic_level}.rou.xml")
    sumocfg_file = os.path.join(network_dir, f"sumo_{traffic_level}.sumocfg")
    
    # 1. Compile network if it doesn't exist
    if not os.path.exists(net_file):
        print("Network file not found. Building network...")
        sys.path.append(network_dir)
        try:
            from build_network import build_network
            build_network()
        except ImportError:
            sys.exit("Error: Could not import build_network module to compile the network.")
            
    # 2. Generate routes for the specific traffic level if not present
    if not os.path.exists(routes_file):
        print(f"Routes file for level '{traffic_level}' not found. Generating...")
        sys.path.append(network_dir)
        try:
            from build_network import generate_routes
            generate_routes(routes_file, traffic_level=traffic_level, seed=seed)
        except ImportError:
            sys.exit("Error: Could not import generate_routes function to create vehicle files.")
            
    # 3. Create a configuration file if not present
    if not os.path.exists(sumocfg_file):
        try:
            from build_network import write_sumocfg
            write_sumocfg(sumocfg_file, net_file, routes_file)
        except ImportError:
            # Simple write if import fails
            content = f"""<configuration>
    <input>
        <net-file value="intersection.net.xml"/>
        <route-files value="{os.path.basename(routes_file)}"/>
    </input>
    <time>
        <begin value="0"/>
        <end value="3600"/>
    </time>
</configuration>
"""
            with open(sumocfg_file, "w") as f:
                f.write(content)
                
    return sumocfg_file
