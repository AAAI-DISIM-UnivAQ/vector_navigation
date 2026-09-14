#
# Licensed under 3-Clause BSD license available in the License file. Copyright (c) 2021-2022 iRobot Corporation. All rights reserved.
#

from irobot_edu_sdk.backend.bluetooth import Bluetooth
from irobot_edu_sdk.robots import event, hand_over, Color, Robot, Root, Create3
from irobot_edu_sdk.music import Note

robot = Create3(Bluetooth())


@event(robot.when_play)
async def play(robot):
    await robot.set_lights_on_rgb(0, 255, 0)
    try:
        while True:
            sensors = (await robot.get_ir_proximity()).sensors
            distances = []
            for ir_data in sensors:
                # Calcolo in metri: se ir_data è 0 la distanza è 0.3 m, altrimenti applichi la formula e dividi per 100
                distanza_m = 0.3 if ir_data == 0 else (9500 / ir_data) / 100
                
                # Controllo della soglia massima di 0.3 metri
                if distanza_m < 0.3: 
                    # Arrotonda a 3 cifre decimali per avere la precisione al millimetro (es. 0.125 m)
                    distances.append(round(distanza_m, 3))
                else:
                    distances.append(0.3) 
            
            print(distances)  # Stamperà una lista di 7 valori in metri (es. [0.3, 0.15, 0.082, ...])
    except(KeyboardInterrupt):
        robot.disconnect();        

robot.play()
