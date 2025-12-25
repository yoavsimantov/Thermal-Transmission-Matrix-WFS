#


import ctypes
import traceback  # Ensure traceback is always available
import time
import matplotlib.pyplot as plt
import sys
import re
import shutil


import numpy as np
import os
import glob
import datetime



# Append necessary paths for module imports
#sys.path.append('C:\\code\\pianoq\\pianoq\\lab')
sys.path.append('H:\\My Drive\\Projects\\TemperaturePiano\\lab')
import calculating_mask
from borders import Borders
from image_result import VimbaImage

from VimbaCamera import *


from vimba import Vimba
import values as sy

#from system_stability import *
import MTD415T as TEC



cam = VimbaCamera(sy.camera_num)
cam.set_exposure_time(sy.exp)

ports = TEC.ports
rng = np.random.default_rng()

Results_Folder = r'H:\My Drive\Projects\TemperaturePiano\lab\OM1_results\Genetic_Algorithm_Results'
# GA parameters
N_GEN = 12
x = sy.x
y = sy.y
stabilizing_time = 7  # seconds
POP_SIZE = 12
TOUR_K = 6
MUT_STD = 0.1 #0.24

portss = TEC.find_MTD_COMs()[1]
number_of_TECs = len(portss)
start_pop = rng.uniform(sy.T0, sy.T1, (POP_SIZE, number_of_TECs))



def write_initial_parameters_to_file(run, Results_Folder, meann):
    """
    Write all parameters into a text file called 'GN_PARAMETERS.txt' in the 'Run_00n' folder.
    """
    run_folder_path = os.path.join(Results_Folder, f"Run_{run:03d}")
    os.makedirs(run_folder_path, exist_ok=True)
    param_file_path = os.path.join(run_folder_path, "GN_INITIAL_PARAMETERS.txt")
    with open(param_file_path, "w") as f:
        f.write(f"""
PARAMETERS:
N_GEN = {N_GEN}
x = {x}
y = {y}
stabilizing_time = {stabilizing_time}  # seconds
POP_SIZE = {POP_SIZE}
TOUR_K = {TOUR_K}
MUT_STD = {MUT_STD}

Results:
Normalization = {meann}

""")
    print(f"Parameters written to {param_file_path}")



def write_parameters_to_file(run, Results_Folder, meann, best_vector, intensities, fitnesses, total_time, start_pop):
    """
    Write all parameters into a text file called 'GN_PARAMETERS.txt' in the 'Run_00n' folder.
    """
    run_folder_path = os.path.join(Results_Folder, f"Run_{run:03d}")
    os.makedirs(run_folder_path, exist_ok=True)
    param_file_path = os.path.join(run_folder_path, "GN_RESULTS_AND_PARAMETERS.txt")
    with open(param_file_path, "w") as f:
        f.write(f"""
PARAMETERS:
N_GEN = {N_GEN}
x = {x}
y = {y}
stabilizing_time = {stabilizing_time}  # seconds
POP_SIZE = {POP_SIZE}
TOUR_K = {TOUR_K}
MUT_STD = {MUT_STD}
start_pop = {start_pop}

Results:
Normalization = {meann}
best_vector = {best_vector}
intensities = {intensities}
fitnesses = {fitnesses}
total_time = {total_time}
""")
    print(f"Parameters written to {param_file_path}")


def tournament(pop, scores, K):
    # Randomly select K individuals and return the one with highest score
    idxs = rng.choice(len(pop), K, replace=False)
    return pop[idxs[np.argmax(scores[idxs])]]


def mutate(child, std):
    # Apply Gaussian mutation and clip to valid range
    child += rng.normal(0.0, std, size=child.shape)
    np.clip(child, sy.T0, sy.T1, out=child)


def visit_order(pop, current):
    """
    Determine an evaluation order for population vectors such that
    successive vectors are as close as possible in Chebyshev distance.
    """
    remaining = list(range(len(pop)))
    order = []
    current_point = current.copy()
    while remaining:
        # Compute Chebyshev distances from current_point to all remaining candidates
        distances = [np.max(np.abs(pop[i] - current_point)) for i in remaining]
        # Select the closest candidate
        j = remaining[np.argmin(distances)]
        order.append(j)
        current_point = pop[j]
        remaining.remove(j)
    return order


def score(vec, run, gen, x, y):
    """
    Set TECs to the temperatures in vec, wait for stabilization,
    capture the intensity at (x, y), and save an image. Returns the intensity.
    """
    # Apply the temperature vector to all TECs
    print("Evaluating the fitness of a new solution: \n")
    print([round(temperature, 2) for temperature in vec])

    for port_num in ports:
        TEC.set_temperature(port_num, vec[ports.index(port_num)])
    # Wait for all TECs to reach target temperatures (no snapshots during wait for speed)
    TEC.wait_for_all_TECs_temperatures({port: vec[idx] for idx, port in enumerate(ports)}, stabilizing_time,
                                       parent_folder=None, xy="cross")
    # Measure intensity at the target pixel
    intensitiess = []
    for intens in range(10):
        intensitiess.append(cam.get_image()[x, y])
        intensitiess.append(0)
        time.sleep(0.2)
    intensity = sum(intensitiess) / len(intensitiess)
    # Save image of the result with crosshair
    time_passed_hours = (time.time() - initial_time) / 3600
    timestamp = datetime.datetime.now().strftime('%Y_%m_%d_%H_%M_%S')
    filename = f"{time_passed_hours:.2f} Hours, Intensity={intensity}.cam"
    cam.save_image_cross(sy.mask,
                         os.path.join(Results_Folder, f"Run_{run:03d}", f"Gen_{gen:03d}", filename),
                         x - sy.mask[0].start, y - sy.mask[1].start)
    return intensity, filename


def save_population_heatmap(pop, run, gen):
    """
    Save a heatmap of the population matrix for a given generation.
    Rows = individuals, columns = TEC indices.
    """
    gen_folder = os.path.join(Results_Folder, f"Run_{run:03d}", f"Gen_{gen:03d}")
    os.makedirs(gen_folder, exist_ok=True)

    plt.figure()
    plt.imshow(pop, aspect='auto')
    plt.colorbar(label='Temperature')
    plt.xlabel("TEC index")
    plt.ylabel("Individual index")
    plt.title(f"Population heatmap - Gen {gen}")
    plt.tight_layout()

    heatmap_path = os.path.join(gen_folder, f"Gen_{gen:03d}_population_heatmap.png")
    plt.savefig(heatmap_path, dpi=150)
    plt.close()










#def Genetic_Algorithm_TEC(POP_SIZE, TOUR_K, MUT_STD):
def Genetic_Algorithm_TEC(POP_SIZE, TOUR_K, MUT_STD, run, Results_Folder):
    run_folder = os.path.join(Results_Folder, f"Run_{run:03d}")
    Photos_for_Video = os.path.join(run_folder, "Photos_for_Video")
    os.makedirs(Photos_for_Video, exist_ok=True)
    Photos_for_Video = os.path.join(run_folder, "Photos_for_Video")
    os.makedirs(Photos_for_Video, exist_ok=True)
    # Prepare lists to record progress
    intensities = []
    fitnesses = []
    hours = []
    # Record start time for this run
    global initial_time
    initial_time = time.time()
    # Set all TECs to the starting temperature vector and stabilize
    # for port_num in ports:
    #     TEC.set_temperature(port_num, start_vec[ports.index(port_num)])
    # TEC.wait_for_all_TECs_temperatures({port: start_vec[idx] for idx, port in enumerate(ports)}, stabilizing_time,
    #                                    parent_folder=data_folder, xy="cross")
    # Capture baseline intensity (mean over the mask area) after stabilization
    global meann
    baseline_image = cam.get_image()[sy.mask]
    meann = float(np.mean(baseline_image))
    write_initial_parameters_to_file(run, Results_Folder, meann)

    Current_Solution = start_pop

    # Evaluate initial population (Generation 0)
    gen = 0
    gen_folder = os.path.join(Results_Folder, f"Run_{run:03d}", f"Gen_{gen:03d}")
    os.makedirs(gen_folder, exist_ok=True)

    # Save heatmap of initial population
    save_population_heatmap(start_pop, run, gen)

    scores = np.zeros(POP_SIZE)
    filenames = [None] * POP_SIZE
    order = visit_order(start_pop, Current_Solution)
    number_of_this_child = 1
    for j in order:
        print("Child ", number_of_this_child)
        number_of_this_child += 1
        scores[j], filenames[j] = score(start_pop[j], run, gen, x, y)


    time_elapsed = (time.time() - initial_time) / 3600
    Current_Solution = start_pop[order[-1]].copy()
    intensities.append(np.max(scores))
    fitnesses.append(np.max(scores) / meann if meann != 0 else float('inf'))
    hours.append(time_elapsed)


    # Evolve for subsequent generations
    pop = start_pop
    for gen in range(1, N_GEN):
        print("Generation ", gen)
        print("\n")
        # Create next generation via tournament selection, crossover, and mutation
        new_pop = []

        while len(new_pop) < POP_SIZE:
            parent1 = tournament(pop, scores, TOUR_K)
            parent2 = tournament(pop, scores, TOUR_K)
            mask = rng.random(number_of_TECs) < 0.5
            child = np.where(mask, parent1, parent2).copy()
            mutate(child, MUT_STD)
            new_pop.append(child)


        pop = np.array(new_pop)


        gen_folder = os.path.join(Results_Folder, f"Run_{run:03d}", f"Gen_{gen:03d}")
        os.makedirs(gen_folder, exist_ok=True)

        # Save heatmap of population for this generation
        save_population_heatmap(pop, run, gen)

        scores = np.zeros(POP_SIZE)
        order = visit_order(pop, Current_Solution)
        filenames = [None] * POP_SIZE
        number_of_this_child = 1
        gen_folder = os.path.join(Results_Folder, f"Run_{run:03d}", f"Gen_{gen:03d}")
        for j in order:
            print("Generation ", gen, "Child ", number_of_this_child)
            if len(TEC.faulty_TECs_ports) > 0:
                for i in TEC.faulty_TECs_ports:
                    if not TEC.is_TEC_disconnected(i):
                        TEC.faulty_TECs_ports.remove(i)

                print("Faulty TEC COM ports: ", TEC.faulty_TECs_ports)

            scores[j], filenames[j] = score(pop[j], run, gen, x, y)
            photo_idx = gen + 1
            dest_filename = f"{photo_idx:03d} child {number_of_this_child} {filenames[j]}"
            source_path = os.path.join(gen_folder, filenames[j])
            dest_path = os.path.join(Photos_for_Video, dest_filename)
            shutil.copy(source_path, dest_path)
            number_of_this_child += 1


        # Copy best image of this generation
        best_index = np.argmax(scores)
        best_filename = filenames[best_index]

        # photo_idx = gen + 1  # 2,3,4,... in chronological order
        # dest_filename = f"{photo_idx:03d} {best_filename}"
        # source_path = os.path.join(gen_folder, best_filename)
        # dest_path = os.path.join(Photos_for_Video, dest_filename)
        # shutil.copy(source_path, dest_path)

        time_elapsed = (time.time() - initial_time) / 3600
        Current_Solution = pop[order[-1]].copy()
        intensities.append(np.max(scores))
        fitnesses.append(np.max(scores) / meann if meann != 0 else float('inf'))
        hours.append(time_elapsed)
        print("Current Fitness: ", fitnesses[-1])



    best_vec = pop[np.argmax(scores)]
    return best_vec, intensities, fitnesses, hours





#
# # Determine next run number and create directories
# run_folders = [d for d in os.listdir(Results_Folder) if re.match(r"Run_\d+", d)]
# last_run = max([int(re.search(r"Run_(\d+)", d).group(1)) for d in run_folders], default=0)
# run = last_run + 1
# run_folder = os.path.join(Results_Folder, f"Run_{run:03d}")
# Photos_for_Video = os.path.join(run_folder, "Photos_for_Video")
# os.makedirs(Photos_for_Video, exist_ok=True)
# Photos_for_Video = os.path.join(run_folder, "Photos_for_Video")
# os.makedirs(Photos_for_Video, exist_ok=True)
#
#
# data_folder = os.path.join(run_folder, "Data")
# os.makedirs(run_folder, exist_ok=True)
# os.makedirs(data_folder, exist_ok=True)
# # Execute the genetic algorithm optimization
# result = Genetic_Algorithm_TEC(POP_SIZE, TOUR_K, MUT_STD, run, Results_Folder)
# best_vector, intensities, fitnesses, total_time = result
# # Save parameters and results to a file
# write_parameters_to_file(run, Results_Folder, meann, best_vector, intensities, fitnesses, total_time, start_pop)
# # Create a script to plot the fitness over generations
# script_path = os.path.join(run_folder, "plot_fitnesses.py")
# with open(script_path, "w") as f:
#     f.write(f"""import matplotlib.pyplot as plt
#
# fitnesses = {fitnesses}
# POP_SIZE = {POP_SIZE}
# TOUR_K = {TOUR_K}
# MUT_STD = {MUT_STD}
#
# plt.plot(fitnesses)
# plt.rcParams.update({{'font.size': 18}})
# plt.xlabel("Generation")
# plt.ylabel("Fitness")
# plt.title(f"GA With Population Size {POP_SIZE}, TOUR_K {TOUR_K}, STD {MUT_STD}")
# plt.grid(True)
# plt.show()
# """)
# print(f"Plot script created at {script_path}")
# # Move video generator script to the Data folder and run it
#
#
# source_file = r"H:\My Drive\Projects\TemperaturePiano\lab\Video_Generator.py"
# if not os.path.exists(data_folder):
#     raise FileNotFoundError(f"The Data folder does not exist: {data_folder}")
# destination_file = os.path.join(Photos_for_Video, "Video_Generator.py")
# shutil.copy(source_file, destination_file)
# print(f"Copied {source_file} to {destination_file}")
# os.system(f'python "{destination_file}"')
#

