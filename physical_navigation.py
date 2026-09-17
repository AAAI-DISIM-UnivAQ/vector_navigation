"""
Main script that starts the simulation, the sensor data 
sending thread, and the controller that receives commands 
from Redis to guide the robot.This script launches the 
kNN navigation algoritm.


"""

import time
from src.physical.redis_body import PhysicalBody
from src.Redis_controller import RedisController


if __name__ == "__main__":
    print("start")
    body = PhysicalBody()
    controller = RedisController(auto_navigation=True)
    body.start_thread()

    try:
        while True:
            controller.obstacle_avoidance()
            # Check if controller requested exit (ESC or window close)
            if controller.should_exit():
                print("Exit requested from controller, stopping threads...")
                break 
            time.sleep(0.01)
    except KeyboardInterrupt:
        print("Received Ctrl+C, stopping threads...")
    finally:
        body.stop_threads()
        print("Program terminated")
