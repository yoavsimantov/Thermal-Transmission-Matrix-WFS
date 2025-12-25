
import ctypes
import traceback  # Ensure traceback is always available
import time
import sys


def popup_message(title, message):
    """Show an always-on-top, system-modal message box."""
    ctypes.windll.user32.MessageBoxW(0, message, title, 1 | 0x40000 | 0x1000)  # MB_TOPMOST + MB_SYSTEMMODAL



import datetime
import sys
#sys.path.append('C:\\code\\pianoq\\pianoq\\lab')
sys.path.append('H:\My Drive\Projects\TemperaturePiano\lab')
import calculating_mask
from VimbaCamera import *
#from vimba import Vimba
print("import values")
import values as sy

import time
print("import tec")
import MTD415T as tec
print("import systemp stability")
from system_stability import *
cam = VimbaCamera(sy.camera_num)
import ctypes
cam.set_exposure_time(sy.exp)
port_num = 7

Data = f'H:\\My Drive\\Projects\\TemperaturePiano\\lab\\sys_stability_new_temp_ims'
Data = sy.Data
#pauses=int(input("how many non-documented repetitions do you want to make between each set?  "))
pauses = 0



timestamp = datetime.datetime.now().strftime('%Y_%m_%d_%H_%M_%S')  #heck for problem- maybe there is with the doubling of the datetime
cam = VimbaCamera(sy.camera_num)

# Create a list
result_list = [sy.T0]
current_value = sy.T0
while current_value < sy.T1:
    current_value += sy.tempjump
    result_list.append(current_value)

print("check the lazer and check channel 1 is on")
print("don't forget to look at the cam files now!!")
nondocumented=[]

rep=0

if not pauses=='0':
    sy.reps = sy.reps + (sy.reps - 1) * pauses
    nondocumented = list(range(1, pauses + 1))
    n = 1
    print(nondocumented)
if nondocumented:
    while max(nondocumented) < sy.reps:
        new_range = list(range(1 + n + n * pauses, 1 + n + (n + 1) * pauses))
        nondocumented += new_range
        n += 1

while rep < sy.reps:
    #result_list = result_list[::-1]  #If U want to reverse
    for t in result_list:
        nowtemp=tec.get_temperature(port_num)
        tec.set_temperature(port_num, float(t))
        time.sleep(1)
        tec.wait_for_temperature(port_num, float(t), 10, Data)
        nowtemp=round(tec.get_temperature(port_num),2)
        timestamp = datetime.datetime.now().strftime('%Y_%m_%d_%H_%M_%S')
        if not rep in nondocumented:
            cam.save_image(sy.mask,f'H:\\My Drive\\Projects\\TemperaturePiano\\lab\\sys_stability_new_temp_ims\\{timestamp} Temperature={nowtemp}.cam')
    if not pauses or pauses == '0':
        result_list=result_list[::-1]
        print(result_list)
        for t in result_list:
            nowtemp=tec.get_temperature(port_num)
            tec.set_temperature(port_num, float(t))
            time.sleep(1)
            tec.wait_for_temperature(port_num, float(t), 10, Data)
            nowtemp=round(tec.get_temperature(port_num),2)
            timestamp = datetime.datetime.now().strftime('%Y_%m_%d_%H_%M_%S')
            cam.save_image(sy.mask,f'H:\\My Drive\\Projects\\TemperaturePiano\\lab\\sys_stability_new_temp_ims\\{timestamp} Temperature={nowtemp}.cam')

    print("I have just finished the " , rep+1 , "time")
    rep+=1

print("finito la comedia")

cam.close()

def popup_message(title, message):
    ctypes.windll.user32.MessageBoxW(0, message, title, 1)

popup_message("Notification", "Experiment 4 for TEC has just ended")

