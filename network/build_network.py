import os
import subprocess
import sys
import random

def get_netconvert_binary():
    """Locate the netconvert executable from SUMO_HOME or system PATH."""
    if "SUMO_HOME" in os.environ:
        netconvert = os.path.join(os.environ["SUMO_HOME"], "bin", "netconvert")
        if os.name == "nt":
            netconvert += ".exe"
        if os.path.exists(netconvert):
            return netconvert
    
    # Try finding it in path
    import shutil
    netconvert_path = shutil.which("netconvert")
    if netconvert_path:
        return netconvert_path
        
    return None

def write_nodes(nod_file):
    """Write nodes XML file."""
    content = """<nodes xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="http://sumo.dlr.de/xsd/nodes_file.xsd">
    <node id="C" x="0.0" y="0.0" type="traffic_light" tl="C"/>
    <node id="N" x="0.0" y="300.0" type="priority"/>
    <node id="S" x="0.0" y="-300.0" type="priority"/>
    <node id="E" x="300.0" y="0.0" type="priority"/>
    <node id="W" x="-300.0" y="0.0" type="priority"/>
</nodes>
"""
    with open(nod_file, "w") as f:
        f.write(content)
    print(f"Created: {nod_file}")

def write_edges(edg_file):
    """Write edges XML file."""
    content = """<edges xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="http://sumo.dlr.de/xsd/edges_file.xsd">
    <!-- Incoming edges -->
    <edge id="N2C" from="N" to="C" priority="2" numLanes="2" speed="13.89"/>
    <edge id="S2C" from="S" to="C" priority="2" numLanes="2" speed="13.89"/>
    <edge id="E2C" from="E" to="C" priority="2" numLanes="2" speed="13.89"/>
    <edge id="W2C" from="W" to="C" priority="2" numLanes="2" speed="13.89"/>
    
    <!-- Outgoing edges -->
    <edge id="C2N" from="C" to="N" priority="2" numLanes="2" speed="13.89"/>
    <edge id="C2S" from="C" to="S" priority="2" numLanes="2" speed="13.89"/>
    <edge id="C2E" from="C" to="E" priority="2" numLanes="2" speed="13.89"/>
    <edge id="C2W" from="C" to="W" priority="2" numLanes="2" speed="13.89"/>
</edges>
"""
    with open(edg_file, "w") as f:
        f.write(content)
    print(f"Created: {edg_file}")

def write_connections(con_file):
    """Write connections XML file."""
    content = """<connections xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="http://sumo.dlr.de/xsd/connections_file.xsd">
    <!-- North incoming -->
    <connection from="N2C" to="C2W" fromLane="0" toLane="0"/> <!-- Right turn -->
    <connection from="N2C" to="C2S" fromLane="0" toLane="0"/> <!-- Straight -->
    <connection from="N2C" to="C2E" fromLane="1" toLane="1"/> <!-- Left turn -->
    
    <!-- South incoming -->
    <connection from="S2C" to="C2E" fromLane="0" toLane="0"/> <!-- Right turn -->
    <connection from="S2C" to="C2N" fromLane="0" toLane="0"/> <!-- Straight -->
    <connection from="S2C" to="C2W" fromLane="1" toLane="1"/> <!-- Left turn -->
    
    <!-- East incoming -->
    <connection from="E2C" to="C2N" fromLane="0" toLane="0"/> <!-- Right turn -->
    <connection from="E2C" to="C2W" fromLane="0" toLane="0"/> <!-- Straight -->
    <connection from="E2C" to="C2S" fromLane="1" toLane="1"/> <!-- Left turn -->
    
    <!-- West incoming -->
    <connection from="W2C" to="C2S" fromLane="0" toLane="0"/> <!-- Right turn -->
    <connection from="W2C" to="C2E" fromLane="0" toLane="0"/> <!-- Straight -->
    <connection from="W2C" to="C2N" fromLane="1" toLane="1"/> <!-- Left turn -->
</connections>
"""
    with open(con_file, "w") as f:
        f.write(content)
    print(f"Created: {con_file}")

def write_traffic_light_program(tld_file):
    """Write traffic light program definitions."""
    # We define a 4-phase traffic light system at center node 'C' with 12 connections
    # Phase 0: North-South Green (N2C, S2C green; E2C, W2C red)
    # Phase 1: North-South Yellow
    # Phase 2: East-West Green (E2C, W2C green; N2C, S2C red)
    # Phase 3: East-West Yellow
    content = """<additional xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="http://sumo.dlr.de/xsd/additional_file.xsd">
    <tlLogic id="C" type="static" programID="0" offset="0">
        <!-- Phase 0: North-South Green -->
        <phase duration="35" state="GGGrrrGGGrrr"/>
        <!-- Phase 1: North-South Yellow -->
        <phase duration="5"  state="yyyrrryyyrrr"/>
        <!-- Phase 2: East-West Green -->
        <phase duration="35" state="rrrGGGrrrGGG"/>
        <!-- Phase 3: East-West Yellow -->
        <phase duration="5"  state="rrryyyrrryyy"/>
    </tlLogic>
</additional>
"""
    with open(tld_file, "w") as f:
        f.write(content)
    print(f"Created: {tld_file}")

def generate_routes(routes_file, traffic_level="medium", seed=42):
    """Generate random vehicle routes based on traffic level."""
    random.seed(seed)
    
    # Define flows based on traffic level (vehicles per hour)
    if traffic_level == "low":
        flow_rate = 200 # vehicles per hour per incoming road
    elif traffic_level == "high":
        flow_rate = 800
    else: # medium
        flow_rate = 450
        
    sim_duration = 3600 # 1 hour of traffic generation
    
    # Write route file
    with open(routes_file, "w") as f:
        f.write("""<routes xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="http://sumo.dlr.de/xsd/routes_file.xsd">
    <!-- Vehicle types -->
    <vType id="car" accel="2.6" decel="4.5" sigma="0.5" length="5.0" minGap="2.5" maxSpeed="13.89" speedFactor="1.0" speedDev="0.1"/>
    
    <!-- Routes -->
    <!-- North incoming -->
    <route id="N_W" edges="N2C C2W"/>
    <route id="N_S" edges="N2C C2S"/>
    <route id="N_E" edges="N2C C2E"/>
    
    <!-- South incoming -->
    <route id="S_E" edges="S2C C2E"/>
    <route id="S_N" edges="S2C C2N"/>
    <route id="S_W" edges="S2C C2W"/>
    
    <!-- East incoming -->
    <route id="E_N" edges="E2C C2N"/>
    <route id="E_W" edges="E2C C2W"/>
    <route id="E_S" edges="E2C C2S"/>
    
    <!-- West incoming -->
    <route id="W_S" edges="W2C C2S"/>
    <route id="W_E" edges="W2C C2E"/>
    <route id="W_N" edges="W2C C2N"/>
""")
        
        # We will generate vehicle trips according to Poisson process
        # For each incoming direction, generate departures
        routes = {
            "N": ["N_W", "N_S", "N_E"],
            "S": ["S_E", "S_N", "S_W"],
            "E": ["E_N", "E_W", "E_S"],
            "W": ["W_S", "W_E", "W_N"]
        }
        
        # Turn probabilities: 70% straight, 15% left, 15% right
        turn_probs = [0.15, 0.70, 0.15]
        
        veh_id = 0
        vehicles = []
        
        for direction, route_list in routes.items():
            # For each direction, flow rate is vehicles per hour.
            # Convert to lambda (arrival rate per second)
            lam = flow_rate / 3600.0
            
            t = 0
            while t < sim_duration:
                # Inter-arrival time is exponentially distributed
                interval = random.expovariate(lam)
                t += interval
                if t >= sim_duration:
                    break
                
                # Select route based on probabilities
                route = random.choices(route_list, weights=turn_probs, k=1)[0]
                vehicles.append((t, veh_id, route))
                veh_id += 1
                
        # Sort vehicles by departure time
        vehicles.sort()
        
        for dep_time, v_id, route in vehicles:
            f.write(f'    <vehicle id="veh_{v_id}" type="car" route="{route}" depart="{dep_time:.2f}" departLane="best" departSpeed="max"/>\n')
            
        f.write("</routes>\n")
    print(f"Created routes: {routes_file} with {len(vehicles)} vehicles (traffic level: {traffic_level})")

def build_network():
    """Generate all XML components and compile into network file."""
    network_dir = os.path.dirname(os.path.abspath(__file__))
    
    nod_file = os.path.join(network_dir, "intersection.nod.xml")
    edg_file = os.path.join(network_dir, "intersection.edg.xml")
    con_file = os.path.join(network_dir, "intersection.con.xml")
    tld_file = os.path.join(network_dir, "intersection.tld.xml")
    net_file = os.path.join(network_dir, "intersection.net.xml")
    
    # 1. Write input files
    write_nodes(nod_file)
    write_edges(edg_file)
    write_connections(con_file)
    write_traffic_light_program(tld_file)
    
    # 2. Run netconvert
    netconvert = get_netconvert_binary()
    if not netconvert:
        print("Error: netconvert binary could not be found! Please make sure SUMO is installed and SUMO_HOME is set.")
        sys.exit(1)
        
    print(f"Running netconvert from: {netconvert}")
    cmd = [
        netconvert,
        "-n", nod_file,
        "-e", edg_file,
        "-c", con_file,
        "-i", tld_file,
        "-o", net_file,
        "--no-turnarounds", "true"
    ]
    
    try:
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
        print("netconvert output:")
        print(result.stdout)
        print("SUMO Network generated successfully!")
    except subprocess.CalledProcessError as e:
        print("Error during netconvert execution:")
        print(e.stderr)
        sys.exit(1)

def write_sumocfg(sumocfg_file, net_file, routes_file):
    """Write SUMO configuration file."""
    content = f"""<configuration xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="http://sumo.dlr.de/xsd/sumoConfiguration.xsd">
    <input>
        <net-file value="{os.path.basename(net_file)}"/>
        <route-files value="{os.path.basename(routes_file)}"/>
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
    with open(sumocfg_file, "w") as f:
        f.write(content)
    print(f"Created: {sumocfg_file}")

if __name__ == "__main__":
    # Ensure network directory exists
    network_dir = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(network_dir, exist_ok=True)
    
    build_network()
    
    # Generate default routes (medium traffic) and sumocfg
    routes_file = os.path.join(network_dir, "routes.rou.xml")
    generate_routes(routes_file, traffic_level="medium")
    
    net_file = os.path.join(network_dir, "intersection.net.xml")
    sumocfg_file = os.path.join(network_dir, "sumo.sumocfg")
    write_sumocfg(sumocfg_file, net_file, routes_file)
