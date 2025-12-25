import sys

import serial
import threading
import time
import values as sy
from VimbaCamera import *
#
#
from image_result import show_image, show_image_cross
#
import matplotlib.pyplot as plt

cam = VimbaCamera(sy.camera_num)
import time
from datetime import datetime
import os
import re
#from Experiments.Experiment_8_Simulated_Annealing_prev import parent_folder

import serial
from serial.tools import list_ports


import serial
from serial.tools import list_ports

def find_MTD_COMs(baudrate=115200, timeout=0.5):
    mtd_ports = []
    mtd_port_nums = []


    for p in list_ports.comports():

        try:
            with serial.Serial(p.device, baudrate=baudrate, timeout=timeout) as ser:
                ser.reset_input_buffer()
                ser.write(b"m?\n")              # ID query (per datasheet)
                reply = ser.readline().decode(errors="ignore").strip()


                # Accept any Thorlabs MTD device: e.g. "MTD415T", "MTD1020T", ...
                if reply.startswith("MTD") or " MTD" in reply:

                    mtd_ports.append(p.device)
                    if p.device.upper().startswith("COM"):
                        try:
                            mtd_port_nums.append(int(p.device[3:]))
                        except ValueError:
                            pass

        except serial.SerialException as e:
            print(f"  Could not open {p.device}: {e}")

    return mtd_ports, mtd_port_nums





serial_connections = {}

ports = find_MTD_COMs()[1]
print(f"{len(ports)} TECs identified!")
print(f"Connected ports are: {find_MTD_COMs()[0]}")



faulty_TECs_ports = []

def take_pics(data_pics_dir, port_num, x=0, y=0):
    """
    Save a .cam (and preview .jpg) snapshot, *but only after at least one
    .cam file already exists* in the target directory.
    The filename format is:
        YYYY_MM_DD_HH_MM_SS Temperature=TT.tt.cam
    """
    # ------------------------------------------------------------------
    # 0. Ensure the directory exists
    # ------------------------------------------------------------------
    os.makedirs(data_pics_dir, exist_ok=True)

    # ------------------------------------------------------------------
    # 1. Take pictures only if a previous .cam file is present
    #    (prevents early snapshots during program start-up)
    # ------------------------------------------------------------------
    if not any(f.endswith(".cam") for f in os.listdir(data_pics_dir)):
        return  # nothing to do yet

    # ------------------------------------------------------------------
    # 2. Build filename core: timestamp + current temperature
    # ------------------------------------------------------------------
    timestamp = datetime.now().strftime('%Y_%m_%d_%H_%M_%S')
    try:
        current_temp = get_temperature(ports[port_num])         # °C as float
    except Exception:
        current_temp = float('nan')

    fname_core = f"{timestamp} Temperature={current_temp:.2f}"

    cam_file_path = os.path.join(data_pics_dir, f"{fname_core}.cam")
    jpg_file_path = os.path.join(data_pics_dir, f"{fname_core}.jpg")

    # ------------------------------------------------------------------
    # 3. Capture and display
    # ------------------------------------------------------------------
    if x == 0 and y == 0:
        cam.save_image(sy.mask, cam_file_path)
        show_image(cam_file_path)
    else:
        cam.save_image_cross(
            sy.mask,
            cam_file_path,
            x - sy.mask[0].start,
            y - sy.mask[1].start
        )
        show_image_cross(
            cam_file_path,
            x - sy.mask[0].start,
            y - sy.mask[1].start,
            title=fname_core
        )

    # ------------------------------------------------------------------
    # 4. Save preview and pause
    # ------------------------------------------------------------------
    plt.savefig(jpg_file_path, format='jpg')
    plt.close()
    time.sleep(sy.periodic_time)



def take_pics_old(data_pics_dir, x=0, y=0):
    if os.listdir(data_pics_dir):
        # Create a base title using the current timestamp
        timestamp = datetime.now().strftime('%Y_%m_%d_%H_%M_%S')
        base_title = f"Data_Picture_{timestamp}"

        # Define the Data_Pics directory and ensure it exists
        if not os.path.exists(data_pics_dir):
            os.makedirs(data_pics_dir)

        # List all .cam files in the directory
        cam_files = [f for f in os.listdir(data_pics_dir) if f.endswith(".cam")]

        if cam_files:
            # Sort files by modification time and pick the most recent one
            cam_files.sort(key=lambda f: os.path.getmtime(os.path.join(data_pics_dir, f)))
            last_file = cam_files[-1]
            last_name = os.path.splitext(last_file)[0]

            # Check if the last file name ends with (n)
            match = re.search(r"(.*)\((\d+)\)$", last_name)
            if match:
                base_name = match.group(1)  # the part before the number in parentheses
                n = int(match.group(2))
                new_name = f"{base_name}({n + 1})"
            else:
                new_name = f"{last_name}(1)"
        else:
            new_name = base_title

        meanwhile_title = new_name
        cam_file_path = os.path.join(data_pics_dir, f"{meanwhile_title}.cam")
        jpg_file_path = os.path.join(data_pics_dir, f"{meanwhile_title}.jpg")

        # Save the image as .cam using your existing cam.save_image_cross function
        if x==0 and y==0:
            cam.save_image(sy.mask, cam_file_path)
            show_image(cam_file_path)
        else:
            cam.save_image_cross(sy.mask, cam_file_path,
                                 x - sy.mask[0].start,
                                 y - sy.mask[1].start)

            # Display the image
            show_image_cross(cam_file_path,
                             x - sy.mask[0].start,
                             y - sy.mask[1].start,
                             title=meanwhile_title)

        # Save the displayed image as a jpg file
        plt.savefig(jpg_file_path, format='jpg')
        plt.close()
        time.sleep(sy.periodic_time)


# Initialize serial connection
# def initialize_serial(port):
#     return serial.Serial(port, baudrate=115200, timeout=1)

def close_all_ports():
    for port, ser in serial_connections.items():
        try:
            ser.close()
        except:
            pass
    serial_connections.clear()


def initialize_serial(port):
    close_all_ports()
    if port in serial_connections:
        try:
            serial_connections[port].close()
        except:
            pass  # ignore if already closed
        del serial_connections[port]
    ser = serial.Serial(port, baudrate=115200, timeout=1)
    serial_connections[port] = ser
    return ser




def send_command(port_num, command):
    port = f"COM{port_num}"
    with serial.Serial(port, baudrate=115200, timeout=1) as ser:
        ser.write(f"{command}\n".encode())
        response = ser.readline().decode().strip()
    return response

def limit_current(port_num, limit):
    """
    Set the TEC current limit (in Amps), with a hard safety cap of 2.2 A.
    Prints the applied limit and verifies the setting.
    """
    # Safety check
    if limit > 1.3:
        print(f"Requested limit {limit} A exceeds the 1.3 A maximum. Aborting.")
        return

    def set_pid_definitions(
            port_num,
            p_share=None,  # [mA/K]      0 … 100000
            i_share=None,  # [mA/(K*s)]  0 … 100000
            d_share=None,  # [(mA*s)/K]  0 … 100000
            cycle_time=None,  # [ms]        1 … 1000
            save_to_flash=False,
    ):
        """
        Configure PID loop of a Thorlabs MTD415T via UART.

        Assumes you already have a function:
            send_command(port_num, cmd: str) -> str
        that sends 'cmd' (without newline) and returns the ASCII reply.
        """

        def _set_param(cmd_letter, value, vmin, vmax):
            if value is None:
                return None

            # Convert to integer as required by the datasheet
            if cmd_letter != 'C':
                val = 1000 * (round(value,2))
            else:
                val =(round(value,2))

            if not (vmin <= val <= vmax):
                raise ValueError(
                    f"{cmd_letter} value {val} out of range [{vmin}, {vmax}]"
                )

            reply = send_command(port_num, f"{cmd_letter}{val}")
            return reply

        # P, I, D shares
        p_reply = _set_param("P", p_share, 0, 100000)
        i_reply = _set_param("I", i_share, 0, 100000)
        d_reply = _set_param("D", d_share, 0, 100000)

        # Cycle time C (PID loop base period)
        c_reply = _set_param("C", cycle_time, 1, 1000)

        # Optionally store in non-volatile memory (“M” command)
        if save_to_flash:
            m_reply = send_command(port_num, "M")
        else:
            m_reply = None

        # Return what the controller answered (can be None if not set)
        return {
            "P_reply": p_reply,
            "I_reply": i_reply,
            "D_reply": d_reply,
            "C_reply": c_reply,
            "M_reply": m_reply,
        }

    # for port_num in ports:
    #     set_pid_definitions(
    #         port_num,
    #         p_share=2.4,  # [mA/K]      0 … 100000
    #         i_share=1,  # [mA/(K*s)]  0 … 100000
    #         d_share=2,  # [(mA*s)/K]  0 … 100000
    #         cycle_time=100,  # [ms]        1 … 1000
    #         save_to_flash=False,
    #     )

    try:
        # The controller expects milliamps, so convert A → mA
        mA_value = int(limit * 1000)

        # Send the limit command
        send_command(port_num, f"L{mA_value}")

        # Read back the applied limit
        response = send_command(port_num, "L?")
        applied_limit_mA = float(response)

        #print(f"COM{port_num}: Current limit set to {applied_limit_mA/1000:.3f} A")

    except Exception as e:
        print(f"COM{port_num}: Failed to set current limit. Error: {e}")

for port_num in ports:
    if port_num not in faulty_TECs_ports:
        limit_current(port_num, sy.TEC_current_limit)

# Set the target temperature (in millikelvin)
def set_temperature(port_num, temperature):
    if port_num not in faulty_TECs_ports:
        response = send_command(port_num, f"T{temperature*1000}")
        read = send_command(port_num, "T?")
        # print("read the set temperature: ", float(read)/1000 )
        # print(f"Set Temperature Response: {float(response)/1000}")


# Get the current temperature (in millikelvin)
def get_temperature(port_num):
    if port_num not in faulty_TECs_ports:
        response = send_command(port_num, "Te?")
        #print(f"Current Temperature: {float(response)/1000} C")
        try:
            return float(response) / 1000
        except:
            print("COM", port_num, "'s thermistor is faulty")
            faulty_TECs_ports.append(port_num)
            return None

            print("COM",port_num, "'s thermistor is faulty")
            return None
    else:
        return None


import time

ERROR_BITS = {
    0: "Enable pin not LOW",
    1: "Internal temperature too high",
    2: "Thermal latch-up (max current with no improvement)",
    3: "PID cycle time too small",
    4: "No temperature sensor detected",
    5: "No TEC detected (open connection)",
    6: "TEC miswired (polarity reversed)",
    13: "Value out of range",
    14: "Invalid command",
}

def check_disconnect(port_num):
    """
    Poll the TEC. If an error appears, print exactly why.
    """

    try:
        response = send_command(port_num, "E?")
    except Exception as e:
        print(f"[TEC {port_num}] ❌ No response (possibly disconnected). Error: {e}")
        return

    # If response is empty or None -> COM dead or TEC dead
    if not response:
        print(f"[TEC {port_num}] ❌ No response received (disconnected?)")
        return

    try:
        err_value = int(response.strip())
    except ValueError:
        print(f"[TEC {port_num}] ❌ Couldn't parse error register: '{response}'")
        return

    if err_value == 0:
        return  # No errors

    print(f"\n[TEC {port_num}] ⚠️ ERROR DETECTED (E? = {err_value})")

    # Check every bit and print the reason
    for bit, msg in ERROR_BITS.items():
        if err_value & (1 << bit):
            print(f"    → {msg}")

    print("    (TEC output is disabled because an error bit 0–7 is active)")

def is_TEC_disconnected(port_num):
    """
    Return True if the TEC does not respond OR the TEC reports 'no TEC detected'.
    """

    try:
        response = send_command(port_num, "E?")  # Ask for error register
    except Exception:
        # Communication error → treat as disconnected
        return True

    # If response is empty or None
    if not response:
        return True

    # Try converting to int (error register value)
    try:
        err_value = int(response.strip())
    except ValueError:
        # Could not parse → treat as disconnected
        return True

    # Check error bit 5 = "No TEC detected"
    if err_value & (1 << 5):
        return True

    return False



# Example continuous monitoring loop:
def monitor_tecs(ports, interval=1.0):
    print("Monitoring TEC errors...\n")
    while True:
        for p in ports:
            check_disconnect(p)
        time.sleep(interval)





def get_temperatures():
    temps = []
    for port_num in ports:
        if ports.index(port_num) < sy.TECs:
            response = send_command(port_num, "Te?")
            temps.append(int(response))

    return temps

# Wait until the temperature stabilizes within a threshold
def wait_for_temperature(port_num, target_temp, stabilizing_time, parent_folder=None, xy=0):
    if port_num not in faulty_TECs_ports:
        prev_difference = None
        n = 0
        while True:
            older_temp = current_temp if 'current_temp' in locals() else None
            current_temp = get_temperature(port_num)
            #if not parent_folder == None:
                # if xy == 0:
                #     take_pics(parent_folder, port_num)
                # if xy == "cross":
                #     take_pics(parent_folder, port_num, sy.x, sy.y)


            threshold = 6
            if abs(current_temp - target_temp) >= sy.precision:
                difference = abs(older_temp - current_temp) if older_temp != None else None
                progress = prev_difference - difference if prev_difference != None and difference != None else None
                if not progress == None:
                    if progress <= 0 or (difference > 7 and progress < 0.4) or current_temp < 4.4:
                        n += 1
                    if n >= threshold:
                        print(f"Thermistor in COM {port_num} is suspected for disconnection. Limiting current.")
                        limit_current(port_num,0.1)
                        faulty_TECs_ports.append(port_num)
                        break
                time.sleep(1)
                prev_difference = difference
            else:
                break
        time.sleep(stabilizing_time)  # Check every second



def wait_for_all_TECs_temperatures(target_temps, stabilizing_time, parent_folder=None, xy=0):
    print("Waiting for all temperatures...")
    temperatures_state = {}
    older_temp = {}
    current_temp = {}
    prev_difference = {}
    progress = {}
    difference = {}
    Suspection = {}
    sign = {}
    distance = {}
    for port_num in faulty_TECs_ports:
        temperatures_state[port_num] = "Faulty"

    for port_num in ports:
        if port_num in faulty_TECs_ports:
            temperatures_state[port_num] = "Faulty"
            continue

        check_disconnect(port_num)
        if is_TEC_disconnected(port_num):
            print(f"COM {port_num}: TEC reported as disconnected. Marking as faulty.")
            faulty_TECs_ports.append(port_num)
            temperatures_state[port_num] = "Faulty"
            continue

        temperatures_state[port_num] = "Waiting for temperature"
        Suspection[port_num] = 0

    for port_num in ports:
        # Skip already faulty TECs
        if port_num in faulty_TECs_ports:
            continue

        t = get_temperature(port_num)
        if t is None:
            print(f"COM {port_num}: initial temperature read failed. Marking as faulty.")
            faulty_TECs_ports.append(port_num)
            temperatures_state[port_num] = "Faulty"
            continue

        current_temp[port_num] = t
        distance[port_num] = t - target_temps[port_num]
        sign[port_num] = distance[port_num] / abs(distance[port_num]) if distance[port_num] != 0 else 0

    while True:
        if len(ports) == len(faulty_TECs_ports):
            print("All TECs suspected to have an error. Aborting everything...")
            sys.exit()


        for port_num in ports:
            if port_num not in faulty_TECs_ports and temperatures_state[port_num] == "Waiting for temperature":
                # if not parent_folder == None:
                #     if xy == 0:
                #         take_pics(parent_folder)
                #     if xy == "cross":
                #         take_pics(parent_folder, sy.x, sy.y)

                threshold = 5
                t = get_temperature(port_num)
                if t is None:
                    print(f"COM {port_num}: temperature read failed during wait. Marking as faulty and skipping.")
                    faulty_TECs_ports.append(port_num)
                    temperatures_state[port_num] = "Faulty"
                    # Do NOT try to use this TEC anymore in this wait loop
                    continue

                current_temp[port_num] = t
                distance[port_num] = t - target_temps[port_num]


                if abs(distance[port_num]) >= sy.precision:


                    if port_num in older_temp:
                        difference[port_num] = abs(older_temp[port_num] - current_temp[port_num])
                    if port_num in prev_difference and port_num in difference:
                        progress[port_num] = prev_difference[port_num] - difference[port_num]
                        #print("Progress =", progress[port_num])
                    if port_num in progress:
                        cond0 = distance[port_num] / abs(distance[port_num]) == sign[port_num]
                        cond1 = progress[port_num] <= -0.16
                        cond2 = difference[port_num] > 7 and progress[port_num] < 0.04
                        cond3 = current_temp[port_num] < 4.4

                        if (cond1 and cond0) or (cond2 and cond0) or cond3:
                            print("Condition triggered for port", port_num)
                            if cond1:
                                print("  → Reason: negative progress of ", progress[port_num])
                            if cond2:
                                print("  → R difference > 7 AND progress < 0  (difference =",
                                      difference[port_num], ", progress =", progress[port_num], ")")
                            if cond3:
                                print("  → Reason: current_temp < 4.4  (value =", current_temp[port_num], ")")

                            Suspection[port_num] += 1
                        if Suspection[port_num] >= threshold:
                            print(f"Thermistor in COM {port_num} is suspected for disconnection. Limiting current.")
                            limit_current(port_num,0)
                            faulty_TECs_ports.append(port_num)
                            temperatures_state[port_num] = "Faulty"
                            break
                    time.sleep(0.3)
                    if port_num in difference:
                        prev_difference[port_num] = difference[port_num]
                    if port_num in current_temp:
                       older_temp[port_num] = current_temp[port_num]
                else:
                    temperatures_state[port_num] = "Arrived"
                        # after the inner for-loop
        if all(state in ("Arrived", "Faulty") for state in temperatures_state.values()):
            time.sleep(stabilizing_time)
            break
    print("All temperatures are stabilised")


# Open the device (activate the TEC)
def open_device(port_num):
    response = send_command(port_num, "O1")
    print(f"Open Device Response: {response}")


# Close the device (deactivate the TEC)
def close_device(port_num):
    response = send_command(port_num, "O0")
    print(f"Close Device Response: {response}")


# for port_num in ports:
#     send_command(port_num, f'L{sy.TEC_current_limit}') # Limit the current to 1A


#example usage:

def example_get_temperature(port_num):
    """
    Example usage of the get_temperature function.
    """
    port = f"COM{port_num}"  # Replace with the actual COM port of your device
    try:
        # Initialize the serial connection
        ser = initialize_serial(port)
        print(f"Connected to {port}")

        # Get the current temperature
        current_temperature = get_temperature(ser)
        print(f"The current temperature on {port} is {current_temperature} mK")

        # Close the serial connection
        ser.close()
        print(f"Connection to {port} closed.")

    except Exception as e:
        print(f"Error accessing {port}: {e}")



def relax():
    for port in find_MTD_COMs()[1]:
        set_temperature(port, 22)


#When the TEC or the temp sensor disconnect:
'''
# Check MTD415T error register and shut down TEC current if sensor/TEC is missing
try:
    err_reg_str = send_command(port_num, "E?")
    err_reg = int(err_reg_str)
except Exception as e:
    print(f"COM{port_num}: Failed to read error register: {e}")
else:
    SENSOR_ERR_BIT = 4  # No Sensor detected
    TEC_ERR_BIT     = 5  # No TEC detected (connection open)

    sensor_fault = bool(err_reg & (1 << SENSOR_ERR_BIT))
    tec_fault    = bool(err_reg & (1 << TEC_ERR_BIT))

    if sensor_fault or tec_fault:
        print(
            f"COM{port_num}: Error register = 0x{err_reg:04X} "
            f"(sensor_fault={sensor_fault}, tec_fault={tec_fault}). "
            "Limiting TEC current to 0 A."
        )

        # Safely set current limit to 0 A
        limit_current(port_num, 0.0)

        # Optionally track this TEC as faulty so other code paths can avoid using it
        if port_num not in faulty_TECs_ports:
            faulty_TECs_ports.append(port_num)

        # Optionally clear the error register on the controller
        try:
            send_command(port_num, "c")  # reset error register
        except Exception as e:
            print(f"COM{port_num}: Failed to reset error register: {e}")
'''