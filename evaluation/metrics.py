import numpy as np

class TrafficMetricsCollector:
    """
    Tracks and calculates traffic metrics during a SUMO simulation run.
    Collected Metrics:
    - Average Queue Length (halting vehicles)
    - Average Waiting Time
    - Average Travel Time
    - Throughput (completed trips)
    """
    def __init__(self, incoming_lanes):
        """
        Initialize the metrics collector.
        :param incoming_lanes: List of lane IDs that are incoming to the intersection.
        """
        self.incoming_lanes = incoming_lanes
        
        # Lists for step-by-step recording
        self.queue_lengths_per_step = []
        
        # Vehicle-specific tracking dictionaries
        self.veh_departure_times = {}
        self.veh_waiting_times = {}
        self.completed_travel_times = []
        self.completed_waiting_times = []
        
        # Active vehicles in the previous step to detect departures
        self.previous_active_vehicles = set()
        
        self.throughput = 0

    def update(self, current_time, active_vehicles, traci_module):
        """
        Update metrics for the current time step.
        Call this at every simulation step.
        """
        current_active = set(active_vehicles)
        
        # 1. Track departures (new vehicles entering the simulation)
        new_vehicles = current_active - self.previous_active_vehicles
        for veh_id in new_vehicles:
            self.veh_departure_times[veh_id] = current_time
            
        # 2. Track arrivals (vehicles that completed their trips and left the simulation)
        departed_vehicles = self.previous_active_vehicles - current_active
        for veh_id in departed_vehicles:
            # Calculate travel time
            if veh_id in self.veh_departure_times:
                travel_time = current_time - self.veh_departure_times[veh_id]
                self.completed_travel_times.append(travel_time)
                
            # Calculate waiting time
            if veh_id in self.veh_waiting_times:
                self.completed_waiting_times.append(self.veh_waiting_times[veh_id])
                
            self.throughput += 1
            
            # Clean up tracking dictionaries to save memory
            self.veh_departure_times.pop(veh_id, None)
            self.veh_waiting_times.pop(veh_id, None)

        # 3. Update waiting time for currently active vehicles
        for veh_id in current_active:
            try:
                # Accumulate waiting time
                self.veh_waiting_times[veh_id] = traci_module.vehicle.getAccumulatedWaitingTime(veh_id)
            except Exception:
                # Handle edge cases where a vehicle is removed mid-step
                pass

        # 4. Track queue length at this step (number of halting vehicles on incoming lanes)
        step_queue_sum = 0
        for lane_id in self.incoming_lanes:
            try:
                # Halting number count vehicles with speed < 0.1 m/s
                step_queue_sum += traci_module.lane.getLastStepHaltingNumber(lane_id)
            except Exception:
                pass
        self.queue_lengths_per_step.append(step_queue_sum)
        
        # Update previous active set for the next step
        self.previous_active_vehicles = current_active

    def get_results(self):
        """
        Calculate and return final aggregated metrics.
        """
        # Average queue length over the entire simulation duration
        avg_queue_len = np.mean(self.queue_lengths_per_step) if self.queue_lengths_per_step else 0.0
        
        # Average waiting time of vehicles that finished their trips
        # Fallback to current active vehicles if none completed yet
        all_wait_times = self.completed_waiting_times + list(self.veh_waiting_times.values())
        avg_waiting = np.mean(all_wait_times) if all_wait_times else 0.0
        
        # Average travel time of completed vehicles
        avg_travel = np.mean(self.completed_travel_times) if self.completed_travel_times else 0.0
        
        return {
            "average_waiting_time": float(avg_waiting),
            "average_queue_length": float(avg_queue_len),
            "average_travel_time": float(avg_travel),
            "throughput": int(self.throughput)
        }
