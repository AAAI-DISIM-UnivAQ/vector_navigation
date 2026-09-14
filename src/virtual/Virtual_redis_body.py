import math
import threading
import time
from typing import List
import redis
from coppeliasim_zmqremoteapi_client import RemoteAPIClient
import numpy as np
from src.redis_vector_client import RedisVectorClient

# Robot physical parameters for differential drive kinematics
RAY_WHEEL = 0.0375
DISTANCE_WHEEL = 0.235


class LoopBodySendThread(threading.Thread):
    """
    Thread class that sends sensor data to the Redis database continuously.
    """

    def __init__(self, sensors_data_method=None):
        super().__init__()
        self._sensors_data_method = sensors_data_method
        self._running = True

    def run(self):
        print("body_send")
        # Keep executing the data transmission method while the thread is active
        while self._running and self._sensors_data_method:
            self._sensors_data_method()

    def stop(self):
        # Gracefully stop the thread loop
        self._running = False


class VirtualBody:
    """
    Virtual Body that connects to the CoppeliaSim simulator to move the robot.
    """

    def __init__(self, auto_navigation: bool = True):
        # Initialize the API client used for reading sensor data
        self._sensor_client = RemoteAPIClient()  # Default port 23000
        self._sensor_sim = self._sensor_client.getObject('sim')
        print("sim_client_avviato")
        
        # Initialize the API client used for sending actuator commands
        self._act_client = RemoteAPIClient()     # Also uses port 23000
        self._act_sim = self._act_client.getObject('sim')
        print("act_client attivato")
        
        # Get object handles for the robot and its wheels
        self._robot = self._act_sim.getObject('/dr12')
        self._left_joint = self._act_sim.getObject("./leftJoint_")
        self._right_joint = self._act_sim.getObject("./rightJoint_")
        
  
    
                
                
        self.trailContainer = self._sensor_sim.addDrawingObject(
                self._sensor_sim.drawing_linestrip, 
                3.0,                  
                0.0, 
                -1,                   
                100000,                 
                [1.0, 1.0, 0.0]      
            )
    
        self.lastPos = self._sensor_sim.getObjectPosition(self._robot, -1)
        # Map proximity sensor handles to their respective angular positions in radians
        self._my_sensors = [
            (self._sensor_sim.getObject("./proximitySensor[0]"), self.polar(-65)),
            (self._sensor_sim.getObject("./proximitySensor[1]"), self.polar(-40)),
            (self._sensor_sim.getObject("./proximitySensor[2]"), self.polar(-20)),
            (self._sensor_sim.getObject("./proximitySensor[3]"), self.polar(0)),
            (self._sensor_sim.getObject("./proximitySensor[4]"), self.polar(20)),    
            (self._sensor_sim.getObject("./proximitySensor[5]"), self.polar(40)),
            (self._sensor_sim.getObject("./proximitySensor[6]"), self.polar(65)),
        ]
        
        # Thread locks and synchronization flags
        self.zmq_lock = threading.Lock()
        self._distances = List
        self._navigation = auto_navigation
        
        # Initialize Redis connections for Pub Sub operations and vector data
        self._redis_client = redis.Redis(host="localhost", port=6379)
        self._pub_sub = self._redis_client.pubsub()
        self.redis_vector_client = RedisVectorClient()
        self._pub_sub.subscribe("cmd_ready")  # Subscribe to the Redis channel for movement commands.
        
        # State control flags
        self._ready_publish = False
        self._ready_cmd = False
        self._simulation_running = False
        self._prev_lidar_payload = None  # None indicates no previous measurement saved
        
    def start_threads(self):
        # Start the background thread for continuous sensor data updates
        self._body_send = LoopBodySendThread(self.send_sensors_data)
        self._body_send.start()
        
        # Create a stop event and start the command listening thread
        self._cmd_stop_event = threading.Event()
        self._cmd_thread = threading.Thread(
            target=self.get_cmd, args=(self._cmd_stop_event,), daemon=True
        )
        self._cmd_thread.start()

    def read_sensors_data(self):
        """
        Fetch sensor values safely if the simulation environment is running.
        """
        if not self._simulation_running:
            return

        return self.read_seansors()

    def stop_threads(self):
        # Safely shut down and join all active threads
        if self._body_send:
            self._body_send.stop()
            self._body_send.join()
        if self._cmd_stop_event:
            self._cmd_stop_event.set()
        if self._cmd_thread:
            self._cmd_thread.join()

    def polar(self, deg):
        # Convert degrees to radians
        return (deg * (math.pi / 180)) 

    def read_seansors(self):
        # Query the simulator for the distance reading of each proximity sensor
        self._distances = []
        for s in self._my_sensors:
            dist = self._sensor_sim.readProximitySensor(s[0])[1]
            self._distances.append(dist)       
        return self._distances    
            
    def send_sensors_data(self):
        """
        Send the sensor data to the Redis database.
        """
        if not self._simulation_running:
            return
            
        if not self._ready_publish:
            print("body entrato")
            # Wait for CoppeliaSim to initialize and provide valid sensor measurements
            sensor_data = None
            while sensor_data is None and self._simulation_running:
                sensor_data = self.read_seansors()
                  
            # Package and upload initial dataset to Redis hash set once available
            if sensor_data is not None:
                arr = np.array(sensor_data, dtype=np.float32).tobytes()
                self.redis_vector_client.redis_client.hset('sensors_data', 'data', arr)
                print("publish_ready")
                self._redis_client.publish("sensors_ready", "1")
                self._ready_publish = True        
        else:        
            # Regular update cycle for sensor values
            sensor_data = self.read_seansors()
            if sensor_data is not None:
                arr = np.array(sensor_data, dtype=np.float32).tobytes()
                self.redis_vector_client.redis_client.hset('sensors_data', 'data', arr)
                self.update_trail()       

    def get_cmd(self, stop_event):
        # Main input parsing loop running on a dedicated thread
        while not stop_event.is_set():

            # Pause execution briefly if the simulator is idle
            if not self._simulation_running:
                time.sleep(0.1)
                continue

            if not self._ready_cmd:
                # Check for initialization message on the command channel without blocking completely
                message = self._pub_sub.get_message(timeout=0.05)
                if message and message["type"] == "message":
                    ch = message["channel"].decode()
                    if ch == "cmd_ready":
                        self._ready_cmd = True
            else:
                if self._simulation_running:
                    if not self._navigation:
                        # Path parsing for guided exploration mode
                        controller_data = self.redis_vector_client.redis_client.hgetall("exploration")

                        if b"vec" in controller_data and b"cmd" in controller_data:
                            vec = np.frombuffer(controller_data[b"vec"], dtype=np.float32)
                            cmd = controller_data[b"cmd"]
                            idx = int(cmd.decode('ascii'))
                            theta = self._my_sensors[idx][1]
                            print(f"theta index {idx}")
                            
                            # Sensor index 3 points straight ahead
                            if idx == 3:
                                self.act([4, 4])  # Move straight forward
                            else:
                                self.act([0, 0])  # Halt velocity
                                # Save current robot orientation
                                euler = self._act_sim.getObjectOrientation(self._robot, -1)[0]
                                
                                self.move(theta, 0.8, 0)
                                self._act_sim.step()
                                
                                # Compute angular offset following the simulation step
                                current = self._act_sim.getObjectOrientation(self._robot, -1)[0]
                                diff = euler - current
                                target = theta - diff
                                print(target)
                                if abs(target) <= 0.05:
                                    print(target)
                                    print("target")
                    else:
                        # Path parsing for automated navigation mode
                        cmd_bytes = self.redis_vector_client.redis_client.hget("cmd", "value")
                        euler = self._act_sim.getObjectOrientation(self._robot, self._sensor_sim.handle_world)
                        if cmd_bytes:
                            idx = int(cmd_bytes.decode('ascii'))
                            theta = self._my_sensors[idx][1]
                            
                            if idx == 3:
                                self.act([4, 4])  # Move forward
                            else:
                                self.act([0, 0])  # Halt velocity
                                self.move(theta, 0.8, 0)  # Perform rotational adjustment
                                
                    # Add small sleep to avoid busy waiting and minimize high CPU load
                    
                    time.sleep(0.01)

    def act(self, motor_speeds: List[float]):
        """
        Set the current speed to all motors of the (simulated) robot
        :param motor_speeds: list of values for motors
        :return: True if everything is ok
        """
        self._act_sim.setJointTargetVelocity(self._left_joint, motor_speeds[0])
        self._act_sim.setJointTargetVelocity(self._right_joint, motor_speeds[1])
        return True

    def update_trail(self):
            """Calcola la posizione attuale del robot e disegna la traccia rossa."""
            if not self._simulation_running:
                return
            
            currentPos = self._sensor_sim.getObjectPosition(self._robot, -1)
            
            # Aggiunge il segmento (x1, y1, z1, x2, y2, z2) se il robot si è mosso
            lineSegment = [
                self.lastPos[0], self.lastPos[1], self.lastPos[2],
                currentPos[0], currentPos[1], currentPos[2]
            ]
            self._sensor_sim.addDrawingObjectItem(self.trailContainer, lineSegment)
            self.lastPos = currentPos

    def move(self, dtheta, T=0.5, v=0.5): 
        # Calculate angular velocity required to achieve rotation within time horizon T
        omega = dtheta / T
        
        # Apply standard differential inverse kinematics equations
        right = ((v + (DISTANCE_WHEEL / 2) * omega) / RAY_WHEEL)
        left = ((v - (DISTANCE_WHEEL / 2) * omega) / RAY_WHEEL) 
        
        print(f"cmd={dtheta}, theta={dtheta:.3f}, L/R={left:.1f}/{right:.1f}")
        return self.act([right, left])

    def start_simulation(self):
        """
        Start the simulation and the thread that listens to the Redis database for movement commands.
        """
        print("Avvio simulazione...")
        self._sensor_sim.startSimulation()
        time.sleep(0.5)
        self._simulation_running = True
        
        # Reset velocities to zero at initialization
        self._act_sim.setJointTargetVelocity(self._left_joint, 0)
        self._act_sim.setJointTargetVelocity(self._right_joint, 0)

    
    def stop_simulation(self):
        self._simulation_running = False
        try:
            # Rimuove l'oggetto grafico della scia da CoppeliaSim
            if hasattr(self, 'trailContainer') and self.trailContainer is not None:
                self._sensor_sim.removeDrawingObject(self.trailContainer)
                self.trailContainer = None
                print("Scia rossa rimossa.")
            # Halt system velocities and trigger system simulator shutdown sequence
            self._act_sim.setJointTargetVelocity(self._left_joint, 0)
            self._act_sim.setJointTargetVelocity(self._right_joint, 0)
            self._sensor_sim.stopSimulation()
        except Exception:
            # Ignore errors when stopping simulation (socket might already be closed)
            pass