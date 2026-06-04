import math
import threading
import time
from typing import List
import redis
from coppeliasim_zmqremoteapi_client import RemoteAPIClient
import numpy as np

from redis_vector_client import RedisVectorClient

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
        while self._running and self._sensors_data_method:
            self._sensors_data_method()

    def stop(self):
        self._running = False


class VirtualBody:
    """
    Virtual Body that connect to the CoppeliaSim simulator to move the robot.
    """

    def __init__(self, auto_navigation: bool = True):
        self._sensor_client = RemoteAPIClient()  # porta default 23000
        self._sensor_sim = self._sensor_client.getObject('sim')
        print("sim_client_avviato")
        self._act_client = RemoteAPIClient()     # ANCHE questo è 23000!
        self._act_sim = self._act_client.getObject('sim')
        print("act_client attivato")
        self._robot = self._act_sim.getObject('/dr12')
        self._left_joint = self._act_sim.getObject("./leftJoint_")
        self._right_joint = self._act_sim.getObject("./rightJoint_")
        self._my_sensors = [
            (self._sensor_sim.getObject("./proximitySensor[0]"), self.polar(-65)),
            (self._sensor_sim.getObject("./proximitySensor[1]"), self.polar(-40)),
            (self._sensor_sim.getObject("./proximitySensor[2]"), self.polar(-20)),
            (self._sensor_sim.getObject("./proximitySensor[3]"),self.polar(0)),
            (self._sensor_sim.getObject("./proximitySensor[4]"), self.polar(20)),    
            (self._sensor_sim.getObject("./proximitySensor[5]"), self.polar(40)),
            (self._sensor_sim.getObject("./proximitySensor[6]"), self.polar(65)),
        ]
        
        
        self.zmq_lock = threading.Lock()
        self._distances = List
        self._navigation = auto_navigation
        self._redis_client = redis.Redis(host="localhost", port=6379)
        self._pub_sub = self._redis_client.pubsub()
        self.redis_vector_client=RedisVectorClient()
        self._pub_sub.subscribe(
            "cmd_ready"
        )  # Subscribe to the Redis channel for movement commands.
        
        self._ready_publish = False
        self._ready_cmd = False
        self._simulation_running = False
        self._prev_lidar_payload = None  # None indicates no previous measurement saved
        self._simulation_running = False
        
        

    def start_threads(self):
        # Start the threads for the automatic or guided navigation.
        self._body_send = LoopBodySendThread(
            self.send_sensors_data
        )  # Thread that sends sensor data to the Redis database continuously.
        self._body_send.start()
        self._cmd_stop_event = threading.Event()  # Event to stop the command thread.
        self._cmd_thread = threading.Thread(
            target=self.get_cmd, args=(self._cmd_stop_event,), daemon=True
        )
        self._cmd_thread.start()  # Thread that listens to the Redis database for movement commands.

    

    def read_sensors_data(self):
        """
        Send the sensor data to the Redis database.
        """
        if not self._simulation_running:
            return

        return self.read_seansors()

    def stop_threads(self):
        # Stop the threads for the automatic or guided navigation.
        if self._body_send:
            self._body_send.stop()
            self._body_send.join()
        if self._cmd_stop_event:
            self._cmd_stop_event.set()
        if self._cmd_thread:
            self._cmd_thread.join()

    def polar(self, deg):
        return (deg * (math.pi / 180)) 

    def read_seansors(self):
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
            # wait for coppeliaSim to start and give proper sensor data
            sensor_data = None
            while sensor_data is None and self._simulation_running:
                sensor_data = self.read_seansors()
                  
            if sensor_data is not None:
                arr = np.array(sensor_data, dtype=np.float32).tobytes()  # parentesi!
                self.redis_vector_client.redis_client.hset('sensors_data', 'data', arr)
                print("publish_ready")
                self._redis_client.publish("sensors_ready","1")
                self._ready_publish = True        
        else:        
            sensor_data = self.read_seansors()
            if sensor_data is not None:
                arr = np.array(sensor_data, dtype=np.float32).tobytes()  # parentesi!
                self.redis_vector_client.redis_client.hset('sensors_data', 'data', arr)       

    def get_cmd(self, stop_event):
        while not stop_event.is_set():  # Esci quando main lo richiede

            # Check if simulation is still running
            if not self._simulation_running:
                time.sleep(0.1)
                continue

            if not self._ready_cmd:
                # Use get_message with timeout instead of blocking listen()
                message = self._pub_sub.get_message(timeout=0.05)
                if message and message["type"] == "message":
                    ch = message["channel"].decode()
                    if ch == "cmd_ready":
                        self._ready_cmd = True
            else:
                if self._simulation_running:
                    if not self._navigation:
                        controller_data = self.redis_vector_client.redis_client.hgetall(
                            "exploration"
                        )

                        if b"vec" in controller_data and b"cmd" in controller_data:

                            vec = np.frombuffer(
                                controller_data[b"vec"], dtype=np.float32
                            )
                            
                            cmd = controller_data[b"cmd"]
                            idx = int(cmd.decode('ascii'))
                            theta = self._my_sensors[idx][1]
                            print(f"theta index {idx}")
                            if idx == 3:
                                self.act([4,4])
                            else:
                                
                                self.act([0,0])
                                # 1. Posa attuale
                                euler = self._act_sim.getObjectOrientation(self._robot, -1)[0]
                                
                                self.move(theta,0.8,0)
                                """ if theta <= 0:                
                                    self.act([1,-1])
                                else :
                                    self.act([-1,1])
                                        """
                                self._act_sim.step()
                                current = self._act_sim.getObjectOrientation(self._robot, -1)[0]
                                diff = euler - current
                                target = theta - diff
                                print(target)
                                if abs(target) <= 0.05:
                                    print(target)
                                    print("target")
                                    
                                    
                                    
                                """ pose = self._act_sim.getObjectPose(self._robot, -1)

                                # 2. Rotazione corretta su asse Z (Gamma)
                                # theta deve essere in RADIANTI
                                rot_pose = self._act_sim.buildPose([0,0,0], [theta, 0, 0])
                                target_pose = self._act_sim.multiplyPoses(pose, rot_pose)

                                # 3. Inizializzazione con limiti più realistici
                                motion = self._act_sim.moveToPose_init({
                                                'object': self._robot,
                                                'targetPose': target_pose,
                                                'maxVel':   [0.2, 0.2, 0.2, 1.0],   # Aumentato
                                                'maxAccel': [0.1, 0.1, 0.1, 0.5],   # Aumentato
                                                'maxJerk':  [0.05, 0.05, 0.05, 0.1], # Aumentato
                                                'relObject': -1
                                                })

                                while True:
                                    result = self._act_sim.moveToPose_step(motion)
                                    done = result[0] if isinstance(result, (list, tuple)) else result.get('done', False)
                                    if done:
                                        break 

                                self._act_sim.moveToPose_cleanup(motion) """
                                """  pose = self._act_sim.getObjectPose(self._robot, -1)
                                rot_pose = self._act_sim.buildPose([0, 0, 0], [theta, 0, 0])
                                target_pose = self._act_sim.multiplyPoses(pose, rot_pose)

                                motion = self._act_sim.moveToPose_init({
                                                'object': self._robot,
                                                'targetPose': target_pose,
                                                'maxVel':   [0.01, 0.01, 0.01, 0.70],
                                                'maxAccel': [0.004, 0.004, 0.004, 0.10],
                                                'maxJerk':  [0.0015, 0.0015, 0.0015, 0.025],
                                                'relObject': -1
                                                })
                                
                                while True:
                                    result = self._act_sim.moveToPose_step(motion)
                                    done = result[0] if isinstance(result, (list, tuple)) else result.get('done', False)
                                    if done:
                                        break 

                                self._act_sim.moveToPose_cleanup(motion) """
                    else:
                        cmd_bytes = self.redis_vector_client.redis_client.hget(
                            "cmd", "value"
                        )
                        euler = self._act_sim.getObjectOrientation(self._robot, self._sensor_sim.handle_world)
                        if cmd_bytes:
                            idx = int(cmd_bytes.decode('ascii'))
                            theta = self._my_sensors[idx][1]
                            
                            # Only save data if command was executed successfully
                            
                            if idx == 3:
                                self.move(theta,0.8,0.5)
                                
                            else:
                               
                                self.move(theta,0.8,0)
                                while euler[2] <= theta :
                                    print(f"giro di {euler[2]}  <= {theta}")
                                    euler = self._act_sim.getObjectOrientation(self._robot, self._sensor_sim.handle_world)
                                    
                                    
                                    # dataset_maker.dataset_update_maker(row_data, 'virtual_vector_cosin_store.csv')
                                    # Update previous measurement only when data is saved
                                    # self._prev_lidar_payload = vec.copy()
                           
                        # If cmd is None, just continue the loop

                    # Add small sleep to avoid busy waiting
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
           

    

    def move_to_theta_targhet(self, theta):
        # ==========================================
        # 1. FARE LA TARA (Appena inizia la funzione)
        # ==========================================
        # Prendiamo la posizione e l'orientamento ASSOLUTI attuali del robot...
        
        self._handle_dummy_tara = self._act_sim.createDummy(0.01) 
        
        current_ori_world = self._act_sim.getObjectOrientation(self._robot, -1)  
        # ...e ci "teletrasportiamo" sopra il dummy di tara.
        # Ora il Dummy è il nostro NUOVO PUNTO ZERO.
        self._act_sim.setObjectOrientation(self._handle_dummy_tara, -1, current_ori_world)
        
        # Un piccolo step per essere sicuri che il simulatore registri lo spostamento del Dummy
        self._act_sim.step()

        # ==========================================
        # 2. LOOP DI MOVIMENTO
        # ==========================================
        while True:
            # Chiediamo l'orientamento del robot RISPETTO AL DUMMY.
            # Poiché il dummy è la nostra tara, questo valore parte da 0.0!
            diff = self._act_sim.getObjectOrientation(self._robot, self._handle_dummy_tara)[2]
            
            # Calcoliamo quanto manca al target
            errore = diff - theta
            errore = math.atan2(math.sin(errore), math.cos(errore))
            # Se siamo vicini al target (tolleranza 0.01 radianti ≈ 0.5 gradi), ci fermiamo
            if abs(errore) <= 0.01:
                self.act([0, 0])
                self._act_sim.removeObjects([self._handle_dummy_tara])
                break
                
            # Scegliamo la direzione dei motori in base al segno dell'errore
            if errore < 0:
                self.act([0.5, -0.5])   # Gira a destra/sinistra
            else:
                self.act([-0.5, 0.5])   # Gira nella direzione opposta
                
            self._act_sim.step()
            print(f"Angolo percepito (dalla tara): {diff:.3f} | Target: {theta} | Errore: {errore:.3f}")
    """ def move_to_theta_targhet(self, theta):
        
        start_orientation = self._act_sim.getObjectOrientation(self._robot, -1)[2]

        while True:
            # 2. Leggi l'orientamento attuale
            current_orientation = self._act_sim.getObjectOrientation(self._robot, -1)[2]
            
            # 3. Calcola la differenza relativa (gestendo il wrap-around)
            diff = current_orientation - start_orientation
            # Normalizza l'angolo tra -pi e +pi per evitare loop infiniti
            diff = (diff + math.pi) % (2 * math.pi) - math.pi
            
            # 4. Verifica il target
            if abs(diff - theta) < 0.01:
                self.act([0,0])
                break
            
            if theta < 0:
                self.act([4, -4])
            else:
                self.act([-4, 4])
            # ... resto della logica di movimento ...
            self._act_sim.step() # Fondamentale [6] """     
            
            
    def move(self, dtheta, T=0.5, v=0.5): 
        #current_rad = (2(RAY_WHEEL*v)/DISTANCE_WHEEL) * 0.0001
        omega = dtheta / T
        right = ((v + (DISTANCE_WHEEL/2)*omega) / RAY_WHEEL)   # Scale ridotta
        left = ((v - (DISTANCE_WHEEL/2)*omega) / RAY_WHEEL) 
        print(f"cmd={dtheta}, θ={dtheta:.3f}, L/R={left:.1f}/{right:.1f}")
        return self.act([right, left])

    def start_simulation(self):
        """
        Start the simulation and the thread that listens to the Redis database for movement commands.
        """
        print("Avvio simulazione...")
        self._sensor_sim.startSimulation()
        time.sleep(0.5)
        self._simulation_running = True
        
        
        self._act_sim.setJointTargetVelocity(self._left_joint, 0)
        self._act_sim.setJointTargetVelocity(self._right_joint, 0)

    def stop_simulation(self):
        self._simulation_running = False
        try:
            self._act_sim.setJointTargetVelocity(self._left_joint, 0)
            self._act_sim.setJointTargetVelocity(self._right_joint, 0)
            self._sensor_sim.stopSimulation()
        except Exception:
            # Ignore errors when stopping simulation (socket might already be closed)
            pass
        
         