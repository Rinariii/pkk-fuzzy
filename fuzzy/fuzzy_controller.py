import numpy as np
import skfuzzy as fuzz
import skfuzzy.control as ctrl

class FuzzyTrafficController:
    """
    Fuzzy Logic Controller for adaptive traffic light signals.
    Inputs: Queue Length (0-100 vehicles), Waiting Time (0-120 seconds).
    Output: Green Light Duration (10-60 seconds).
    """
    def __init__(self, params=None):
        """
        Initialize the Fuzzy Controller.
        :param params: A list/array of 33 floats defining the membership function parameters.
                       If None, default hand-tuned parameters are used.
        """
        # Define universes
        self.queue_universe = np.arange(0, 101, 1)
        self.waiting_universe = np.arange(0, 121, 1)
        self.green_universe = np.arange(10, 61, 1)
        
        # Antecedents and Consequent
        self.queue = ctrl.Antecedent(self.queue_universe, 'queue')
        self.waiting = ctrl.Antecedent(self.waiting_universe, 'waiting')
        self.green = ctrl.Consequent(self.green_universe, 'green')
        
        # Set up membership functions
        self._setup_membership_functions(params)
        
        # Set up rules
        self._setup_rules()
        
        # Control system
        self.control_sys = ctrl.ControlSystem(self.rules)
        self.simulator = ctrl.ControlSystemSimulation(self.control_sys)

    def _setup_membership_functions(self, params):
        """Define membership functions using parameters or defaults."""
        if params is None:
            # Default hand-tuned parameters (33 parameters)
            # Queue parameters: low [a, b, c], med [a, b, c], high [a, b, c]
            q_low = [0.0, 0.0, 30.0]
            q_med = [15.0, 40.0, 65.0]
            q_high = [50.0, 100.0, 100.0]
            
            # Waiting parameters: short [a, b, c], med [a, b, c], long [a, b, c]
            w_short = [0.0, 0.0, 40.0]
            w_med = [20.0, 50.0, 80.0]
            w_long = [60.0, 120.0, 120.0]
            
            # Green parameters: very_short, short, med, long, very_long
            g_vshort = [10.0, 10.0, 20.0]
            g_short = [12.0, 20.0, 32.0]
            g_med = [25.0, 35.0, 45.0]
            g_long = [38.0, 50.0, 58.0]
            g_vlong = [50.0, 60.0, 60.0]
        else:
            # Extract and sort parameter chunks to ensure a <= b <= c
            params = np.array(params)
            
            # Queue Length MFs (0 to 100)
            q_low = sorted(params[0:3])
            q_med = sorted(params[3:6])
            q_high = sorted(params[6:9])
            
            # Waiting Time MFs (0 to 120)
            w_short = sorted(params[9:12])
            w_med = sorted(params[12:15])
            w_long = sorted(params[15:18])
            
            # Green Time MFs (10 to 60)
            g_vshort = sorted(params[18:21])
            g_short = sorted(params[21:24])
            g_med = sorted(params[24:27])
            g_long = sorted(params[27:30])
            g_vlong = sorted(params[30:33])
            
        # Apply to fuzzy variables
        # Queue
        self.queue['low'] = fuzz.trimf(self.queue_universe, q_low)
        self.queue['medium'] = fuzz.trimf(self.queue_universe, q_med)
        self.queue['high'] = fuzz.trimf(self.queue_universe, q_high)
        
        # Waiting Time
        self.waiting['short'] = fuzz.trimf(self.waiting_universe, w_short)
        self.waiting['medium'] = fuzz.trimf(self.waiting_universe, w_med)
        self.waiting['long'] = fuzz.trimf(self.waiting_universe, w_long)
        
        # Green Time
        self.green['very_short'] = fuzz.trimf(self.green_universe, g_vshort)
        self.green['short'] = fuzz.trimf(self.green_universe, g_short)
        self.green['medium'] = fuzz.trimf(self.green_universe, g_med)
        self.green['long'] = fuzz.trimf(self.green_universe, g_long)
        self.green['very_long'] = fuzz.trimf(self.green_universe, g_vlong)

    def _setup_rules(self):
        """Define 9 fuzzy rules mapping (Queue, Waiting) to Green Time."""
        self.rules = [
            # Low Queue
            ctrl.Rule(self.queue['low'] & self.waiting['short'], self.green['very_short']),
            ctrl.Rule(self.queue['low'] & self.waiting['medium'], self.green['short']),
            ctrl.Rule(self.queue['low'] & self.waiting['long'], self.green['medium']),
            
            # Medium Queue
            ctrl.Rule(self.queue['medium'] & self.waiting['short'], self.green['short']),
            ctrl.Rule(self.queue['medium'] & self.waiting['medium'], self.green['medium']),
            ctrl.Rule(self.queue['medium'] & self.waiting['long'], self.green['long']),
            
            # High Queue
            ctrl.Rule(self.queue['high'] & self.waiting['short'], self.green['medium']),
            ctrl.Rule(self.queue['high'] & self.waiting['medium'], self.green['long']),
            ctrl.Rule(self.queue['high'] & self.waiting['long'], self.green['very_long'])
        ]

    def compute_green_time(self, avg_queue_length, max_waiting_time):
        """
        Compute the optimal green time based on inputs.
        :param avg_queue_length: Current average queue length on incoming lanes.
        :param max_waiting_time: Current max waiting time on incoming lanes.
        :return: green duration in seconds (clamped between 10 and 60).
        """
        # Clip inputs to universe boundaries to prevent out-of-bound errors
        q_val = np.clip(avg_queue_length, 0, 100)
        w_val = np.clip(max_waiting_time, 0, 120)
        
        self.simulator.input['queue'] = q_val
        self.simulator.input['waiting'] = w_val
        
        try:
            self.simulator.compute()
            output_green = self.simulator.output['green']
        except Exception:
            # Fallback in case of defuzzification failure (e.g. no rule active)
            # Default to a safe medium green duration
            output_green = 35.0
            
        return float(np.clip(output_green, 10, 60))
