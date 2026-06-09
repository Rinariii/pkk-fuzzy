# Optimization of Fuzzy Traffic Signal Controller Using Genetic Algorithm in SUMO Simulation Environment

This research project implements an adaptive, intelligent traffic signal controller using **Fuzzy Logic** and optimizes its membership functions using a **Genetic Algorithm (GA)**. The performance is simulated and evaluated in the **SUMO (Simulation of Urban MObility)** environment using **TraCI (Traffic Control Interface)**.

---

## 1. Objective
The objective is to minimize vehicle delays and queue lengths at a single isolated intersection. We define a multi-objective optimization problem represented by the fitness function:

$$\text{Fitness} = \text{Average Waiting Time} + 0.5 \times \text{Average Queue Length}$$

The goal is to **minimize** this fitness value by searching for the optimal parameters of the triangular membership functions of the Fuzzy Logic Controller.

---

## 2. Project Structure

```text
project/
│
├── dataset/                       # Pre-compiled networks, routes, and tasks dataset
│   ├── net/                       # SUMO network structure files (.net.xml)
│   ├── rou/                       # Traffic route files (.rou.xml) grouped by traffic levels (c0/c1/c2)
│   ├── add/                       # Traffic light logic programs (.add.xml)
│   ├── turndefs/                  # Turn ratios (.turndefs.xml)
│   ├── trip/                      # Trip descriptions (.trip.xml)
│   ├── tasks/                     # Task arrays (.npy)
│   ├── template.sumocfg           # Configuration templates
│   └── template_rl.sumocfg        # RL Configuration templates
│
├── network/
│   ├── build_network.py           # Toy network & Route generator compiler script
│   ├── intersection.net.xml       # Compiled SUMO road network (generated for toy intersection)
│   ├── routes_low.rou.xml         # Traffic routes for low scenario (generated for toy intersection)
│   ├── routes_medium.rou.xml      # Traffic routes for medium scenario (generated for toy intersection)
│   ├── routes_high.rou.xml        # Traffic routes for high scenario (generated for toy intersection)
│   ├── sumo_low.sumocfg           # Configuration file for low scenario (generated for toy intersection)
│   ├── sumo_medium.sumocfg        # Configuration file for medium scenario (generated for toy intersection)
│   ├── sumo_high.sumocfg          # Configuration file for high scenario (generated for toy intersection)
│
├── fuzzy/
│   ├── fuzzy_controller.py        # Fuzzy inference system (scikit-fuzzy)
│
├── ga/
│   ├── ga_optimizer.py            # DEAP Genetic Algorithm optimizer
│
├── simulation/
│   ├── sim_utils.py               # Shared simulation utility functions (supports custom datasets)
│   ├── run_fixed.py               # Fixed-Time controller simulation runner
│   ├── run_fuzzy.py               # Fuzzy controller simulation runner
│   ├── run_fuzzy_ga.py            # GA-optimized Fuzzy simulation runner
│
├── evaluation/
│   ├── metrics.py                 # Real-time TraCI metrics collector
│
├── plots/
│   ├── generate_plots.py          # Visualization script for charts
│
├── results/                       # Outputs directory (created automatically)
│   ├── best_params_net_single1.json  # Optimized fuzzy parameters for network (generated)
│   ├── ga_convergence_net_single1.csv # GA fitness per generation (generated)
│   ├── convergence_plot_net_single1.png # GA fitness convergence chart (generated)
│   ├── waiting_time_comparison_net_single1.png # Waiting time bar chart (generated)
│   ├── queue_length_comparison_net_single1.png # Queue length bar chart (generated)
│   ├── results_net_single1.csv    # Compiled final results matrix (generated)
│
├── .gitignore                     # Git filter directory
├── requirements.txt               # Project library dependencies
├── main.py                        # Orchestrator script for the whole pipeline
└── README.md                      # Documentation
```

---

## 3. Methodology

### A. Fuzzy Traffic Signal Controller
- **Inputs**:
  - *Queue Length* (0 to 100 vehicles): Average queue length on the lanes currently receiving green light.
  - *Waiting Time* (0 to 120 seconds): Maximum accumulated waiting time among all vehicles on the green lanes.
- **Output**:
  - *Green Light Duration* (10 to 60 seconds): The duration of the green phase.
- **Membership Functions**:
  - Queue Length: `Low`, `Medium`, `High`
  - Waiting Time: `Short`, `Medium`, `Long`
  - Green Time: `Very Short`, `Short`, `Medium`, `Long`, `Very Long`
- **Fuzzy Rules (9 Rules)**:
  1. *If* Queue is Low *and* Waiting is Short, *then* Green is Very Short.
  2. *If* Queue is Low *and* Waiting is Medium, *then* Green is Short.
  3. *If* Queue is Low *and* Waiting is Long, *then* Green is Medium.
  4. *If* Queue is Medium *and* Waiting is Short, *then* Green is Short.
  5. *If* Queue is Medium *and* Waiting is Medium, *then* Green is Medium.
  6. *If* Queue is Medium *and* Waiting is Long, *then* Green is Long.
  7. *If* Queue is High *and* Waiting is Short, *then* Green is Medium.
  8. *If* Queue is High *and* Waiting is Medium, *then* Green is Long.
  9. *If* Queue is High *and* Waiting is Long, *then* Green is Very Long.

### B. Genetic Algorithm Optimization
- **DEAP Library**: Used for modeling the genetic operators.
- **Chromosome Representation**: A vector of 33 floats representing the parameters of the triangular membership functions.
- **GA Operators**:
  - *Population Size*: 30 (default)
  - *Generations*: 20 (default)
  - *Selection*: Tournament Selection (size = 3)
  - *Crossover*: Two-point crossover (probability = 0.5)
  - *Mutation*: Custom Gaussian mutation (probability = 0.2)
- **Seeded Initialization**: To ensure fast and stable convergence, the starting population is seeded with the hand-tuned defaults perturbed with random Gaussian noise.

---

## 4. Setup and Installation

### Step 1: Install SUMO
Ensure that **SUMO** is installed on your computer.
- Download SUMO from: [https://sumo.dlr.de/docs/Downloads.php](https://sumo.dlr.de/docs/Downloads.php)
- Set the environment variable `SUMO_HOME` to point to your SUMO installation folder (e.g. `C:\Program Files (x86)\Eclipse\Sumo`).
- Add the `bin` directory of SUMO to your system environment variable `PATH`.

### Step 2: Install Python dependencies
Navigate to the project root and install the required Python packages:
```bash
pip install -r requirements.txt
```

---

## 5. Running Simulations & Reproducing Results

You can run individual parts of the project or automate the entire pipeline.

### Option A: Automate the Entire Pipeline (Recommended)

To run the whole experiment using your custom dataset files (e.g., using `net_single1` network from dataset):
```bash
python main.py --run-all --use-dataset --network net_single1 --pop 30 --gen 20 --duration 3600 --eval-duration 900
```

To verify the setup quickly with minimal population/generations:
```bash
python main.py --run-all --use-dataset --network net_single1 --pop 5 --gen 3 --duration 900 --eval-duration 300
```

To run simulation evaluations with the SUMO GUI window open, add the `--gui` flag:
```bash
python main.py --run-all --use-dataset --network net_single1 --pop 5 --gen 3 --duration 900 --eval-duration 300 --gui
```

### Option B: Run Scripts Individually

#### 1. Run GA Optimization Independently on Dataset
```bash
python ga/ga_optimizer.py --use-dataset --network net_single1 --pop 30 --gen 20
```
This saves `results/best_params_net_single1.json` and `results/ga_convergence_net_single1.csv`.

#### 2. Run Controller Simulations Independently on Dataset
- **Fixed-Time Baseline**:
  ```bash
  python simulation/run_fixed.py --use-dataset --network net_single1 --traffic medium
  ```
- **Hand-Tuned Fuzzy Controller**:
  ```bash
  python simulation/run_fuzzy.py --use-dataset --network net_single1 --traffic medium
  ```
- **GA-Optimized Fuzzy Controller**:
  ```bash
  python simulation/run_fuzzy_ga.py --use-dataset --network net_single1 --traffic medium
  ```

#### 3. Generate Visualization Charts
```bash
python plots/generate_plots.py --use-dataset --network net_single1
```
This reads the CSV output files inside the `results/` directory and compiles the comparisons into charts in the `results/` directory.
