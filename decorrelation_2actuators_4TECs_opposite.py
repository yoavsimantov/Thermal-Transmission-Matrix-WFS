
import os
import sys
import time
import numpy as np

# Make sure we can import your lab modules (same pattern as your existing script)
sys.path.append(r"H:\My Drive\Projects\TemperaturePiano\lab")

from VimbaCamera import *
import values as sy
import MTD415T as TEC
import calculating_mask


# ============================================================
# Experiment: 2 "actuators", each actuator = 2 TECs moving opposite
#
# New actuator definition (your convention):
#   actuator temperature command = +x  ==> (TEC_A += x, TEC_B -= x)
#   actuator temperature command = -x  ==> (TEC_A -= x, TEC_B += x)
#
# Here we run 2 actuators at once (4 TECs total):
#   Actuator 0 is commanded "DOWN"  (-x)  -> TEC0 down, TEC1 up
#   Actuator 1 is commanded "UP"    (+x)  -> TEC2 up,   TEC3 down
# ============================================================

# ----------------------------
# Parameters (match your style)
# ----------------------------
BASE_TEMP = sy.T0            # [°C]
TOTAL_DELTA = sy.T1             # |actuator command| from start [°C]
stabilizing_time = 7           # [sec] like in GA code

tempjump = sy.tempjump         # step size [°C]
x = sy.x
y = sy.y

# Camera
cam = VimbaCamera(sy.camera_num)
cam.set_exposure_time(sy.exp)

# ----------------------------
# Choose 4 TECs (2 actuators)
# ----------------------------
all_ports = TEC.ports  # all TEC ports (port numbers from find_MTD_COMs()[1] inside MTD415T)
print(all_ports)
desired_order = [
    22, 18, 21, 23, 14,
    16, 19, 15, 7,  20,
    26, 17, 24, 25, 13
]

all_ports = [p for p in desired_order if p in all_ports]
START_IDX = 5          # keep your previous convention (you used all_ports[5:7])
N_TECS = 4

if len(all_ports) < START_IDX + N_TECS:
    raise RuntimeError(
        f"Need at least {START_IDX + N_TECS} TECs connected to use ports "
        f"all_ports[{START_IDX}:{START_IDX + N_TECS}]. Found {len(all_ports)}."
    )

# 4 TECs = 2 actuators
ports = all_ports[START_IDX:START_IDX + N_TECS]



# For nicer printing / plot titles: try to use TEC.find_MTD_COMs() (like your script)
try:
    portss_all = TEC.find_MTD_COMs()[1]
    portss = portss_all[START_IDX:START_IDX + N_TECS]
except Exception:
    portss = ports


# Actuator pairing (2 TECs per actuator)
# Actuator 0 uses (ports[0], ports[1])
# Actuator 1 uses (ports[2], ports[3])
actuator_pairs = [
    (ports[0], ports[1]),
    (ports[2], ports[3]),
]

# "Internal" mapping for each actuator: +delta goes (TEC_A +, TEC_B -)
pair_signs = np.array([+1.0, -1.0], dtype=float)

# Actuator commands for this experiment:
#   actuator 0 DOWN  => -delta
#   actuator 1 UP    => +delta
actuator_commands = np.array([-1.0, +1.0], dtype=float)


def get_run_and_data_dir():
    """
    Decide which 'run n' folder to use and return (run_number, run_dir, data_dir).
    Same style as your decorrelation script, but with a dedicated experiment folder.
    """
    base_corr_dir = r"H:\My Drive\Projects\TemperaturePiano\lab\OM1_results\correlation between photos from all TECs"

    # Separate experiment name so runs don't mix with other decorrelation scripts
    exp_dir = os.path.join(base_corr_dir, "decorrelation_2actuators_4TECs_opposite")
    heat_dir = os.path.join(exp_dir, f"heat_length_x{sy.wraps}")

    os.makedirs(heat_dir, exist_ok=True)

    # Find existing 'run n' folders and choose the next n
    existing_nums = []
    for name in os.listdir(heat_dir):
        full = os.path.join(heat_dir, name)
        if os.path.isdir(full) and name.lower().startswith("run "):
            suffix = name[4:]
            if suffix.isdigit():
                existing_nums.append(int(suffix))

    run_num = max(existing_nums) + 1 if existing_nums else 1

    run_dir_name = f"run {run_num}"
    run_dir = os.path.join(heat_dir, run_dir_name)
    data_dir = os.path.join(run_dir, "Data")

    os.makedirs(run_dir, exist_ok=True)
    os.makedirs(data_dir, exist_ok=True)

    return run_num, run_dir, data_dir


def set_all_tecs_to_temperature(temperature):
    """
    Set all 4 TECs to the same temperature and wait for stabilization,
    using wait_for_temperature per TEC (same approach as your script).
    """
    target_vec = [float(temperature)] * len(ports)

    # Send setpoint to each TEC explicitly
    for idx, port in enumerate(ports):
        print(f"Setting temperature {target_vec[idx]} °C on port {port}")
        TEC.set_temperature(port, target_vec[idx])

    # Wait for each TEC individually
    for idx, port in enumerate(ports):
        print(f"Waiting for TEC at port {port} to reach {target_vec[idx]} °C...")
        TEC.wait_for_temperature(
            port,
            target_vec[idx],
            stabilizing_time,
            parent_folder=None,
            xy="cross",
        )


def compute_targets_for_step(delta_T):
    """
    Given |delta_T| (the magnitude of actuator command),
    build the 4 TEC target temperatures according to the new actuator definition.

    For actuator k:
        command = actuator_commands[k] * delta_T  (DOWN=-delta_T, UP=+delta_T)
        TEC_A target = BASE_TEMP + command * (+1)
        TEC_B target = BASE_TEMP + command * (-1)

    Returns:
        target_by_port: dict {port_num: target_temp}
        target_vec: np.array aligned with 'ports'
    """
    target_by_port = {}

    # Build per-actuator setpoints
    for k, (pA, pB) in enumerate(actuator_pairs):
        cmd = actuator_commands[k] * float(delta_T)
        target_by_port[pA] = BASE_TEMP + pair_signs[0] * cmd
        target_by_port[pB] = BASE_TEMP + pair_signs[1] * cmd

    # Convert into vector aligned with 'ports' order
    target_vec = np.array([target_by_port[p] for p in ports], dtype=float)
    return target_by_port, target_vec


def main():
    # 0) Prepare run directories
    run_num, run_dir, data_dir = get_run_and_data_dir()
    print(f"Starting run {run_num}")
    print(f"Run directory : {run_dir}")
    print(f"Data directory: {data_dir}")

    # 1) Go to base temperature on all 4 TECs
    print(f"Setting all TECs to {BASE_TEMP} °C...")
    set_all_tecs_to_temperature(BASE_TEMP)

    # 2) Print the mapping (so it's crystal clear)
    print("\n=== Actuator definition ===")
    print("Actuator command +x  => (TEC_A += x, TEC_B -= x)")
    print("Actuator command -x  => (TEC_A -= x, TEC_B += x)")

    print("\n=== This experiment mapping (2 actuators, 4 TECs) ===")
    print(f"Actuator 0 (DOWN): ports {actuator_pairs[0][0]} (down), {actuator_pairs[0][1]} (up)")
    print(f"Actuator 1 (UP)  : ports {actuator_pairs[1][0]} (up),   {actuator_pairs[1][1]} (down)")

    # 3) Decide number of steps (same style as your decorrelation script)
    n_steps = int(round(TOTAL_DELTA / tempjump))
    final_delta = n_steps * tempjump
    print(f"\ntempjump = {tempjump} °C, using {n_steps} steps -> final |Δactuator| ≈ {final_delta} °C")

    # 4) Data arrays
    degree_diffs = []      # |Δactuator| from the beginning for each step
    pearson_corrs = []     # Pearson corr with the first (baseline) photo

    # 5) Take baseline image at BASE_TEMP
    print("\nTaking baseline image at base temperature...")
    baseline_image = cam.get_image()[sy.mask].astype(np.float64)
    baseline_flat = baseline_image.ravel()

    degree_diffs.append(0.0)
    pearson_corrs.append(1.0)

    baseline_filename = f"{0.0:.2f} degrees distance.cam"
    baseline_path = os.path.join(data_dir, baseline_filename)
    cam.save_image_cross(
        sy.mask,
        baseline_path,
        x - sy.mask[0].start,
        y - sy.mask[1].start,
    )
    print(f"Saved baseline photo to: {baseline_path}")

    # 6) Step the actuators (i.e., the 4 TECs)
    initial_time = time.time()

    for step in range(1, n_steps + 1):
        delta_T = step * tempjump  # magnitude of actuator command
        print(f"\n=== Step {step}/{n_steps} ===")
        print(f"Requested |Δactuator| = {delta_T:.2f} °C from base")

        _, target_vec = compute_targets_for_step(delta_T)

        # Send commands
        for idx, port in enumerate(ports):
            T_set = float(target_vec[idx])
            print(f"Setting temperature {T_set:.2f} °C at port {port}...")
            TEC.set_temperature(port, T_set)

        # Wait for each TEC individually
        print("Waiting for TECs to stabilize (per TEC)...")
        for idx, port in enumerate(ports):
            T_set = float(target_vec[idx])
            print(f"  Waiting for port {port} to reach {T_set:.2f} °C...")
            TEC.wait_for_temperature(
                port,
                T_set,
                stabilizing_time,
                parent_folder=None,
                xy="cross",
            )

        # Take current image
        current_image = cam.get_image()[sy.mask].astype(np.float64)
        current_flat = current_image.ravel()

        # Pearson correlation with baseline image
        r = float(np.corrcoef(baseline_flat, current_flat)[0, 1])

        degree_diffs.append(abs(delta_T))
        pearson_corrs.append(r)

        # Save current photo
        filename = f"{abs(delta_T):.2f} degrees distance.cam"
        filepath = os.path.join(data_dir, filename)
        cam.save_image_cross(
            sy.mask,
            filepath,
            x - sy.mask[0].start,
            y - sy.mask[1].start,
        )

        elapsed = (time.time() - initial_time) / 60.0
        print(f"Saved photo: {filepath}")
        print(f"Pearson corr with baseline: {r:.4f}")
        print(f"Elapsed time: {elapsed:.1f} minutes")

    # 7) Write plot snippet to file (same pattern as your decorrelation script)
    n_tecs_for_title = len(portss)
    script_path = os.path.join(run_dir, "plot_pearson_decorrelation.py")

    with open(script_path, "w") as fp:
        fp.write(
            "import matplotlib.pyplot as plt\n\n"
            f"degree_diffs = {degree_diffs}\n"
            f"pearson_corrs = {pearson_corrs}\n\n"
            "plt.figure()\n"
            "plt.plot(degree_diffs, pearson_corrs, marker='o')\n"
            "plt.xlabel('Actuator temperature from baseline (C)')\n"
            "plt.ylabel('Pearson correlation with first photo')\n"
            f"plt.title('pearson decorrelation with {n_tecs_for_title} TECs (2 actuators)')\n"
            "plt.grid(True)\n"
            "plt.show()\n"
        )

    print(f"\nPlot snippet written to: {script_path}")


if __name__ == "__main__":
    main()
