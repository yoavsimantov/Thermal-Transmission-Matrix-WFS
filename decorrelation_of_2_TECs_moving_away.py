import os
import sys
import time

import numpy as np

# Make sure we can import your lab modules
sys.path.append(r"H:\My Drive\Projects\TemperaturePiano\lab")

from VimbaCamera import *
import values as sy
import MTD415T as TEC


# ============================
# Parameters
# ============================
BASE_TEMP = sy.T0              # [°C]
TOTAL_DELTA = sy.T1             # total temperature difference from start [°C]
stabilizing_time = 7           # [sec] like in GA code

tempjump = sy.tempjump         # step size [°C]
x = sy.x
y = sy.y

# Camera
cam = VimbaCamera(sy.camera_num)
cam.set_exposure_time(sy.exp)

# ============================
# Use ONLY 2 TECs
# ============================
all_ports = TEC.ports              # all TEC ports
if len(all_ports) < 2:
    raise RuntimeError("Need at least 2 TECs connected for this script.")

# Take only the first 2 ports
ports = all_ports[5:7]
number_of_TECs = len(ports)  # should be 2

# For the title: use the corresponding entries from find_MTD_COMs (if available)
try:
    portss_all = TEC.find_MTD_COMs()[1]
    portss = portss_all[5:7]
except Exception:
    # Fallback: just reuse ports list
    portss = ports

# Deterministic directions: first TEC goes up, second goes down
directions = np.array([+1, -1], dtype=float)


def get_run_and_data_dir():
    """
    Decide which 'run n' folder to use and return (run_number, run_dir, data_dir).
    """
    base_corr_dir = r"H:\My Drive\Projects\TemperaturePiano\lab\OM1_results\correlation between photos from all TECs"
    heat_dir = os.path.join(base_corr_dir, f"heat_length_x{sy.wraps}")
    os.makedirs(heat_dir, exist_ok=True)

    # Find existing 'run n' folders and choose the next n
    existing_nums = []
    for name in os.listdir(heat_dir):
        full = os.path.join(heat_dir, name)
        if os.path.isdir(full) and name.lower().startswith("run "):
            suffix = name[4:]
            if suffix.isdigit():
                existing_nums.append(int(suffix))

    if existing_nums:
        run_num = max(existing_nums) + 1
    else:
        run_num = 1

    run_dir_name = f"run {run_num}"
    run_dir = os.path.join(heat_dir, run_dir_name)
    data_dir = os.path.join(run_dir, "Data")

    os.makedirs(run_dir, exist_ok=True)
    os.makedirs(data_dir, exist_ok=True)

    return run_num, run_dir, data_dir


def set_all_tecs_to_temperature(temperature):
    """
    Set both TECs to the same temperature and wait for stabilization,
    using wait_for_temperature per TEC (no global wait_all).
    """
    target_vec = [float(temperature)] * number_of_TECs

    # Send setpoint to each TEC explicitly
    for idx, port in enumerate(ports):
        print(f"Setting temperature {target_vec[idx]} °C on port {port}")
        TEC.set_temperature(port, target_vec[idx])

    # Wait for each TEC individually using wait_for_temperature
    for idx, port in enumerate(ports):
        print(f"Waiting for TEC at port {port} to reach {target_vec[idx]} °C...")
        TEC.wait_for_temperature(
            port,
            target_vec[idx],
            stabilizing_time,
            parent_folder=None,
            xy="cross",
        )


def main():
    # ============================
    # 0. Prepare run directories
    # ============================
    run_num, run_dir, data_dir = get_run_and_data_dir()
    print(f"Starting run {run_num}")
    print(f"Run directory : {run_dir}")
    print(f"Data directory: {data_dir}")

    # ============================
    # 1. Go to base temperature
    # ============================
    print(f"Setting both TECs to {BASE_TEMP} °C...")
    set_all_tecs_to_temperature(BASE_TEMP)

    # ============================
    # 2. Directions (deterministic)
    # ============================
    # +1 for "up" (first TEC), -1 for "down" (second TEC)
    print("Using deterministic directions for 2 TECs:")
    for i, port in enumerate(ports):
        dir_str = "up" if directions[i] > 0 else "down"
        print(f"  TEC on port {port}: {dir_str}")

    # ============================
    # 3. Decide number of steps
    # ============================
    n_steps = int(round(TOTAL_DELTA / tempjump))
    final_delta = n_steps * tempjump
    print(f"tempjump = {tempjump} °C, using {n_steps} steps -> final |ΔT| ≈ {final_delta} °C")

    # ============================
    # 4. Prepare data structures
    # ============================
    degree_diffs = []      # |ΔT| from the beginning for each step
    pearson_corrs = []     # Pearson corr with the first photo

    # ============================
    # 5. Take baseline image at BASE_TEMP
    # ============================
    print("Taking baseline image at base temperature...")
    baseline_image = cam.get_image()[sy.mask].astype(np.float64)
    baseline_flat = baseline_image.ravel()

    # Step 0: ΔT = 0, correlation = 1 with itself
    degree_diffs.append(0.0)
    pearson_corrs.append(1.0)

    # Save baseline photo
    baseline_filename = f"{0.0:.2f} degrees distance.cam"
    baseline_path = os.path.join(data_dir, baseline_filename)
    cam.save_image_cross(
        sy.mask,
        baseline_path,
        x - sy.mask[0].start,
        y - sy.mask[1].start,
    )
    print(f"Saved baseline photo to: {baseline_path}")

    # ============================
    # 6. Step the TECs in temperature
    # ============================
    initial_time = time.time()

    for step in range(1, n_steps + 1):
        delta_T = step * tempjump   # magnitude of change from BASE_TEMP
        print(f"\n=== Step {step}/{n_steps} ===")
        print(f"Requested |ΔT| = {delta_T:.2f} °C from base")

        # Target temperature for each TEC: BASE_TEMP ± step*tempjump
        target_vec = BASE_TEMP + directions * delta_T

        # Send commands
        for idx, port in enumerate(ports):
            T_set = float(target_vec[idx])
            print(f"Setting temperature of {round(T_set, 2)} °C at port {port}...")
            TEC.set_temperature(port, T_set)

        # Wait for each TEC individually
        print("Waiting for TECs to stabilize (per TEC)...")
        for idx, port in enumerate(ports):
            T_set = float(target_vec[idx])
            print(f"  Waiting for port {port} to reach {T_set} °C...")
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

        # Pearson correlation with the first (baseline) image
        r = float(np.corrcoef(baseline_flat, current_flat)[0, 1])

        abs_delta_T = abs(delta_T)
        degree_diffs.append(abs_delta_T)
        pearson_corrs.append(r)

        # Save current photo
        filename = f"{abs_delta_T:.2f} degrees distance.cam"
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

    # ============================
    # 7. Write plot snippet to file
    # ============================
    n_tecs_for_title = len(portss)

    script_path = os.path.join(run_dir, "plot_pearson_decorrelation.py")

    with open(script_path, "w") as fp:
        fp.write(
            "import matplotlib.pyplot as plt\n\n"
            f"degree_diffs = {degree_diffs}\n"
            f"pearson_corrs = {pearson_corrs}\n\n"
            "plt.figure()\n"
            "plt.plot(degree_diffs, pearson_corrs, marker='o')\n"
            "plt.xlabel('Temperature difference from baseline ')\n"
            "plt.ylabel('Pearson correlation with first photo')\n"
            f"plt.title('pearson decorrelation with {n_tecs_for_title} TECs')\n"
            "plt.grid(True)\n"
            "plt.show()\n"
        )

    print(f"\nPlot snippet written to: {script_path}")


if __name__ == '__main__':
    main()
