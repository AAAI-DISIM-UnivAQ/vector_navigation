"""
Main script that starts the simulation, the sensor data 
sending thread, and the controller that receives commands 
from Redis to guide the robot.
The human navigation is manual, so the robot is controlled by the keyboard.
"""

import time
from virtual.Virtual_redis_body import VirtualBody
from virtual.Redis_controller import RedisController


if __name__ == "__main__":
    print("start")
    body = VirtualBody(auto_navigation=False)
    body.start_simulation()
    controller = RedisController(auto_navigation=False)
    body.start_threads()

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
        body.stop_simulation()
        print("Program terminated")
